"""Copia os notebooks das sprints anteriores, ajustando apenas caminhos e comentários.

O código de análise não é reescrito. As únicas alterações em células de código são os
caminhos de entrada e saída, listadas em ``AJUSTES``. Os comentários de leitura dos
resultados vêm de ``notebooks/comentarios_linha_de_base.json``.

Uso:
    python scripts/preparar_linha_de_base.py <pasta_sprint3-4> <pasta_sprint1> <pasta_sprint2>
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

import nbformat

RAIZ = Path(__file__).resolve().parent.parent
DESTINO = RAIZ / "notebooks"

AJUSTES: list[tuple[str, str]] = [
    ("DATA_DIR = Path('../data')", "DATA_DIR = Path('../data/linha_de_base')"),
    (
        "'../docs/relatorio_operacional_semanal.md'",
        "'../evidencias/linha_de_base/relatorio.md'",
    ),
    ("Path('../docs').mkdir", "Path('../evidencias/linha_de_base').mkdir"),
    (
        "'../data/alerts_processed.csv'",
        "'../evidencias/linha_de_base/alerts_processed.csv'",
    ),
    ("'Salvo: ../data/alerts", "'Salvo: ../evidencias/linha_de_base/alerts"),
]

ORIGENS: dict[str, tuple[int, str]] = {
    "01_sprint1_corpus.ipynb": (1, "sprint1_pln_corpus_1.2.ipynb"),
    "02_sprint2_busca_semantica.ipynb": (2, "sprint2_pln_consulta_final.ipynb"),
    "03_sprint3_alertas.ipynb": (0, "notebooks/sprint3_pln_alertas.ipynb"),
    "04_sprint3_rag_assistente.ipynb": (0, "notebooks/sprint4_pln_rag.ipynb"),
}


def preparar(pastas: list[Path], nomes: list[str]) -> None:
    """Gera os notebooks pedidos em ``notebooks/`` com cabeçalho e comentários."""
    arquivo = DESTINO / "comentarios_linha_de_base.json"
    comentarios = json.loads(arquivo.read_text(encoding="utf-8")) if arquivo.exists() else {}
    DESTINO.mkdir(exist_ok=True)
    for nome in nomes:
        indice, relativo = ORIGENS[nome]
        caderno = nbformat.read(pastas[indice] / relativo, as_version=4)
        for celula in caderno.cells:
            if celula.cell_type == "code":
                for antigo, novo in AJUSTES:
                    celula.source = celula.source.replace(antigo, novo)
        meta = comentarios.get(nome, {})
        novas = []
        if cabecalho := meta.get("cabecalho"):
            novas.append(nbformat.v4.new_markdown_cell("\n".join(cabecalho)))
        for posicao, celula in enumerate(caderno.cells):
            novas.append(celula)
            if nota := meta.get("apos", {}).get(str(posicao)):
                novas.append(nbformat.v4.new_markdown_cell("\n".join(nota)))
        caderno.cells = novas
        caderno.metadata["kernelspec"] = {
            "name": "python3",
            "display_name": "Python 3",
            "language": "python",
        }
        caderno.metadata.pop("widgets", None)
        for posicao, celula in enumerate(caderno.cells):
            celula.setdefault("id", f"c{posicao:03d}")
        caderno.nbformat_minor = max(caderno.nbformat_minor, 5)
        nbformat.write(caderno, DESTINO / nome)
        print("gerado", nome)


if __name__ == "__main__":
    raizes = [Path(p) for p in sys.argv[1:4]]
    preparar(raizes, sys.argv[4:] or list(ORIGENS))
