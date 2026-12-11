
import json
import sys
import xml.etree.ElementTree as ET
from pathlib import Path
from urllib.parse import quote, urlsplit

RAIZ = Path(__file__).resolve().parent.parent
CADASTRO = RAIZ / "conteudos" / "publicacoes.json"
SITEMAP = RAIZ / "sitemap.xml"
DOMINIO = "https://demconsultorias.com.br"

NS = "http://www.sitemaps.org/schemas/sitemap/0.9"
ET.register_namespace("", NS)


def gerar():
    if not CADASTRO.is_file():
        raise ValueError("publicacoes.json nao encontrado")

    if not SITEMAP.is_file():
        raise ValueError("sitemap.xml atual nao encontrado")

    publicacoes = json.loads(
        CADASTRO.read_text(encoding="utf-8-sig")
    )

    if not isinstance(publicacoes, list):
        raise ValueError("Cadastro de publicacoes invalido")

    # Preserva enderecos ja existentes no sitemap
    arvore_atual = ET.parse(SITEMAP)
    urls = set()

    for item in arvore_atual.findall(f".//{{{NS}}}loc"):
        if item.text and item.text.strip():
            url = item.text.strip()
            if urlsplit(url).netloc != "demconsultorias.com.br":
                raise ValueError(f"Dominio inesperado: {url}")
            urls.add(url)

    # Acrescenta publicacoes cadastradas
    for publicacao in publicacoes:
        caminho = publicacao.get("url", "")

        if not isinstance(caminho, str):
            raise ValueError("URL de publicacao invalida")

        partes = urlsplit(caminho)

        if (
            not caminho.startswith("/conteudos/")
            or partes.scheme
            or partes.netloc
            or partes.query
            or partes.fragment
            or ".." in partes.path.split("/")
        ):
            raise ValueError(f"Caminho invalido: {caminho}")

        arquivo = RAIZ / partes.path.lstrip("/")

        if not arquivo.is_file():
            raise ValueError(f"Arquivo nao encontrado: {caminho}")

        urls.add(DOMINIO + quote(partes.path, safe="/-._~"))

    # Gera XML padronizado
    raiz_xml = ET.Element(f"{{{NS}}}urlset")

    for endereco in sorted(urls):
        elemento = ET.SubElement(raiz_xml, f"{{{NS}}}url")
        ET.SubElement(elemento, f"{{{NS}}}loc").text = endereco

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
