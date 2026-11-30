"""Classificadores textuais de eventos operacionais, avaliados sob o mesmo protocolo."""

from __future__ import annotations

from collections.abc import Sequence
from typing import Any

import numpy as np

from forzy_pln.recuperacao import MODELO_DENSO, carregar_codificador

CATEGORIAS = (
    "manutenção corretiva",
    "manutenção preventiva",
    "anomalia elétrica",
    "anomalia mecânica",
    "operação normal",
)

MODELO_NLI_INGLES = "facebook/bart-large-mnli"
MODELO_NLI_MULTI = "MoritzLaurer/mDeBERTa-v3-base-xnli-multilingual-nli-2mil7"

# Hipóteses descritivas: em vez do rótulo nu, descrevem o que distingue cada classe.
# Regra de exclusividade: intervenção (feita ou agendada) é manutenção; condição observada
# é anomalia ou operação normal.
HIPOTESES: dict[str, str] = {
    "manutenção corretiva": "um conserto ou troca de peça feito depois de uma falha",
    "manutenção preventiva": "um serviço de manutenção programado, de rotina, sem falha",
    "anomalia elétrica": "um problema elétrico observado, como corrente, isolamento ou "
    "aquecimento do enrolamento",
    "anomalia mecânica": "um problema mecânico observado, como vibração, ruído, rolamento "
    "ou alinhamento",
    "operação normal": "um equipamento funcionando normalmente, sem problemas",
}


def classificar_nli(
    textos: Sequence[str],
    modelo: str,
    hipoteses: dict[str, str] | None = None,
    template: str = "Este texto descreve {}.",
    dispositivo: int = -1,
    pipeline_pronto: Any = None,
) -> list[str]:
    """Classificação zero-shot por inferência de linguagem natural."""
    if pipeline_pronto is None:
        from transformers import pipeline

        pipeline_pronto = pipeline(
            "zero-shot-classification", model=modelo, device=dispositivo
        )
    rotulos = hipoteses or {c: c for c in CATEGORIAS}
    inverso = {descricao: categoria for categoria, descricao in rotulos.items()}
    saidas = pipeline_pronto(
        list(textos),
        candidate_labels=list(inverso),
        hypothesis_template=template,
        batch_size=8,
    )
    return [inverso[s["labels"][0]] for s in saidas]


class ClassificadorPrototipos:
    """Few-shot por centróide: poucos exemplos rotulados por classe, sem treino de rede."""

    def __init__(self, modelo: str = MODELO_DENSO, dispositivo: str = "auto") -> None:
        self.modelo = modelo
        self.dispositivo = dispositivo
        self.classes: list[str] = []
        self.centroides: np.ndarray | None = None

    def _vetores(self, textos: Sequence[str]) -> np.ndarray:
        codificador = carregar_codificador(self.modelo, self.dispositivo)
        return np.asarray(
            codificador.encode(
                [f"query: {t}" for t in textos], normalize_embeddings=True
            )
        )

    def treinar(
        self, textos: Sequence[str], rotulos: Sequence[str]
    ) -> ClassificadorPrototipos:
        """Calcula um centróide normalizado por classe."""
        vetores = self._vetores(textos)
        self.classes = sorted(set(rotulos))
        medias = np.stack(
            [
                vetores[[r == classe for r in rotulos]].mean(axis=0)
                for classe in self.classes
            ]
        )
        self.centroides = medias / np.linalg.norm(medias, axis=1, keepdims=True)
        return self

    def prever(self, textos: Sequence[str]) -> list[str]:
        """Atribui a classe do centróide mais próximo.

        Raises:
            RuntimeError: Se chamado antes de ``treinar``.
        """
        if self.centroides is None:
            raise RuntimeError("classificador não treinado")
        similaridades = self._vetores(textos) @ self.centroides.T
        return [self.classes[i] for i in similaridades.argmax(axis=1)]


def classificar_por_regras(sensor: str, nivel: str, desvio: float) -> str:
    """Regra determinística da Sprint 3, mantida para comparação."""
    eletrico = sensor in ("temp_enrolamento", "corrente_fase", "isolamento")
    if nivel == "critico":
        return "manutenção corretiva"
    if nivel == "moderado":
        return "anomalia elétrica" if eletrico else "anomalia mecânica"
    if nivel == "leve" and 0 < desvio <= 5:
        return "manutenção preventiva" if not eletrico else "operação normal"
    return "operação normal"
