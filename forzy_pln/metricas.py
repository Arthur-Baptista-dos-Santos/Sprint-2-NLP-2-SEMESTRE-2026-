"""Métricas de avaliação: ROUGE com acentos, recuperação, fatos e intervalos de confiança."""

from __future__ import annotations

import math
import re
from collections.abc import Callable, Iterable, Sequence

import numpy as np
from rouge_score import rouge_scorer


class TokenizadorPortugues:
    """Tokenizador que preserva letras acentuadas.

    O tokenizador padrão do ``rouge_score`` substitui tudo que não é ``[a-z0-9]`` por
    espaço; assim "vibração" vira os tokens "vibra" e "o", o que distorce o ROUGE em
    português.
    """

    def tokenize(self, text: str) -> list[str]:
        """Separa o texto em palavras e números, mantendo acentos."""
        return re.findall(r"[^\W_]+", text.lower())


def rouge_medio(
    referencias: Sequence[str], hipoteses: Sequence[str], acentos: bool = True
) -> dict[str, float]:
    """Média do F-measure de ROUGE-1, ROUGE-2 e ROUGE-L.

    Args:
        referencias: Textos de referência.
        hipoteses: Textos gerados, na mesma ordem.
        acentos: ``True`` usa o tokenizador em português; ``False`` reproduz o padrão.
    """
    tipos = ["rouge1", "rouge2", "rougeL"]
    avaliador = rouge_scorer.RougeScorer(
        tipos, use_stemmer=False, tokenizer=TokenizadorPortugues() if acentos else None
    )
    pares = [avaliador.score(r, h) for r, h in zip(referencias, hipoteses, strict=True)]
    return {t: float(np.mean([p[t].fmeasure for p in pares])) for t in tipos}


def hit_em_k(recuperados: Sequence[str], esperados: Iterable[str], k: int) -> float:
    """1.0 se alguma seção esperada aparece entre as ``k`` primeiras."""
    return float(bool(set(recuperados[:k]) & set(esperados)))


def reciproco_do_rank(recuperados: Sequence[str], esperados: Iterable[str]) -> float:
    """Inverso da posição da primeira seção correta (0 se não recuperada)."""
    alvo = set(esperados)
    for posicao, item in enumerate(recuperados, start=1):
        if item in alvo:
            return 1.0 / posicao
    return 0.0


def ndcg_em_k(recuperados: Sequence[str], esperados: Iterable[str], k: int) -> float:
    """nDCG binário nas ``k`` primeiras posições."""
    alvo = set(esperados)
    dcg = sum(
        1.0 / math.log2(i + 1) for i, item in enumerate(recuperados[:k], start=1) if item in alvo
    )
    ideal = sum(1.0 / math.log2(i + 1) for i in range(1, min(len(alvo), k) + 1))
    return dcg / ideal if ideal else 0.0


def _normalizar(texto: str) -> str:
    return re.sub(r"\s+", " ", texto.lower().replace(",", ".")).strip()


def cobertura_de_fatos(resposta: str, fatos: Sequence[Sequence[str]]) -> float:
    """Fração dos fatos obrigatórios presentes na resposta.

    Cada fato é uma lista de formas aceitas; basta uma delas aparecer. É um critério
    determinístico e auditável, mas não julga se o restante da resposta está correto.
    """
    if not fatos:
        return 1.0
    texto = _normalizar(resposta)

    def presente(forma: str) -> bool:
        alvo = _normalizar(forma)
        if re.fullmatch(r"[\d.]+", alvo):
            return bool(re.search(rf"(?<![\d.]){re.escape(alvo)}(?!\d|\.\d)", texto))
        return alvo in texto

    return sum(any(presente(f) for f in formas) for formas in fatos) / len(fatos)


def intervalo_bootstrap(
    valores: Sequence[float],
    estatistica: Callable[[np.ndarray], float] = lambda a: float(a.mean()),
    reamostras: int = 5000,
    confianca: float = 0.95,
    semente: int = 42,
) -> tuple[float, float, float]:
    """Estimativa pontual e intervalo percentílico por bootstrap.

    Returns:
        Tupla ``(estimativa, limite_inferior, limite_superior)``.
    """
    dados = np.asarray(valores, dtype=float)
    if dados.size == 0:
        raise ValueError("bootstrap exige ao menos um valor")
    gerador = np.random.default_rng(semente)
    amostras = gerador.integers(0, dados.size, size=(reamostras, dados.size))
    distribuicao = np.array([estatistica(dados[idx]) for idx in amostras])
    cauda = (1 - confianca) / 2
    baixo, alto = np.quantile(distribuicao, [cauda, 1 - cauda])
    return estatistica(dados), float(baixo), float(alto)


def intervalo_wilson(acertos: int, total: int, z: float = 1.959964) -> tuple[float, float]:
    """Intervalo de Wilson de 95% para uma proporção.

    Ao contrário do bootstrap, não colapsa em [1, 1] quando todos os casos acertam.

    Raises:
        ValueError: Se ``total`` não for positivo ou ``acertos`` estiver fora do intervalo.
    """
    if total <= 0 or not 0 <= acertos <= total:
        raise ValueError("contagens inválidas")
    p = acertos / total
    base = 1 + z**2 / total
    centro = (p + z**2 / (2 * total)) / base
    margem = z * math.sqrt(p * (1 - p) / total + z**2 / (4 * total**2)) / base
    return max(centro - margem, 0.0), min(centro + margem, 1.0)


def dividir_em_frases(texto: str) -> list[str]:
    """Divide a resposta em afirmações, removendo citações e rótulos de fonte."""
    limpo = re.sub(r"\[[^\]]*\]", " ", texto)
    limpo = re.sub(r"(?im)^\s*(fontes?|confiança)\s*:.*$", " ", limpo)
    partes = re.split(r"(?<=[.!?;])\s+(?=[A-ZÀ-Ú0-9])|\n+", limpo)
    frases = [re.sub(r"^\s*(?:[-*•]|\d+[.)])\s*", "", p).strip() for p in partes]
    return [f for f in frases if len(f.split()) >= 4]
