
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


def aplicar(conteudo, item):
    titulo = html.escape(item["title"])
    descricao = html.escape(
        item["description"], quote=True
    )
    canonical = html.escape(
        item["canonical"], quote=True
    )

    # Atualizar titulo existente
    conteudo = substituir_unico(
        conteudo,
        r"<title\b[^>]*>.*?</title\s*>",
        f"<title>{titulo}</title>",
        "title"
    )

    # Atualizar descricao existente
    conteudo = substituir_unico(
        conteudo,
        r'<meta\b(?=[^>]*\bname\s*=\s*["\']description["\'])[^>]*>',
        f'<meta name="description" content="{descricao}">',
        "meta description"
    )

    # Localizar head
    head = re.search(
        r"</head\s*>",
        conteudo,
        flags=re.IGNORECASE
    )

    if not head:
        raise ValueError("Fechamento </head> nao encontrado")

    # Evitar duplicacao de metadados
    if re.search(
        r'<link\b(?=[^>]*\brel\s*=\s*["\']canonical["\'])',
        conteudo,
        flags=re.IGNORECASE
    ):
        raise ValueError("Canonical existente: revisar manualmente")

    if re.search(
        r'<script\b[^>]*type\s*=\s*["\']application/ld\+json["\']',
        conteudo,
        flags=re.IGNORECASE
    ):
        raise ValueError("JSON-LD existente: revisar manualmente")

    schema = json.dumps(
        item["schema"],
        ensure_ascii=False,
        indent=2
    ).replace("</", "<\\/")

    bloco = (
        '\n<link rel="canonical" href="' + canonical + '">\n'
        '<script type="application/ld+json">\n'
        + schema +
        '\n</script>\n'
    )

    posicao = head.start()

    return (
        conteudo[:posicao]
        + bloco
        + conteudo[posicao:]
    )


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
        atualizado = aplicar(original, item)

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
