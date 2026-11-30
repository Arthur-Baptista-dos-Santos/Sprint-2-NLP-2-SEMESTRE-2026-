"""Monta o assistente com os limiares calibrados e o contexto operacional de cada ativo."""

from __future__ import annotations

import json
from pathlib import Path

import pandas as pd

from forzy_pln import DIR_EVIDENCIAS, DIR_LINHA_DE_BASE, alertas, sensores
from forzy_pln.assistente import Assistente
from forzy_pln.base import BOMBAS, carregar_base
from forzy_pln.recuperacao import Recuperador

ARQUIVO_CALIBRACAO = DIR_EVIDENCIAS / "calibracao.json"


def carregar_limiares(caminho: Path = ARQUIVO_CALIBRACAO) -> tuple[float, float]:
    """Lê os limiares de abstenção e de confiança alta gerados pela calibração.

    Raises:
        FileNotFoundError: Se a calibração ainda não foi executada.
    """
    dados = json.loads(caminho.read_text(encoding="utf-8"))
    return float(dados["limiar_abstencao"]), float(dados["limiar_confianca_alta"])


def contextos_operacionais() -> dict[str, str]:
    """Estado operacional por ativo.

    Motores MT usam os alertas simulados da Sprint 3 (resumos regenerados); BBA-001 e
    BBA-002 usam episódios detectados na telemetria real da Forzy.
    """
    dados = pd.read_csv(DIR_LINHA_DE_BASE / "alerts_raw.csv")
    contextos = {
        str(motor): "Origem: alertas simulados da Sprint 3.\n"
        + "\n".join(
            f"- {alertas.gerar_resumo(linha)}"
            for _, linha in grupo.sort_values("timestamp").tail(3).iterrows()
        )
        for motor, grupo in dados.groupby("motor_id")
    }
    episodios = sensores.detectar_episodios(sensores.carregar_iolink())
    for bomba in sorted(BOMBAS):
        contextos[bomba] = (
            "Origem: telemetria real IO-Link da Forzy.\n"
            + sensores.contexto_operacional(episodios, bomba)
        )
    return contextos


def montar_assistente(dispositivo: str = "auto") -> Assistente:
    """Assistente pronto para uso, com a configuração escolhida na avaliação."""
    abstencao, alta = carregar_limiares()
    return Assistente(Recuperador(carregar_base(), dispositivo), abstencao, alta)
