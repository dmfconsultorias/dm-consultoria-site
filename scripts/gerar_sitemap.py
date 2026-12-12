
import json
import sys
import xml.etree.ElementTree as ET
from pathlib import Path
from urllib.parse import quote, unquote, urlsplit

RAIZ = Path(__file__).resolve().parent.parent
CADASTRO = RAIZ / "conteudos" / "publicacoes.json"
SITEMAP = RAIZ / "sitemap.xml"

DOMINIO = "https://demconsultorias.com.br"

PAGINAS_INSTITUCIONAIS = [
    "/",
    "/portfolio/",
    "/gar/",
    "/conteudos/",
]

NS = "http://www.sitemaps.org/schemas/sitemap/0.9"
ET.register_namespace("", NS)


def validar_caminho(url):
    if not isinstance(url, str):
        raise ValueError("URL invalida")

    partes = urlsplit(url)

    if (
        not url.startswith("/")
        or url.startswith("//")
        or partes.scheme
        or partes.netloc
        or partes.query
        or partes.fragment
        or "\\" in url
    ):
        raise ValueError(f"URL nao permitida: {url}")

    caminho = unquote(partes.path)

    if "%" in caminho or "\\" in caminho:
        raise ValueError(f"Codificacao invalida: {url}")

    relativo = Path(caminho.lstrip("/"))

    if ".." in relativo.parts:
        raise ValueError(f"Caminho inseguro: {url}")

    destino = RAIZ / relativo

    if caminho.endswith("/"):
        destino = destino / "index.html"

    if not destino.is_file():
        raise ValueError(f"Arquivo nao encontrado: {url}")

    return DOMINIO + quote(caminho, safe="/-._~")


def gerar():
    if not CADASTRO.is_file():
        raise ValueError("publicacoes.json nao encontrado")

    publicacoes = json.loads(
        CADASTRO.read_text(encoding="utf-8-sig")
    )

    if not isinstance(publicacoes, list):
        raise ValueError("Cadastro de publicacoes invalido")

    urls = set()

    # Paginas institucionais publicas
    for pagina in PAGINAS_INSTITUCIONAIS:
        urls.add(validar_caminho(pagina))

    # Artigos e mini-e-books cadastrados
    for publicacao in publicacoes:
        if not isinstance(publicacao, dict):
            raise ValueError("Publicacao invalida")

        caminho = publicacao.get("url")
        if not isinstance(caminho, str) or not caminho.startswith(
            "/conteudos/"
        ):
            raise ValueError(f"URL de publicacao invalida: {caminho}")

        urls.add(validar_caminho(caminho))

    # Criar sitemap atualizado
    raiz_xml = ET.Element(f"{{{NS}}}urlset")

    for endereco in sorted(urls):
        elemento = ET.SubElement(
            raiz_xml, f"{{{NS}}}url"
        )
        ET.SubElement(
            elemento, f"{{{NS}}}loc"
        ).text = endereco

    ET.indent(raiz_xml, space="  ")

    arvore = ET.ElementTree(raiz_xml)

    arvore.write(
        SITEMAP,
        encoding="utf-8",
        xml_declaration=True
    )

    print(f"SITEMAP GERADO: {len(urls)} URLs.")
    print("Arquivo atualizado:", SITEMAP)


if __name__ == "__main__":
    try:
        gerar()
    except (ValueError, OSError, ET.ParseError) as erro:
        print("ERRO:", erro)
        sys.exit(1)
