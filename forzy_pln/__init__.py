"""Camada de PLN do digital-twin Forzy: alertas, classificação, RAG e avaliação."""

from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
DIR_DADOS = RAIZ / "data"
DIR_LINHA_DE_BASE = DIR_DADOS / "linha_de_base"
DIR_MANUAIS = DIR_LINHA_DE_BASE / "manuals"
DIR_SENSORES = DIR_DADOS / "sensores"
DIR_AVALIACAO = DIR_DADOS / "avaliacao"
DIR_EVIDENCIAS = RAIZ / "evidencias"

__version__ = "1.0.0"
