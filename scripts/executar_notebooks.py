"""Executa notebooks e grava os outputs no próprio arquivo.

Uso:
    python scripts/executar_notebooks.py notebooks/03_sprint3_alertas.ipynb [...]
"""

from __future__ import annotations

import sys
import time
from pathlib import Path

import nbformat
from nbclient import NotebookClient
from nbclient.exceptions import CellExecutionError, CellTimeoutError


def executar(caminho: Path, tempo_limite: int = 7200) -> bool:
    """Executa um notebook na própria pasta; salva mesmo quando uma célula falha."""
    caderno = nbformat.read(caminho, as_version=4)
    registro = caminho.parent.parent / ".cache" / "celulas.log"
    registro.parent.mkdir(exist_ok=True)

    def anotar(evento: str, indice: int) -> None:
        with registro.open("a", encoding="utf-8") as saida:
            momento = time.strftime("%H:%M:%S")
            print(momento, caminho.stem, "célula", indice, evento, file=saida)

    cliente = NotebookClient(
        caderno,
        timeout=tempo_limite,
        on_cell_execute=lambda cell, cell_index: anotar("início", cell_index),
        on_cell_executed=lambda cell, cell_index, execute_reply: anotar("fim", cell_index),
        kernel_name="python3",
        resources={"metadata": {"path": str(caminho.parent)}},
    )
    inicio = time.time()
    sucesso = False
    try:
        cliente.execute()
        sucesso = True
    except (CellExecutionError, CellTimeoutError) as erro:
        print(f"FALHA em {caminho.name}:\n{str(erro)[-2500:]}")
    finally:
        nbformat.write(caderno, caminho)
    print(f"{caminho.name}: {'ok' if sucesso else 'falhou'} em {time.time() - inicio:.0f}s")
    return sucesso


if __name__ == "__main__":
    resultados = [executar(Path(p).resolve()) for p in sys.argv[1:]]
    sys.exit(0 if all(resultados) else 1)
