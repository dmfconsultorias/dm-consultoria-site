
import json
import re
import sys
import xml.etree.ElementTree as ET
from pathlib import Path
from html.parser import HTMLParser

RAIZ = Path(__file__).resolve().parent.parent
CADASTRO = RAIZ / "conteudos" / "publicacoes.json"
METADADOS = RAIZ / "metadados-seo.json"
PREVIEW = RAIZ / "seo-preview"
SITEMAP = RAIZ / "sitemap.xml"

NS = "{http://www.sitemaps.org/schemas/sitemap/0.9}"


class LeitorHTML(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.head_aberto = False
        self.body_aberto = False
        self.titulos = []
        self.descricoes = []
        self.canonicas = []
        self.schemas = []
        self.scripts = []
        self.script_atual = None

    def handle_starttag(self, tag, attrs):
        atributos = dict(attrs)

        if tag == "head":
            self.head_aberto = True

        elif tag == "body":
            self.body_aberto = True

        elif tag == "title" and self.head_aberto:
            self.titulos.append("")

        elif tag == "meta":
            if atributos.get("name", "").lower() == "description":
                self.descricoes.append(atributos.get("content", ""))

        elif tag == "link":
            if atributos.get("rel", "").lower() == "canonical":
                self.canonicas.append(atributos.get("href", ""))

        elif tag == "script":
            if atributos.get("type") == "application/ld+json":
                self.script_atual = []
                self.scripts.append(self.script_atual)

    def handle_data(self, data):
        if self.head_aberto and self.titulos:
            self.titulos[-1] += data

        if self.script_atual is not None:
            self.script_atual.append(data)

    def handle_endtag(self, tag):
        if tag == "head":
            self.head_aberto = False

        elif tag == "body":
            self.body_aberto = False

        elif tag == "script" and self.script_atual is not None:
            self.script_atual = None


def verificar():
    itens = json.loads(
        METADADOS.read_text(encoding="utf-8")
    )

    publicacoes = json.loads(
        CADASTRO.read_text(encoding="utf-8-sig")
    )

    artigos = [
        p for p in publicacoes
        if p.get("tipo", "").lower() == "artigo"
    ]

    if len(itens) != len(artigos):
        raise ValueError("Quantidade de artigos divergente")

    for item in itens:
        caminho = item["arquivo"].lstrip("/")

        original = RAIZ / caminho
        preparado = PREVIEW / caminho

        if not original.is_file() or not preparado.is_file():
            raise ValueError(f"Arquivo ausente: {caminho}")

        html_original = original.read_text(encoding="utf-8")
        html_preparado = preparado.read_text(encoding="utf-8")

        leitor = LeitorHTML()
        leitor.feed(html_preparado)

        if len(leitor.canonicas) != 1:
            raise ValueError(f"Canonical invalida: {caminho}")

        if leitor.canonicas[0] != item["canonical"]:
            raise ValueError(f"Canonical divergente: {caminho}")

        if len(leitor.descricoes) != 1:
            raise ValueError(f"Descricao invalida: {caminho}")

        if leitor.descricoes[0] != item["description"]:
            raise ValueError(f"Descricao divergente: {caminho}")

        if len(leitor.scripts) != 1:
            raise ValueError(f"Schema.org invalido: {caminho}")

        schema = json.loads("".join(leitor.scripts[0]))

        if schema != item["schema"]:
            raise ValueError(f"Schema.org divergente: {caminho}")

        # Comparar conteudo principal
        padrao = r"<body\b[^>]*>.*?</body\s*>"

        corpo_original = re.search(
            padrao, html_original,
            flags=re.IGNORECASE | re.DOTALL
        )

        corpo_preparado = re.search(
            padrao, html_preparado,
            flags=re.IGNORECASE | re.DOTALL
        )

        if not corpo_original or not corpo_preparado:
            raise ValueError(f"BODY ausente: {caminho}")

        if corpo_original.group(0) != corpo_preparado.group(0):
            raise ValueError(f"Conteudo alterado: {caminho}")

    arvore = ET.parse(SITEMAP)
    urls = arvore.findall(f".//{NS}loc")

    if len(urls) != len(set(u.text for u in urls)):
        raise ValueError("URLs duplicadas no sitemap")

    print(f"SAIDA SEO APROVADA: {len(itens)} artigos.")
    print(f"SITEMAP VALIDADO: {len(urls)} URLs.")
    print("Conteudo principal preservado.")


if __name__ == "__main__":
    try:
        verificar()
    except (ValueError, KeyError, OSError, ET.ParseError) as erro:
        print("ERRO:", erro)
        sys.exit(1)
