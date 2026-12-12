
import json
import re
import sys
from pathlib import Path
from urllib.parse import urlsplit

RAIZ = Path(__file__).resolve().parent.parent
CADASTRO = RAIZ / "conteudos" / "publicacoes.json"
SAIDA = RAIZ / "metadados-seo.json"

DOMINIO = "https://demconsultorias.com.br"
ORGANIZACAO = DOMINIO + "/#organization"


def resumir(texto, limite=155):
    texto = " ".join(texto.split())
    if len(texto) <= limite:
        return texto
    return texto[:limite - 3].rsplit(" ", 1)[0] + "..."



def titulo_seo(publicacao):
    titulo = publicacao.get("titulo_seo") or publicacao["titulo"]
    titulo = " ".join(titulo.split())

    marca = " | D&M Consultoria"

    if titulo.endswith(marca):
        resultado = titulo
    else:
        resultado = titulo + marca

    if len(resultado) > 60:
        raise ValueError(
            "Titulo SEO muito longo. "
            "Cadastre um titulo_seo mais curto para: "
            + publicacao["titulo"]
        )

    return resultado


def gerar():
    publicacoes = json.loads(
        CADASTRO.read_text(encoding="utf-8-sig")
    )

    resultado = []

    for publicacao in publicacoes:
        if publicacao.get("tipo", "").lower() != "artigo":
            continue

        caminho = publicacao["url"]
        partes = urlsplit(caminho)

        if (
            not caminho.startswith("/conteudos/artigos/")
            or not partes.path.endswith(".html")
            or partes.scheme
            or partes.netloc
            or partes.query
            or partes.fragment
        ):
            raise ValueError(f"URL invalida: {caminho}")

        titulo = publicacao["titulo"]
        descricao = publicacao["descricao"]
        url = DOMINIO + caminho

        schema = {
            "@context": "https://schema.org",
            "@type": "Article",
            "headline": titulo,
            "description": descricao,
            "url": url,
            "datePublished": publicacao["data"],
            "inLanguage": "pt-BR",
            "publisher": {
                "@id": ORGANIZACAO
            }
        }

        resultado.append({
            "arquivo": caminho,
            "title": titulo_seo(publicacao),
            "description": resumir(descricao),
            "canonical": url,
            "schema": schema
        })

    SAIDA.write_text(
        json.dumps(resultado, ensure_ascii=False, indent=2)
        + "\n",
        encoding="utf-8"
    )

    print(f"METADADOS GERADOS: {len(resultado)} artigos.")
    print("Arquivo:", SAIDA.name)


if __name__ == "__main__":
    try:
        gerar()
    except (ValueError, KeyError, OSError) as erro:
        print("ERRO:", erro)
        sys.exit(1)
