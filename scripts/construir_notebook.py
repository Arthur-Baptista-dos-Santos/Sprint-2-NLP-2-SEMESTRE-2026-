"""Converte um fonte no formato ``# %%`` em notebook (ainda sem outputs).

Uso:
    python scripts/construir_notebook.py <fonte.py> <destino.ipynb>
"""

from __future__ import annotations

import re
import sys
from pathlib import Path

import nbformat


def construir(fonte: Path, destino: Path) -> None:
    """Cria o notebook a partir das células marcadas no arquivo fonte."""
    texto = fonte.read_text(encoding="utf-8")
    partes = re.split(r"(?m)^# %%(.*)$", texto)
    celulas = []
    for i in range(1, len(partes), 2):
        marcador, corpo = partes[i].strip(), partes[i + 1].strip("\n")
        if marcador == "[markdown]":
            linhas = [re.sub(r"^# ?", "", linha) for linha in corpo.splitlines()]
            celulas.append(nbformat.v4.new_markdown_cell("\n".join(linhas).strip()))
        else:
            celulas.append(nbformat.v4.new_code_cell(corpo.rstrip()))
    caderno = nbformat.v4.new_notebook(cells=celulas)
    caderno.metadata["kernelspec"] = {
        "name": "python3",
        "display_name": "Python 3",
        "language": "python",
    }
    nbformat.write(caderno, destino)


if __name__ == "__main__":
    construir(Path(sys.argv[1]), Path(sys.argv[2]))
