"""Desenha a figura de arquitetura da solução (evidencias/figuras/arquitetura.png).

Uso:
    python scripts/gerar_figura.py
"""

from __future__ import annotations

import textwrap

from PIL import Image, ImageDraw, ImageFont

from forzy_pln import DIR_EVIDENCIAS

DESTINO = DIR_EVIDENCIAS / "figuras" / "arquitetura.png"
LARGURA, ALTURA = 2000, 1180
TINTA = (20, 20, 20)
# Caixas em branco; o único destaque de cor marca o que ainda não está integrado.
AZUL = LARANJA = VERDE = CINZA = (255, 255, 255)
DESTAQUE = (170, 30, 30)


def _fonte(tamanho: int, negrito: bool = False) -> ImageFont.FreeTypeFont:
    nome = "segoeuib.ttf" if negrito else "segoeui.ttf"
    return ImageFont.truetype(f"C:/Windows/Fonts/{nome}", tamanho)


def _caixa(
    d: ImageDraw.ImageDraw,
    x: int,
    y: int,
    largura: int,
    altura: int,
    titulo: str,
    texto: str,
    cor: tuple[int, int, int],
    borda: tuple[int, int, int] = TINTA,
) -> None:
    d.rounded_rectangle(
        (x, y, x + largura, y + altura),
        16,
        fill=cor,
        outline=borda,
        width=2 if borda == TINTA else 5,
    )
    d.text((x + 18, y + 12), titulo, font=_fonte(27, True), fill=TINTA)
    posicao = y + 54
    for linha in textwrap.wrap(texto, int(largura / 12.2)):
        d.text((x + 18, posicao), linha, font=_fonte(23), fill=TINTA)
        posicao += 31


def _seta(d: ImageDraw.ImageDraw, x1: int, y1: int, x2: int, y2: int) -> None:
    d.line((x1, y1, x2, y2), fill=TINTA, width=4)
    if x1 == x2:
        d.polygon([(x2, y2), (x2 - 10, y2 - 18), (x2 + 10, y2 - 18)], fill=TINTA)
    else:
        sentido = 1 if x2 > x1 else -1
        base = x2 - 18 * sentido
        d.polygon([(x2, y2), (base, y2 - 10), (base, y2 + 10)], fill=TINTA)


def principal() -> None:
    """Monta o diagrama em três faixas: dados, assistente e verificação."""
    imagem = Image.new("RGB", (LARGURA, ALTURA), "white")
    d = ImageDraw.Draw(imagem)

    d.text((40, 20), "1. Dados e alertas", font=_fonte(30, True), fill=TINTA)
    _caixa(
        d,
        40,
        75,
        450,
        170,
        "Telemetria real",
        "CSV IO-Link da Forzy, 7.183 amostras, dois pontos de medição (BBA-001 e BBA-002).",
        VERDE,
    )
    _caixa(
        d,
        530,
        75,
        450,
        170,
        "Episódios de alarme",
        "Limiares da plataforma com histerese. Cada episódio guarda arquivo e linhas de origem.",
        AZUL,
    )
    _caixa(
        d,
        1020,
        75,
        450,
        170,
        "Alertas simulados",
        "20 registros da Sprint 3 (motores MT). Texto por modelo e verificador de fidelidade.",
        CINZA,
    )
    _caixa(
        d,
        1510,
        75,
        450,
        170,
        "Contexto por ativo",
        "Alertas em português com a fonte, injetados no prompt do assistente.",
        LARANJA,
    )
    _seta(d, 490, 160, 530, 160)
    _seta(d, 1470, 160, 1510, 160)
    d.line((755, 245, 755, 285), fill=TINTA, width=4)
    d.line((755, 285, 1735, 285), fill=TINTA, width=4)
    _seta(d, 1735, 285, 1735, 247)

    d.text((40, 330), "2. Assistente (execução local)", font=_fonte(30, True), fill=TINTA)
    _caixa(
        d,
        40,
        385,
        450,
        200,
        "Pergunta + ativo",
        "Recusa imediata se o ativo não existe. "
        "O escopo define quais manuais podem ser consultados.",
        CINZA,
    )
    _caixa(
        d,
        530,
        385,
        450,
        200,
        "Busca híbrida",
        "e5-base e BM25, fusão RRF. Trechos por seção com a hierarquia de títulos.",
        AZUL,
    )
    _caixa(
        d,
        1020,
        385,
        450,
        200,
        "Re-ranking e porta",
        "bge-reranker-v2-m3. Abaixo do limiar calibrado, o assistente recusa sem chamar o LLM.",
        AZUL,
    )
    _caixa(
        d,
        1510,
        385,
        450,
        200,
        "Faixas em código",
        "Valores com unidade na pergunta são comparados com os limites dos documentos.",
        VERDE,
    )
    for x in (490, 980, 1470):
        _seta(d, x, 485, x + 40, 485)
    d.line((1735, 585, 1735, 630), fill=TINTA, width=4)
    d.line((1735, 630, 1245, 630), fill=TINTA, width=4)
    _seta(d, 1245, 630, 1245, 688)

    _caixa(
        d,
        1020,
        690,
        450,
        200,
        "LLM local",
        "qwen2.5:7b no Ollama, temperatura 0. Responde com os trechos, cita [F#] ou recusa.",
        LARANJA,
    )
    _caixa(
        d,
        530,
        690,
        450,
        200,
        "Verificação posterior",
        "Citações existentes, números sem lastro e aviso de limite emprestado do MT-042.",
        VERDE,
    )
    _caixa(
        d,
        40,
        690,
        450,
        200,
        "Resposta auditável",
        "Texto, fontes, verificações, avisos e nível de confiança calculado pelo sistema.",
        CINZA,
    )
    _seta(d, 1020, 790, 980, 790)
    _seta(d, 530, 790, 490, 790)

    d.text(
        (40, 945),
        "3. Fora do fluxo Python: plataforma IMS Forzy (web)",
        font=_fonte(30, True),
        fill=TINTA,
    )
    _caixa(
        d,
        40,
        1000,
        1920,
        140,
        "Ainda não integrados",
        "A plataforma tem assistente próprio "
        "(gpt-4o-mini com contexto do ativo, sem busca em documentos). O RAG descrito acima "
        "roda em um serviço Python separado, com interface local de demonstração.",
        "white",
        DESTAQUE,
    )

    DESTINO.parent.mkdir(parents=True, exist_ok=True)
    imagem.save(DESTINO)
    print("gravado", DESTINO.name)


if __name__ == "__main__":
    principal()
