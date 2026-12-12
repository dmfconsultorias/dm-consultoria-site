
import json
import html
import re
import sys
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
CADASTRO = RAIZ / "metadados-seo.json"
SAIDA = RAIZ / "seo-preview"


def substituir_unico(conteudo, padrao, novo, campo):
    resultado, quantidade = re.subn(
        padrao,
        lambda _: novo,
        conteudo,
        count=0,
        flags=re.IGNORECASE | re.DOTALL
    )

    if quantidade != 1:
        raise ValueError(
            f"{campo}: esperado 1 elemento, encontrados {quantidade}"
        )

    return resultado


def verificar_html(conteudo, arquivo):
    verificacoes = {
        "DOCTYPE": r"<!doctype\s+html",
        "HTML": r"<html\b",
        "HEAD": r"<head\b",
        "Fechamento HEAD": r"</head\s*>",
        "BODY": r"<body\b",
        "Fechamento BODY": r"</body\s*>",
        "TITLE": r"<title\b[^>]*>.*?</title\s*>",
        "H1": r"<h1\b[^>]*>.*?</h1\s*>",
    }

    for nome, padrao in verificacoes.items():
        if not re.search(
            padrao, conteudo,
            flags=re.IGNORECASE | re.DOTALL
        ):
            raise ValueError(
                f"{arquivo}: elemento ausente: {nome}"
            )

    if re.search(
        r"<<\s*(meta|title|link|script)\b",
        conteudo,
        flags=re.IGNORECASE
    ):
        raise ValueError(
            f"{arquivo}: possivel tag HTML malformada"
        )

    
    if len(re.findall(
        r"<head(?:\s[^>]*|/?)>",
        conteudo,
        flags=re.IGNORECASE
    )) != 1:
        raise ValueError(
            f"{arquivo}: quantidade incorreta de HEAD"
        )

    if len(re.findall(
        r"</head\s*>",
        conteudo,
        flags=re.IGNORECASE
    )) != 1:
        raise ValueError(
            f"{arquivo}: quantidade incorreta de fechamentos HEAD"
        )



def aplicar(conteudo, item):
    titulo = html.escape(item["title"])
    descricao = html.escape(item["description"], quote=True)
    canonical = html.escape(item["canonical"], quote=True)

    conteudo = substituir_unico(
        conteudo,
        r"<title\b[^>]*>.*?</title\s*>",
        f"<title>{titulo}</title>",
        "title"
    )

    conteudo = substituir_unico(
        conteudo,
        r'<meta\b(?=[^>]*\bname\s*=\s*["\']description["\'])[^>]*>',
        f'<meta name="description" content="{descricao}">',
        "meta description"
    )

    padrao_canonical = (
        r'<link\b(?=[^>]*\brel\s*=\s*'
        r'["\']canonical["\'])[^>]*>'
    )

    nova_canonical = (
        f'<link rel="canonical" href="{canonical}">'
    )

    padrao_schema = (
        r'<script\b(?=[^>]*\btype\s*=\s*'
        r'["\']application/ld\+json["\'])'
        r'[^>]*>.*?</script\s*>'
    )

    schema = json.dumps(
        item["schema"],
        ensure_ascii=False,
        indent=2
    ).replace("</", "<\\/")

    novo_schema = (
        '<script type="application/ld+json">\n'
        + schema +
        '\n</script>'
    )

    existentes = re.findall(
        padrao_schema,
        conteudo,
        flags=re.IGNORECASE | re.DOTALL
    )

    if len(existentes) > 1:
        raise ValueError("Multiplos JSON-LD: revisar")

    if existentes:
        texto = re.sub(
            r"^<script[^>]*>|</script\s*>$",
            "",
            existentes[0],
            flags=re.IGNORECASE
        )
        atual = json.loads(texto)
        if atual.get("@type") != "Article":
            raise ValueError("JSON-LD nao e Article")

    conteudo, n_canonical = re.subn(
        padrao_canonical,
        lambda _: nova_canonical,
        conteudo,
        flags=re.IGNORECASE
    )

    if n_canonical > 1:
        raise ValueError("Canonical duplicada")

    conteudo, n_schema = re.subn(
        padrao_schema,
        lambda _: novo_schema,
        conteudo,
        flags=re.IGNORECASE | re.DOTALL
    )

    pendentes = []

    if n_canonical == 0:
        pendentes.append(nova_canonical)

    if n_schema == 0:
        pendentes.append(novo_schema)

    if pendentes:
        head = re.search(
            r"</head\s*>",
            conteudo,
            flags=re.IGNORECASE
        )
        if not head:
            raise ValueError("HEAD nao encontrado")

        conteudo = (
            conteudo[:head.start()]
            + "\n"
            + "\n".join(pendentes)
            + "\n"
            + conteudo[head.start():]
        )

    return conteudo


def executar():
    itens = json.loads(
        CADASTRO.read_text(encoding="utf-8")
    )

    preparados = []

   
    for item in itens:
        caminho = item["arquivo"]

        if (
            not isinstance(caminho, str)
            or not caminho.startswith("/conteudos/artigos/")
            or not caminho.endswith(".html")
            or ".." in Path(caminho).parts
        ):
            raise ValueError(f"Caminho invalido: {caminho}")

        origem = RAIZ / caminho.lstrip("/")

        original = origem.read_text(encoding="utf-8")

        verificar_html(original, caminho)

        atualizado = aplicar(original, item)

        verificar_html(atualizado, caminho)

        preparados.append((caminho, atualizado))


    # Gravar apenas depois de validar todos
    for caminho, atualizado in preparados:
        destino = SAIDA / caminho.lstrip("/")
        destino.parent.mkdir(parents=True, exist_ok=True)
        destino.write_text(atualizado, encoding="utf-8")

    print(f"ARTIGOS PREPARADOS: {len(preparados)}")
    print("Diretorio de teste: seo-preview")
    print("Arquivos originais preservados.")


if __name__ == "__main__":
    try:
        executar()
    except (ValueError, KeyError, OSError) as erro:
        print("ERRO:", erro)
        sys.exit(1)
