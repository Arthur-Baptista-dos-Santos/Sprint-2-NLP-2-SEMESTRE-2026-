"""Chunking por seção, com identificador estável e contexto hierárquico."""

from __future__ import annotations

import re
from dataclasses import dataclass
from pathlib import Path

from forzy_pln import DIR_DADOS

DIR_BASE = DIR_DADOS / "base_conhecimento"

FROTA = frozenset({"MT-005", "MT-011", "MT-017", "MT-029", "MT-042"})
BOMBAS = frozenset({"BBA-001", "BBA-002"})

# Documento -> ativos aos quais ele se aplica diretamente.
APLICABILIDADE: dict[str, frozenset[str]] = {
    "motor_mt042_manual.md": frozenset({"MT-042"}),
    "ficha_manutencao_geral.md": FROTA,
    "guia_diagnostico_plataforma_ims.md": BOMBAS,
}

PADRAO_ATIVO = re.compile(r"\b(MT|BBA)-?(\d{3})\b", re.IGNORECASE)


@dataclass(frozen=True)
class Trecho:
    """Unidade recuperável da base de conhecimento."""

    id: str
    documento: str
    secao: str
    caminho: str
    texto: str

    @property
    def texto_contextual(self) -> str:
        """Texto indexado: a hierarquia de títulos acompanha o corpo da seção."""
        return f"{self.caminho}\n{self.texto}"


def ativos_citados(texto: str) -> set[str]:
    """Identificadores de ativos mencionados em um texto."""
    return {f"{p.upper()}-{n}" for p, n in PADRAO_ATIVO.findall(texto)}


def fatiar_documento(nome: str, conteudo: str) -> list[Trecho]:
    """Fatia um manual Markdown por cabeçalhos numerados ``##`` e ``###``."""
    titulo = conteudo.splitlines()[0].lstrip("# ").strip()
    partes = re.split(r"(?m)^(#{2,3}) (.+)$", conteudo)
    trechos: list[Trecho] = []
    pai = ""
    for i in range(1, len(partes), 3):
        marcador, cabecalho, corpo = partes[i], partes[i + 1].strip(), partes[i + 2].strip()
        if marcador == "##":
            pai = cabecalho
        if not corpo:
            continue
        numero = re.match(r"[\d.]*\d", cabecalho)
        chave = numero.group(0) if numero else str(len(trechos) + 1)
        caminho = " > ".join(
            [titulo, pai, cabecalho] if marcador == "###" and pai else [titulo, cabecalho]
        )
        trechos.append(Trecho(f"{nome}#{chave}", nome, cabecalho, caminho, corpo))
    return trechos


def carregar_base(diretorio: Path = DIR_BASE) -> list[Trecho]:
    """Carrega e fatia todos os manuais da base de conhecimento."""
    trechos: list[Trecho] = []
    for arquivo in sorted(diretorio.glob("*.md")):
        trechos += fatiar_documento(arquivo.name, arquivo.read_text(encoding="utf-8"))
    return trechos


def documentos_no_escopo(ativo: str | None) -> set[str]:
    """Documentos consultáveis para o ativo em foco.

    Bombas usam apenas o guia da plataforma. Motores da frota usam a ficha geral e o manual
    do MT-042 (único manual detalhado, tratado como referência para os demais, com aviso).
    Sem ativo em foco, consulta-se a documentação da frota.
    """
    if ativo in BOMBAS:
        return {"guia_diagnostico_plataforma_ims.md"}
    return {"motor_mt042_manual.md", "ficha_manutencao_geral.md"}
