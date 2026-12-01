"""Formatação do documento final no padrão ABNT (python-docx).

Referências de formato: NBR 14724 (apresentação), NBR 6024 (numeração das seções),
NBR 6027 (sumário), NBR 6028 (resumo) e normas de apresentação tabular do IBGE.

Decisões de legibilidade: texto todo em preto, sem preenchimento em tabelas, e nenhum
travessão (as legendas usam dois-pontos).
"""

from __future__ import annotations

import re
from collections.abc import Sequence
from pathlib import Path

from docx import Document
from docx.document import Document as Documento
from docx.enum.section import WD_SECTION
from docx.enum.style import WD_STYLE_TYPE
from docx.enum.table import WD_TABLE_ALIGNMENT
from docx.enum.text import WD_ALIGN_PARAGRAPH, WD_BREAK
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Cm, Pt, RGBColor

PRETO = RGBColor(0, 0, 0)
FONTE = "Arial"
RECUO = Cm(1.25)
LARGURA_UTIL_CM = 16.0
FONTE_PADRAO = "elaborado pelos autores (2026)."
TRAVESSOES = "‒–—―"

_contadores: dict[str, int] = {}


def sem_travessao(texto: str) -> str:
    """Troca travessões por pontuação; hifens de palavras compostas são mantidos."""
    texto = re.sub(rf"\s+[{TRAVESSOES}]\s+", ": ", texto)
    return re.sub(rf"\s*[{TRAVESSOES}]\s*", ", ", texto)


def _fixar_fonte(estilo, tamanho: float) -> None:
    """Aplica a fonte ao estilo, removendo as fontes de tema que teriam precedência."""
    estilo.font.name, estilo.font.size = FONTE, Pt(tamanho)
    estilo.font.color.rgb = PRETO
    fontes = estilo.element.get_or_add_rPr().get_or_add_rFonts()
    for atributo in ("w:asciiTheme", "w:hAnsiTheme", "w:eastAsiaTheme", "w:cstheme"):
        fontes.attrib.pop(qn(atributo), None)
    for atributo in ("w:ascii", "w:hAnsi", "w:eastAsia", "w:cs"):
        fontes.set(qn(atributo), FONTE)


def _estilo(doc: Documento, nome: str):
    if nome in [s.name for s in doc.styles]:
        return doc.styles[nome]
    estilo = doc.styles.add_style(nome, WD_STYLE_TYPE.PARAGRAPH)
    estilo.base_style = doc.styles["Normal"]
    return estilo


def _margens(secao) -> None:
    secao.page_height, secao.page_width = Cm(29.7), Cm(21.0)
    secao.top_margin, secao.left_margin = Cm(3), Cm(3)
    secao.bottom_margin, secao.right_margin = Cm(2), Cm(2)
    secao.header_distance = Cm(2)


def novo_documento() -> Documento:
    """Documento A4 com margens, fonte e estilos da ABNT."""
    _contadores.clear()
    doc = Document()
    _margens(doc.sections[0])
    normal = doc.styles["Normal"]
    _fixar_fonte(normal, 12)
    normal.paragraph_format.space_before = Pt(0)
    normal.paragraph_format.space_after = Pt(0)
    normal.paragraph_format.line_spacing = 1.5

    for nome in ("Heading 1", "Heading 2"):
        estilo = doc.styles[nome]
        _fixar_fonte(estilo, 12)
        estilo.font.bold, estilo.font.italic = True, False
        formato = estilo.paragraph_format
        formato.space_before, formato.space_after = Pt(0), Pt(18)
        formato.line_spacing, formato.keep_with_next = 1.5, True
    doc.styles["Heading 1"].font.all_caps = True
    doc.styles["Heading 1"].paragraph_format.page_break_before = True
    doc.styles["Heading 2"].paragraph_format.space_before = Pt(12)
    doc.styles["Heading 2"].paragraph_format.space_after = Pt(12)

    for nome in ("toc 1", "toc 2", "table of figures"):
        estilo = _estilo(doc, nome)
        # O Word reconhece seus estilos de índice pelo identificador interno.
        estilo.element.styleId = {"toc 1": "TOC1", "toc 2": "TOC2"}.get(nome, "TableofFigures")
        estilo.element.attrib.pop(qn("w:customStyle"), None)  # estilo nativo, não cópia
        _fixar_fonte(estilo, 12)
        estilo.paragraph_format.line_spacing = 1.0
        estilo.paragraph_format.space_after = Pt(6)
        estilo.paragraph_format.tab_stops.add_tab_stop(Cm(LARGURA_UTIL_CM), 2, 1)
    doc.styles["toc 1"].font.bold = True
    doc.styles["toc 1"].font.all_caps = True
    return doc


def _runs(paragrafo, texto: str) -> None:
    """Escreve o texto interpretando ``**negrito**``."""
    limpo = sem_travessao(texto.replace("`", ""))
    for indice, parte in enumerate(limpo.split("**")):
        if parte:
            paragrafo.add_run(parte).bold = indice % 2 == 1


def paragrafo(doc: Documento, texto: str, justificar: bool = True, recuo: bool = True):
    """Parágrafo de corpo com recuo de primeira linha."""
    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY if justificar else WD_ALIGN_PARAGRAPH.LEFT
    if recuo:
        p.paragraph_format.first_line_indent = RECUO
    _runs(p, texto)
    return p


def linha(
    doc: Documento,
    texto: str,
    alinhamento: int = WD_ALIGN_PARAGRAPH.CENTER,
    negrito: bool = False,
    tamanho: float = 12,
    antes: float = 0,
    depois: float = 0,
    maiusculas: bool = False,
    recuo_esquerdo: float = 0,
    espacamento: float = 1.5,
):
    """Linha avulsa para capa, folha de rosto e títulos sem numeração."""
    p = doc.add_paragraph()
    p.alignment = alinhamento
    formato = p.paragraph_format
    formato.space_before, formato.space_after = Pt(antes), Pt(depois)
    formato.left_indent, formato.line_spacing = Cm(recuo_esquerdo), espacamento
    run = p.add_run(sem_travessao(texto))
    run.bold, run.font.size, run.font.all_caps = negrito, Pt(tamanho), maiusculas
    return p


def titulo_sem_numero(doc: Documento, texto: str) -> None:
    """Título pré-textual, centralizado e fora do sumário."""
    linha(doc, texto, negrito=True, depois=18, maiusculas=True)


def secao_sem_numero(doc: Documento, texto: str) -> None:
    """Título pós-textual: centralizado, sem número e presente no sumário."""
    doc.add_heading(sem_travessao(texto), 1).alignment = WD_ALIGN_PARAGRAPH.CENTER


def alineas(doc: Documento, itens: Sequence[str]) -> None:
    """Alíneas identificadas por letras (NBR 6024)."""
    for indice, item in enumerate(itens):
        p = doc.add_paragraph()
        p.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
        p.paragraph_format.left_indent = Cm(1.9)
        p.paragraph_format.first_line_indent = Cm(-0.65)
        p.paragraph_format.tab_stops.add_tab_stop(Cm(1.9))
        _runs(p, f"{chr(ord('a') + indice)})\t{item}")


lista = alineas


def campo(paragrafo_alvo, instrucao: str, resultado: str = "") -> None:
    """Insere um campo do Word com resultado inicial opcional."""
    run = paragrafo_alvo.add_run()

    def caractere(tipo: str) -> None:
        elemento = OxmlElement("w:fldChar")
        elemento.set(qn("w:fldCharType"), tipo)
        run._r.append(elemento)

    caractere("begin")
    texto = OxmlElement("w:instrText")
    texto.set(qn("xml:space"), "preserve")
    texto.text = instrucao
    run._r.append(texto)
    caractere("separate")
    if resultado:
        valor = OxmlElement("w:t")
        valor.text = resultado
        run._r.append(valor)
    caractere("end")


def legenda(doc: Documento, tipo: str, titulo: str) -> None:
    """Identificação acima do elemento, numerada por campo (alimenta as listas)."""
    _contadores[tipo] = _contadores.get(tipo, 0) + 1
    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.LEFT
    p.paragraph_format.space_before, p.paragraph_format.space_after = Pt(12), Pt(4)
    p.paragraph_format.line_spacing, p.paragraph_format.keep_with_next = 1.0, True
    p.add_run(f"{tipo} ")
    campo(p, f" SEQ {tipo} \\* ARABIC ", str(_contadores[tipo]))
    p.add_run(f": {sem_travessao(titulo)}")
    for run in p.runs:
        run.font.size = Pt(10)


def escrever_fonte(doc: Documento, texto: str = FONTE_PADRAO) -> None:
    """Indicação de fonte abaixo do elemento, obrigatória pela NBR 14724."""
    p = doc.add_paragraph()
    p.paragraph_format.space_before, p.paragraph_format.space_after = Pt(4), Pt(12)
    p.paragraph_format.line_spacing = 1.0
    p.add_run(f"Fonte: {sem_travessao(texto)}").font.size = Pt(10)


def _bordas(tabela_docx, fechada: bool) -> None:
    """Quadro: todas as linhas. Tabela (IBGE): laterais abertas e sem linhas verticais."""
    propriedades = tabela_docx._tbl.tblPr
    bordas = OxmlElement("w:tblBorders")
    visiveis = {"top", "bottom"}
    if fechada:
        visiveis |= {"left", "right", "insideH", "insideV"}
    for lado in ("top", "left", "bottom", "right", "insideH", "insideV"):
        borda = OxmlElement(f"w:{lado}")
        borda.set(qn("w:val"), "single" if lado in visiveis else "nil")
        borda.set(qn("w:sz"), "6")
        borda.set(qn("w:color"), "000000")
        bordas.append(borda)
    propriedades.append(bordas)


def _linha_sob_cabecalho(celula) -> None:
    bordas = OxmlElement("w:tcBorders")
    inferior = OxmlElement("w:bottom")
    inferior.set(qn("w:val"), "single")
    inferior.set(qn("w:sz"), "6")
    inferior.set(qn("w:color"), "000000")
    bordas.append(inferior)
    celula._tc.get_or_add_tcPr().append(bordas)


def tabela(
    doc: Documento,
    cabecalho: Sequence[str],
    linhas: Sequence[Sequence[object]],
    larguras: Sequence[float] | None = None,
    fonte: float = 10,
    titulo: str = "Tabela: sem título",
    origem: str = FONTE_PADRAO,
) -> None:
    """Tabela (dados numéricos) ou quadro (texto), conforme o prefixo do título.

    Args:
        titulo: ``"Tabela: texto"`` ou ``"Quadro: texto"``.
        origem: Texto da linha de fonte.
    """
    tipo, texto = titulo.split(": ", 1)
    legenda(doc, tipo, texto)
    t = doc.add_table(rows=1, cols=len(cabecalho))
    t.style, t.alignment = "Normal Table", WD_TABLE_ALIGNMENT.CENTER
    _bordas(t, fechada=tipo == "Quadro")
    tamanho = min(fonte + 0.5, 10)
    for indice, valores in enumerate([cabecalho, *linhas]):
        celulas = t.rows[0].cells if indice == 0 else t.add_row().cells
        for coluna, valor in enumerate(valores):
            celula = celulas[coluna]
            celula.text = ""
            p = celula.paragraphs[0]
            p.paragraph_format.line_spacing = 1.0
            p.paragraph_format.space_before = p.paragraph_format.space_after = Pt(2)
            _runs(p, str(valor))
            for run in p.runs:
                run.font.size = Pt(tamanho)
                run.bold = indice == 0
            if indice == 0 and tipo == "Tabela":
                _linha_sob_cabecalho(celula)
    t.rows[0]._tr.get_or_add_trPr().append(OxmlElement("w:tblHeader"))
    if len(t.rows) <= 16:  # tabelas curtas ficam inteiras na mesma página
        for registro in t.rows[:-1]:
            for celula in registro.cells:
                for p in celula.paragraphs:
                    p.paragraph_format.keep_with_next = True
        for celula in t.rows[-1].cells:
            for p in celula.paragraphs:
                p.paragraph_format.keep_with_next = True  # mantém a linha de fonte junto
    total = sum(larguras) if larguras else 0
    escala = min(LARGURA_UTIL_CM / total, 1.0) if total else 1.0
    for registro in t.rows:
        registro._tr.get_or_add_trPr().append(OxmlElement("w:cantSplit"))
        if larguras:
            for coluna, largura in enumerate(larguras):
                registro.cells[coluna].width = Cm(largura * escala)
    escrever_fonte(doc, origem)


def citacao(doc: Documento, texto: str, titulo: str, origem: str) -> None:
    """Saída literal do sistema, apresentada como quadro."""
    legenda(doc, "Quadro", titulo)
    t = doc.add_table(rows=1, cols=1)
    t.style, t.alignment = "Normal Table", WD_TABLE_ALIGNMENT.CENTER
    _bordas(t, fechada=True)
    celula = t.rows[0].cells[0]
    celula.width = Cm(LARGURA_UTIL_CM)
    celula.text = sem_travessao(texto.strip())
    for p in celula.paragraphs:
        p.paragraph_format.line_spacing = 1.0
        for run in p.runs:
            run.font.size = Pt(10)
    escrever_fonte(doc, origem)


def figura(
    doc: Documento,
    caminho: Path,
    titulo: str,
    largura: float = 15.5,
    origem: str = FONTE_PADRAO,
) -> None:
    """Figura com identificação acima e fonte abaixo."""
    legenda(doc, "Figura", re.sub(rf"^Figura \d+\s*[:{TRAVESSOES}]\s*", "", titulo))
    doc.add_picture(str(caminho), width=Cm(min(largura, LARGURA_UTIL_CM)))
    imagem = doc.paragraphs[-1]
    imagem.alignment = WD_ALIGN_PARAGRAPH.CENTER
    imagem.paragraph_format.line_spacing, imagem.paragraph_format.keep_with_next = 1.0, True
    escrever_fonte(doc, origem)


def quebra_de_pagina(doc: Documento) -> None:
    """Inicia nova página."""
    doc.add_paragraph().add_run().add_break(WD_BREAK.PAGE)


def iniciar_parte_textual(doc: Documento, primeira_pagina: int) -> None:
    """Abre a seção textual, com numeração visível no canto superior direito.

    A NBR 14724 conta as folhas a partir da folha de rosto (a capa não conta), mas só
    mostra o número a partir da primeira folha textual.
    """
    secao = doc.add_section(WD_SECTION.NEW_PAGE)
    _margens(secao)
    # O primeiro título já abre a seção em página nova.
    secao.header.is_linked_to_previous = False
    cabecalho = secao.header.paragraphs[0]
    cabecalho.alignment = WD_ALIGN_PARAGRAPH.RIGHT
    campo(cabecalho, " PAGE ", str(primeira_pagina))
    for run in cabecalho.runs:
        run.font.size = Pt(10)
    numeracao = OxmlElement("w:pgNumType")
    numeracao.set(qn("w:start"), str(primeira_pagina))
    secao._sectPr.append(numeracao)
