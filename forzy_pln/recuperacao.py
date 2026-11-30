"""Recuperadores comparáveis: denso, BM25, híbrido (RRF) e re-ranking com cross-encoder."""

from __future__ import annotations

import re
import unicodedata
from collections.abc import Sequence
from dataclasses import dataclass
from functools import lru_cache
from typing import Any

import numpy as np
from rank_bm25 import BM25Okapi

from forzy_pln.base import Trecho

MODELO_DENSO = "intfloat/multilingual-e5-base"
MODELO_RERANKER = "BAAI/bge-reranker-v2-m3"
CONSTANTE_RRF = 60
MODOS = ("denso", "bm25", "hibrido", "hibrido_rerank")


def tokenizar_bm25(texto: str) -> list[str]:
    """Minúsculas, sem acentos e com radical aproximado (7 letras) para flexões do português."""
    sem_acento = unicodedata.normalize("NFKD", texto.lower())
    sem_acento = "".join(c for c in sem_acento if not unicodedata.combining(c))
    return [t[:7] for t in re.findall(r"[a-z0-9]+", sem_acento) if len(t) > 1]


def fusao_rrf(rankings: Sequence[Sequence[int]], k: int = CONSTANTE_RRF) -> list[int]:
    """Reciprocal Rank Fusion: combina rankings sem precisar calibrar escalas de score."""
    pontos: dict[int, float] = {}
    for ranking in rankings:
        for posicao, indice in enumerate(ranking, start=1):
            pontos[indice] = pontos.get(indice, 0.0) + 1.0 / (k + posicao)
    return sorted(pontos, key=lambda i: (-pontos[i], i))


def resolver_dispositivo(dispositivo: str = "auto") -> str:
    """Escolhe GPU quando houver. Na CPU o re-ranker fica ordens de grandeza mais lento."""
    if dispositivo != "auto":
        return dispositivo
    import torch

    return "cuda" if torch.cuda.is_available() else "cpu"


@lru_cache(maxsize=4)
def carregar_codificador(nome: str = MODELO_DENSO, dispositivo: str = "auto") -> Any:
    """Carrega (uma vez) um modelo sentence-transformers; meia precisão na GPU."""
    from sentence_transformers import SentenceTransformer

    dispositivo = resolver_dispositivo(dispositivo)
    modelo = SentenceTransformer(nome, device=dispositivo)
    return modelo.half() if dispositivo == "cuda" else modelo


@lru_cache(maxsize=2)
def carregar_reranker(nome: str = MODELO_RERANKER, dispositivo: str = "auto") -> Any:
    """Carrega (uma vez) o cross-encoder multilíngue."""
    from sentence_transformers import CrossEncoder

    dispositivo = resolver_dispositivo(dispositivo)
    modelo = CrossEncoder(nome, max_length=512, device=dispositivo)
    if dispositivo == "cuda":
        modelo.model.half()  # libera VRAM para o LLM local
    return modelo


@dataclass(frozen=True)
class Resultado:
    """Trecho recuperado e o score do último estágio aplicado."""

    trecho: Trecho
    score: float


class Recuperador:
    """Busca sobre os trechos da base, restrita aos documentos no escopo do ativo."""

    def __init__(self, trechos: Sequence[Trecho], dispositivo: str = "auto") -> None:
        self.trechos = list(trechos)
        self.dispositivo = dispositivo
        self._embeddings: np.ndarray | None = None

    def _densos(self, consulta: str, indices: Sequence[int]) -> list[tuple[int, float]]:
        codificador = carregar_codificador(MODELO_DENSO, self.dispositivo)
        if self._embeddings is None:
            self._embeddings = codificador.encode(
                [f"passage: {t.texto_contextual}" for t in self.trechos],
                normalize_embeddings=True,
            )
        vetor = codificador.encode([f"query: {consulta}"], normalize_embeddings=True)[0]
        scores = self._embeddings[list(indices)] @ vetor
        return sorted(
            zip(indices, map(float, scores), strict=True), key=lambda x: -x[1]
        )

    def _lexicais(self, consulta: str, indices: Sequence[int]) -> list[tuple[int, float]]:
        bm25 = BM25Okapi(
            [tokenizar_bm25(self.trechos[i].texto_contextual) for i in indices]
        )
        scores = bm25.get_scores(tokenizar_bm25(consulta))
        return sorted(
            zip(indices, map(float, scores), strict=True), key=lambda x: -x[1]
        )

    def buscar(
        self,
        consulta: str,
        documentos: set[str] | None = None,
        modo: str = "hibrido_rerank",
        top_k: int = 4,
        candidatos: int = 10,
    ) -> list[Resultado]:
        """Recupera os ``top_k`` trechos.

        Raises:
            ValueError: Se ``modo`` não for um dos modos suportados.
        """
        if modo not in MODOS:
            raise ValueError(f"modo desconhecido: {modo}")
        indices = [
            i
            for i, t in enumerate(self.trechos)
            if documentos is None or t.documento in documentos
        ]
        if not indices:
            return []

        if modo == "denso":
            pares = self._densos(consulta, indices)
        elif modo == "bm25":
            pares = self._lexicais(consulta, indices)
        else:
            ordem = fusao_rrf(
                [
                    [i for i, _ in self._densos(consulta, indices)],
                    [i for i, _ in self._lexicais(consulta, indices)],
                ]
            )
            if modo == "hibrido":
                pares = [(i, 1.0 / (p + 1)) for p, i in enumerate(ordem)]
            else:
                selecionados = ordem[:candidatos]
                reranker = carregar_reranker(MODELO_RERANKER, self.dispositivo)
                notas = reranker.predict(
                    [(consulta, self.trechos[i].texto_contextual) for i in selecionados]
                )
                pares = sorted(
                    zip(selecionados, map(float, notas), strict=True),
                    key=lambda x: -x[1],
                )
        return [Resultado(self.trechos[i], s) for i, s in pares[:top_k]]
