"""Resumos textuais de alertas e verificação de fidelidade factual.

Evolui os templates da Sprint 3. A mudança principal: o sentido do desvio ("acima" ou
"abaixo") passa a ser calculado a partir do sinal. Na Sprint 3 o template moderado
escrevia "acima do baseline" mesmo para desvios negativos (alerta A010).
"""

from __future__ import annotations

import re
from collections.abc import Mapping
from typing import Any

import pandas as pd

NOMES_SENSOR: dict[str, str] = {
    "temp_enrolamento": "temperatura do enrolamento",
    "vibracao_radial": "vibração radial",
    "vibracao_axial": "vibração axial",
    "corrente_fase": "corrente de fase",
    "isolamento": "resistência de isolamento",
    "rolamento_temp": "temperatura do rolamento",
    "velocidade_vibracao": "velocidade de vibração",
    "temperatura": "temperatura",
}

RECOMENDACOES: dict[str, str] = {
    "temp_enrolamento": "verificação do sistema de refrigeração",
    "vibracao_radial": "inspeção do alinhamento e balanceamento",
    "vibracao_axial": "inspeção mecânica do acoplamento e rolamentos",
    "corrente_fase": "verificação da carga acoplada e do balanceamento de fases",
    "isolamento": "inspeção do sistema de isolamento elétrico",
    "rolamento_temp": "lubrificação e inspeção mecânica do rolamento",
    "velocidade_vibracao": "inspeção de alinhamento, balanceamento e fixação",
    "temperatura": "verificação de carga, ventilação e lubrificação",
}

MODELOS_TEXTO: dict[str, str] = {
    "leve": (
        "Alerta leve registrado no Motor {motor_id}. A {sensor} apresentou desvio de "
        "{desvio}{unidade} {sentido} do baseline ({valor}{unidade} vs. {baseline}{unidade}), "
        "em {timestamp}. Nenhuma ação imediata é necessária; recomenda-se apenas "
        "monitoramento contínuo. [fonte: {fonte}]"
    ),
    "moderado": (
        "Alerta moderado detectado no Motor {motor_id}. A {sensor} apresentou desvio de "
        "{desvio}{unidade} {sentido} do baseline ({valor}{unidade} vs. {baseline}{unidade}), "
        "registrado em {timestamp}. Recomenda-se {recomendacao} nas próximas 48 horas. "
        "[fonte: {fonte}]"
    ),
    "critico": (
        "Alerta CRÍTICO detectado no Motor {motor_id}. A {sensor} atingiu {valor}{unidade}, "
        "um desvio de {desvio}{unidade} {sentido} do baseline de {baseline}{unidade}, "
        "registrado em {timestamp}. Risco elevado de falha; recomenda-se {recomendacao} com "
        "prioridade máxima, avaliando parada imediata do equipamento. [fonte: {fonte}]"
    ),
}


def formatar_numero(valor: float) -> str:
    """Formata número sem zeros à direita (18.0 -> "18"; 2.10 -> "2.1")."""
    texto = f"{float(valor):.2f}".rstrip("0").rstrip(".")
    return "0" if texto in {"-0", ""} else texto


def sentido_desvio(desvio: float) -> str:
    """Devolve a locução de sentido coerente com o sinal do desvio."""
    return "acima" if desvio >= 0 else "abaixo"


def gerar_resumo(alerta: Mapping[str, Any], fonte: str | None = None) -> str:
    """Gera o resumo em linguagem natural de um alerta estruturado.

    Args:
        alerta: Campos ``alert_id``, ``motor_id``, ``timestamp``, ``sensor``,
            ``valor_medido``, ``baseline``, ``desvio``, ``unidade`` e ``nivel``.
        fonte: Rótulo de rastreabilidade. Por padrão usa o ``alert_id`` e o sensor.

    Raises:
        KeyError: Se o nível de severidade for desconhecido.
    """
    desvio = float(alerta["desvio"])
    sinal = "+" if desvio >= 0 else "-"
    return MODELOS_TEXTO[alerta["nivel"]].format(
        motor_id=alerta["motor_id"],
        sensor=NOMES_SENSOR.get(alerta["sensor"], alerta["sensor"]),
        desvio=f"{sinal}{formatar_numero(abs(desvio))}",
        sentido=sentido_desvio(desvio),
        unidade=alerta["unidade"],
        valor=formatar_numero(alerta["valor_medido"]),
        baseline=formatar_numero(alerta["baseline"]),
        timestamp=pd.Timestamp(alerta["timestamp"]).strftime("%d/%m/%Y %H:%M"),
        recomendacao=RECOMENDACOES.get(alerta["sensor"], "inspeção técnica"),
        fonte=fonte or f"{alerta['alert_id']}/{alerta['sensor']}",
    )


def verificar_fidelidade(resumo: str, alerta: Mapping[str, Any]) -> list[str]:
    """Confere se o texto é factualmente coerente com o registro de origem.

    ROUGE mede sobreposição de palavras e não percebe um "acima" trocado por "abaixo".
    Esta verificação cobre identificador, valores numéricos e sentido do desvio.

    Returns:
        Lista de problemas encontrados; vazia quando o resumo é fiel.
    """
    problemas: list[str] = []
    texto = resumo.lower()
    if str(alerta["motor_id"]).lower() not in texto:
        problemas.append("motor ausente")

    numeros = {abs(float(n)) for n in re.findall(r"\d+(?:\.\d+)?", resumo)}
    desvio = float(alerta["desvio"])
    for campo, esperado in (
        ("valor_medido", float(alerta["valor_medido"])),
        ("baseline", float(alerta["baseline"])),
        ("desvio", abs(desvio)),
    ):
        # Resumos leves/moderados citam valor e baseline entre parênteses; todos citam os três.
        if not any(abs(n - abs(esperado)) < 1e-6 for n in numeros):
            problemas.append(f"{campo} ausente ou divergente")

    # Só as locuções que descrevem o desvio em relação ao baseline contam.
    afirmados = set(re.findall(r"\b(acima|abaixo) d[oe] baseline", texto))
    if desvio < 0 and "acima" in afirmados:
        problemas.append("sentido invertido: desvio negativo descrito como 'acima'")
    if desvio > 0 and "abaixo" in afirmados:
        problemas.append("sentido invertido: desvio positivo descrito como 'abaixo'")
    return problemas


def gerar_relatorio(alertas: pd.DataFrame, periodo: str) -> str:
    """Consolida os alertas do período em um relatório com rastreabilidade por afirmação."""
    ordem = {"critico": 0, "moderado": 1, "leve": 2}
    contagem = alertas["nivel"].value_counts()
    linhas = [
        f"# Relatório Operacional — {periodo}",
        "",
        f"No período foram emitidos **{len(alertas)} alertas**: "
        f"**{contagem.get('critico', 0)} críticos**, **{contagem.get('moderado', 0)} moderados** "
        f"e **{contagem.get('leve', 0)} leves**.",
        "",
        "## Equipamentos em risco",
        "",
    ]
    risco = alertas[alertas["nivel"].isin(["critico", "moderado"])]
    if risco.empty:
        linhas.append("Nenhum equipamento com desvio moderado ou crítico no período.")
    for motor, grupo in risco.groupby("motor_id"):
        pior = "crítico" if (grupo["nivel"] == "critico").any() else "moderado"
        sensores = ", ".join(sorted({NOMES_SENSOR.get(s, s) for s in grupo["sensor"]}))
        ids = ", ".join(grupo["alert_id"].astype(str))
        linhas.append(f"- **{motor}** (nível {pior}): {sensores}. Origem: {ids}.")
    linhas += ["", "## Recomendações preliminares", ""]
    ordenado = risco.assign(_ordem=risco["nivel"].map(ordem)).sort_values(
        ["_ordem", "timestamp"]
    )
    for _, alerta in ordenado.iterrows():
        prazo = "com prioridade máxima" if alerta["nivel"] == "critico" else "em até 48h"
        recomendacao = RECOMENDACOES.get(alerta["sensor"], "inspeção técnica")
        linhas.append(f"- [{alerta['alert_id']}] {alerta['motor_id']}: {recomendacao} {prazo}.")
    return "\n".join(linhas) + "\n"
