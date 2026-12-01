"""Classificação determinística de valores medidos nas faixas dos documentos.

Comparar números é tarefa de código, não de modelo de linguagem: na primeira avaliação o
LLM classificou 1,6 mm/s como crítico, embora o manual defina 1,0 a 2,0 mm/s como
moderado. Os limites abaixo são transcritos das seções citadas; um teste garante que eles
continuam presentes no texto dos documentos.
"""

from __future__ import annotations

import re
from dataclasses import dataclass

from forzy_pln.base import BOMBAS, FROTA

MANUAL = "motor_mt042_manual.md"
GUIA = "guia_diagnostico_plataforma_ims.md"

_NUMERO = r"(?<![\w.,-])(\d+(?:[.,]\d+)?)"
_VIBRACAO = re.compile(_NUMERO + r"\s*mm\s*/\s*s", re.IGNORECASE)
_ISOLAMENTO = re.compile(_NUMERO + r"\s*(?:MΩ|MOhm|megaohms?|megohms?)(?!\w)", re.IGNORECASE)
_GRAUS = _NUMERO + r"\s*(?:°\s*C|ºC|graus)"
_DESVIO = re.compile(_GRAUS + r"\s+(?:a mais\s+)?acima d[oe]\s+(?:baseline|normal)", re.IGNORECASE)
_TEMPERATURA = re.compile(_GRAUS, re.IGNORECASE)


@dataclass(frozen=True)
class Verificacao:
    """Resultado de uma comparação com a faixa documentada."""

    descricao: str
    secao: str


def _valor(texto: str) -> float:
    return float(texto.replace(",", "."))


def _vibracao_mt(v: float) -> str:
    if v > 2.0:
        return "faixa de alerta CRÍTICO (acima de 2.0 mm/s)"
    if v > 1.0:
        return "faixa de alerta MODERADO (entre 1.0 e 2.0 mm/s)"
    return "faixa do baseline (até 1.0 mm/s)"


def _isolamento_mt(v: float) -> str:
    if v < 1.0:
        return "abaixo de 1 MΩ: risco iminente de curto-circuito; desligar e NÃO reenergizar"
    if v < 5.0:
        return "abaixo do nominal de 5 MΩ: verificar umidade ou contaminação"
    return "igual ou superior ao nominal de 5 MΩ"


def _desvio_mt(v: float) -> str:
    if v > 20:
        return "faixa CRÍTICA (acima de +20°C)"
    if v > 10:
        return "faixa MODERADA (de +10°C a +20°C)"
    return "faixa LEVE (até +10°C)"


def _vibracao_bomba(v: float) -> str:
    if v > 4.5:
        return "condição de ALARME (acima de 4,5 mm/s)"
    if v >= 1.8:
        return "condição de ALERTA (entre 1,8 e 4,5 mm/s)"
    return "condição NORMAL (abaixo de 1,8 mm/s)"


def _temperatura_bomba(v: float) -> str:
    if v >= 42:
        return "nível CRÍTICO, prioridade P1 (igual ou superior a 42 °C)"
    if v >= 35:
        return "nível de ATENÇÃO, prioridade P2 (igual ou superior a 35 °C)"
    return "abaixo do limiar de atenção de 35 °C"


def verificar_faixas(pergunta: str, ativo: str | None) -> list[Verificacao]:
    """Classifica os valores com unidade citados na pergunta.

    Args:
        pergunta: Texto do operador.
        ativo: Ativo em foco. Bombas usam os limites do guia da plataforma; motores da
            frota usam o manual do MT-042 (referência quando não há manual próprio).
    """
    saidas: list[Verificacao] = []

    def registrar(rotulo: str, classificacao: str, secao: str) -> None:
        saidas.append(Verificacao(f"{rotulo} está na {classificacao}.", secao))

    if ativo in BOMBAS:
        for texto in _VIBRACAO.findall(pergunta):
            registrar(f"{texto} mm/s", _vibracao_bomba(_valor(texto)), f"{GUIA}#2")
        for texto in _TEMPERATURA.findall(pergunta):
            registrar(f"{texto} °C", _temperatura_bomba(_valor(texto)), f"{GUIA}#3")
        return saidas

    if ativo is not None and ativo not in FROTA:
        return saidas
    referencia = (
        f" Limite do manual do MT-042, usado como referência: não há manual do {ativo}."
        if ativo not in (None, "MT-042")
        else ""
    )
    for texto in _VIBRACAO.findall(pergunta):
        registrar(f"{texto} mm/s", _vibracao_mt(_valor(texto)), f"{MANUAL}#5")
    for texto in _ISOLAMENTO.findall(pergunta):
        registrar(f"{texto} MΩ", f"condição: {_isolamento_mt(_valor(texto))}", f"{MANUAL}#4")
    # Fronteira de palavra: "enrolamento" contém "rolamento".
    if not re.search(r"rolamentos?", pergunta, re.IGNORECASE):
        for texto in _DESVIO.findall(pergunta):
            registrar(
                f"Um desvio de {texto} °C no enrolamento",
                _desvio_mt(_valor(texto)),
                f"{MANUAL}#3",
            )
    return [Verificacao(v.descricao + referencia, v.secao) for v in saidas]
