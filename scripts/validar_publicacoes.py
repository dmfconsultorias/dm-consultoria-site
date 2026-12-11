
import json
import sys
from pathlib import Path
from urllib.parse import unquote, urlsplit

RAIZ = Path(__file__).resolve().parent.parent
CADASTRO = RAIZ / "conteudos" / "publicacoes.json"

CAMPOS = (
    "tipo",
    "categoria",
    "titulo",
    "descricao",
    "url",
    "leitura",
    "data",
)

def validar():
    erros = []

    if not CADASTRO.is_file():
        print("ERRO: publicacoes.json nao encontrado.")
        return 1

    try:
        publicacoes = json.loads(
            CADASTRO.read_text(encoding="utf-8-sig")
        )
    except (ValueError, UnicodeError) as erro:
        print(f"ERRO no JSON: {erro}")
        return 1

    if not isinstance(publicacoes, list):
        print("ERRO: o cadastro deve ser uma lista.")
        return 1

    urls = set()

    for numero, publicacao in enumerate(publicacoes, 1):
        if not isinstance(publicacao, dict):
            erros.append(f"Publicacao {numero}: formato invalido.")
            continue

        for campo in CAMPOS:
            valor = publicacao.get(campo)
            if not isinstance(valor, str) or not valor.strip():
                erros.append(
                    f"Publicacao {numero}: campo {campo} invalido."
                )

        url = publicacao.get("url", "")

        if not isinstance(url, str) or not url.startswith("/"):
            erros.append(f"Publicacao {numero}: URL invalida.")
            continue

        if url in urls:
            erros.append(f"Publicacao {numero}: URL duplicada.")
        urls.add(url)

        partes = urlsplit(url)
        caminho = Path(unquote(partes.path.lstrip("/")))

        if (
            partes.query
            or partes.fragment
            or ".." in caminho.parts
            or not partes.path.startswith("/conteudos/")
        ):
            erros.append(f"Publicacao {numero}: caminho nao permitido.")
            continue

        arquivo = RAIZ / caminho

        if not arquivo.is_file():
            erros.append(
                f"Publicacao {numero}: arquivo nao encontrado: {url}"
            )

    if erros:
        for erro in erros:
            print("ERRO:", erro)
        return 1

    print(f"VALIDACAO APROVADA: {len(publicacoes)} publicacoes.")
    return 0

if __name__ == "__main__":
    sys.exit(validar())
