
import sys
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
PACOTE = RAIZ / "pacote-publicacao"

PERMITIDOS = {
    "sitemap.xml",
}

def verificar():
    if not PACOTE.is_dir():
        raise ValueError("Pacote de publicacao nao encontrado")

    arquivos = [
        p for p in PACOTE.rglob("*")
        if p.is_file()
    ]

    if not arquivos:
        raise ValueError("Pacote de publicacao vazio")

    for arquivo in arquivos:
        relativo = arquivo.relative_to(PACOTE).as_posix()

        autorizado = (
            relativo in PERMITIDOS
            or (
                relativo.startswith("conteudos/artigos/")
                and relativo.endswith(".html")
            )
        )

        if not autorizado:
            raise ValueError(
                f"Arquivo nao autorizado: {relativo}"
            )

        print("AUTORIZADO:", relativo)

    print(f"PACOTE VALIDADO: {len(arquivos)} arquivos.")


if __name__ == "__main__":
    try:
        verificar()
    except (ValueError, OSError) as erro:
        print("ERRO:", erro)
        sys.exit(1)
