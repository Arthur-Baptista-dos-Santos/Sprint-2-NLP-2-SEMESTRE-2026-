"""Ingestão da telemetria real da Forzy e geração de episódios de alarme rastreáveis.

Fonte: exportação IO-Link ``forzy_iolink_2026-05-19.csv`` (dois pontos de medição, cada um
com velocidade, aceleração e temperatura), a mesma usada pela plataforma IMS Forzy.

Os limiares são os configurados na plataforma (README do FORZY-PRINCIPAL):
velocidade 1,8 e 4,5 mm/s; temperatura 35 e 42 °C; histerese de 10% para limpar o alarme.
São parâmetros de operação do protótipo, não uma certificação de conformidade normativa.
"""

from __future__ import annotations

from dataclasses import asdict, dataclass
from pathlib import Path

import pandas as pd

from forzy_pln import DIR_SENSORES

ARQUIVO_IOLINK = DIR_SENSORES / "forzy_iolink_2026-05-19.csv"
LINHAS_CABECALHO = 3
ATIVOS = {1: "BBA-001", 2: "BBA-002"}
HISTERESE = 0.10
INTERVALO_MAXIMO_S = 60.0


@dataclass(frozen=True)
class Limiar:
    """Par de limiares (atenção e alarme) de uma grandeza."""

    atencao: float
    alarme: float
    unidade: str
    nome: str


LIMIARES: dict[str, Limiar] = {
    "velocidade_vibracao": Limiar(1.8, 4.5, "mm/s", "velocidade de vibração"),
    "temperatura": Limiar(35.0, 42.0, "°C", "temperatura"),
}


@dataclass(frozen=True)
class Episodio:
    """Intervalo contínuo em que uma grandeza permaneceu em alarme."""

    episodio_id: str
    ativo: str
    grandeza: str
    nivel: str
    inicio: str
    fim: str
    pico: float
    limiar: float
    unidade: str
    amostras: int
    arquivo: str
    linha_inicio: int
    linha_fim: int
    linha_pico: int

    @property
    def rastro(self) -> str:
        """Referência que permite abrir o CSV e conferir a medição."""
        return f"{self.arquivo}:L{self.linha_inicio}-L{self.linha_fim} (pico L{self.linha_pico})"


def carregar_iolink(caminho: Path = ARQUIVO_IOLINK) -> pd.DataFrame:
    """Lê a exportação IO-Link preservando o número da linha original no arquivo."""
    colunas = ["timestamp", "bytes1", "bytes2", "v1", "a1", "t1", "v2", "a2", "t2"]
    dados = pd.read_csv(
        caminho, sep=";", skiprows=LINHAS_CABECALHO, header=None, names=colunas
    )
    dados["linha"] = dados.index + LINHAS_CABECALHO + 1
    dados["timestamp"] = pd.to_datetime(dados["timestamp"], format="ISO8601")
    return dados.drop(columns=["bytes1", "bytes2"])


def _nivel(valor: float, limiar: Limiar, ativo: str | None) -> str | None:
    """Aplica limiar com histerese: o alarme só limpa 10% abaixo do ponto de disparo."""
    if valor >= limiar.alarme or (
        ativo == "critico" and valor >= limiar.alarme * (1 - HISTERESE)
    ):
        return "critico"
    if valor >= limiar.atencao or (
        ativo is not None and valor >= limiar.atencao * (1 - HISTERESE)
    ):
        return "moderado"
    return None


def detectar_episodios(
    dados: pd.DataFrame, arquivo: str = ARQUIVO_IOLINK.name
) -> list[Episodio]:
    """Agrupa amostras consecutivas de mesmo nível em episódios.

    Um episódio termina quando o nível muda ou quando há lacuna maior que 60 s na série.
    """
    episodios: list[Episodio] = []
    for indice, ativo in ATIVOS.items():
        for grandeza, limiar in LIMIARES.items():
            coluna = f"{'v' if grandeza == 'velocidade_vibracao' else 't'}{indice}"
            estado: str | None = None
            bloco: list[tuple[pd.Timestamp, float, int]] = []

            def fechar(
                nivel: str,
                trecho: list[tuple[pd.Timestamp, float, int]],
                ativo: str = ativo,
                grandeza: str = grandeza,
                limiar: Limiar = limiar,
            ) -> None:
                pico = max(trecho, key=lambda item: item[1])
                episodios.append(
                    Episodio(
                        episodio_id="",
                        ativo=ativo,
                        grandeza=grandeza,
                        nivel=nivel,
                        inicio=trecho[0][0].isoformat(),
                        fim=trecho[-1][0].isoformat(),
                        pico=float(pico[1]),
                        limiar=limiar.alarme if nivel == "critico" else limiar.atencao,
                        unidade=limiar.unidade,
                        amostras=len(trecho),
                        arquivo=arquivo,
                        linha_inicio=trecho[0][2],
                        linha_fim=trecho[-1][2],
                        linha_pico=pico[2],
                    )
                )

            for instante, valor, linha in zip(
                dados["timestamp"], dados[coluna], dados["linha"], strict=True
            ):
                lacuna = bool(bloco) and (
                    (instante - bloco[-1][0]).total_seconds() > INTERVALO_MAXIMO_S
                )
                novo = _nivel(float(valor), limiar, None if lacuna else estado)
                if bloco and (novo != estado or lacuna):
                    assert estado is not None
                    fechar(estado, bloco)
                    bloco = []
                estado = novo
                if novo is not None:
                    bloco.append((instante, float(valor), int(linha)))
            if bloco and estado is not None:
                fechar(estado, bloco)

    episodios.sort(key=lambda e: (e.inicio, e.ativo, e.grandeza))
    return [
        Episodio(**{**asdict(e), "episodio_id": f"EP{i:03d}"})
        for i, e in enumerate(episodios, start=1)
    ]


def _br(valor: float) -> str:
    return f"{valor:.2f}".rstrip("0").rstrip(".").replace(".", ",")


def narrar_episodio(episodio: Episodio) -> str:
    """Resumo em português de um episódio, com a linha de origem no CSV."""
    nivel = "CRÍTICO" if episodio.nivel == "critico" else "moderado"
    acao = (
        "avaliar parada e inspecionar o conjunto imediatamente"
        if episodio.nivel == "critico"
        else "monitorar e planejar inspeção"
    )
    nome = LIMIARES[episodio.grandeza].nome
    inicio = pd.Timestamp(episodio.inicio).strftime("%d/%m/%Y %H:%M:%S")
    fim = pd.Timestamp(episodio.fim).strftime("%H:%M:%S")
    return (
        f"Alerta {nivel} no ativo {episodio.ativo}: {nome} com pico de "
        f"{_br(episodio.pico)} {episodio.unidade} (limiar {_br(episodio.limiar)} "
        f"{episodio.unidade}), entre {inicio} e {fim}, em {episodio.amostras} amostras. "
        f"Ação sugerida: {acao}. [fonte: {episodio.episodio_id} | {episodio.rastro}]"
    )


def contexto_operacional(episodios: list[Episodio], ativo: str, maximo: int = 4) -> str:
    """Monta o bloco de estado operacional injetado no prompt do assistente.

    Prioriza os episódios críticos de maior duração, depois os moderados.
    """
    do_ativo = [e for e in episodios if e.ativo == ativo]
    if not do_ativo:
        return f"Nenhum episódio de alarme registrado para {ativo}."
    do_ativo.sort(key=lambda e: (e.nivel != "critico", -e.amostras))
    return "\n".join(f"- {narrar_episodio(e)}" for e in do_ativo[:maximo])
