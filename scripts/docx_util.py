"""Funções de formatação do documento final (python-docx)."""

from __future__ import annotations

from collections.abc import Sequence
from pathlib import Path

from docx import Document
from docx.document import Document as Documento
from docx.enum.section import WD_SECTION
from docx.enum.table import WD_TABLE_ALIGNMENT
from docx.enum.text import WD_ALIGN_PARAGRAPH, WD_BREAK
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Cm, Pt, RGBColor

AZUL = RGBColor(0x12, 0x2B, 0x45)
CINZA = RGBColor(0x55, 0x5F, 0x6B)


def novo_documento() -> Documento:
    """Documento A4 com margens e fonte no padrão ABNT NBR 14724."""
    doc = Document()
    secao = doc.sections[0]
    secao.page_height, secao.page_width = Cm(29.7), Cm(21.0)
    secao.top_margin, secao.left_margin = Cm(3), Cm(3)
    secao.bottom_margin, secao.right_margin = Cm(2), Cm(2)
    normal = doc.styles["Normal"]
    normal.font.name, normal.font.size = "Calibri", Pt(11.5)
    normal.element.rPr.rFonts.set(qn("w:eastAsia"), "Calibri")
    normal.paragraph_format.space_after = Pt(6)
    normal.paragraph_format.line_spacing = 1.15
    for nome, tamanho in (("Heading 1", 15), ("Heading 2", 13), ("Heading 3", 11.5)):
        estilo = doc.styles[nome]
        estilo.font.name, estilo.font.size = "Calibri", Pt(tamanho)
        estilo.font.color.rgb = AZUL
        estilo.paragraph_format.space_before = Pt(14 if nome == "Heading 1" else 10)
        estilo.paragraph_format.space_after = Pt(6)
        estilo.paragraph_format.keep_with_next = True
    return doc


def _runs(paragrafo, texto: str) -> None:
    """Interpreta ``**negrito**`` dentro de um parágrafo."""
    for indice, parte in enumerate(texto.replace("`", "").split("**")):
        if parte:
            paragrafo.add_run(parte).bold = indice % 2 == 1


def paragrafo(doc: Documento, texto: str, justificar: bool = True):
    """Parágrafo de corpo."""
    p = doc.add_paragraph()
    if justificar:
        p.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
    _runs(p, texto)
    return p


def lista(doc: Documento, itens: Sequence[str], numerada: bool = False) -> None:
    """Lista com marcadores ou numerada."""
    for item in itens:
        _runs(doc.add_paragraph(style="List Number" if numerada else "List Bullet"), item)


def _sombrear(celula, cor: str) -> None:
    propriedades = celula._tc.get_or_add_tcPr()
    sombra = OxmlElement("w:shd")
    sombra.set(qn("w:val"), "clear")
    sombra.set(qn("w:fill"), cor)
    propriedades.append(sombra)


def tabela(
    doc: Documento,
    cabecalho: Sequence[str],
    linhas: Sequence[Sequence[object]],
    larguras: Sequence[float] | None = None,
    fonte: float = 9.5,
    titulo: str | None = None,
) -> None:
    """Tabela com cabeçalho repetido, sombreado e larguras em centímetros."""
    if titulo:
        legenda(doc, titulo)
    t = doc.add_table(rows=1, cols=len(cabecalho))
    t.style, t.alignment = "Table Grid", WD_TABLE_ALIGNMENT.CENTER
    for linha_indice, valores in enumerate([cabecalho, *linhas]):
        celulas = t.rows[0].cells if linha_indice == 0 else t.add_row().cells
        for coluna, valor in enumerate(valores):
            celula = celulas[coluna]
            celula.text = ""
            p = celula.paragraphs[0]
            p.paragraph_format.space_after, p.paragraph_format.line_spacing = Pt(0), 1.0
            _runs(p, str(valor))
            for run in p.runs:
                run.font.size = Pt(fonte)
                run.bold = run.bold or linha_indice == 0
            if linha_indice == 0:
                _sombrear(celula, "DCE6F0")
    repetir = OxmlElement("w:tblHeader")
    t.rows[0]._tr.get_or_add_trPr().append(repetir)
    for linha in t.rows:
        linha._tr.get_or_add_trPr().append(OxmlElement("w:cantSplit"))
        if larguras:
            for coluna, largura in enumerate(larguras):
                linha.cells[coluna].width = Cm(largura)
    doc.add_paragraph().paragraph_format.space_after = Pt(2)


def legenda(doc: Documento, texto: str) -> None:
    """Legenda de tabela ou figura."""
    p = doc.add_paragraph()
    p.paragraph_format.space_after, p.paragraph_format.keep_with_next = Pt(3), True
    run = p.add_run(texto)
    run.font.size, run.font.color.rgb, run.bold = Pt(9.5), CINZA, True


def citacao(doc: Documento, texto: str) -> None:
    """Bloco de saída literal do sistema."""
    t = doc.add_table(rows=1, cols=1)
    t.style, t.alignment = "Table Grid", WD_TABLE_ALIGNMENT.CENTER
    celula = t.rows[0].cells[0]
    _sombrear(celula, "F3F4F6")
    celula.text = texto.strip()
    for p in celula.paragraphs:
        p.paragraph_format.space_after, p.paragraph_format.line_spacing = Pt(0), 1.0
        for run in p.runs:
            run.font.name, run.font.size = "Consolas", Pt(8.5)
    doc.add_paragraph().paragraph_format.space_after = Pt(2)


def figura(doc: Documento, caminho: Path, texto: str, largura: float = 15.5) -> None:
    """Imagem centralizada com legenda."""
    legenda(doc, texto)
    doc.add_picture(str(caminho), width=Cm(largura))
    doc.paragraphs[-1].alignment = WD_ALIGN_PARAGRAPH.CENTER


def quebra_de_pagina(doc: Documento) -> None:
    """Inicia nova página."""
    doc.add_paragraph().add_run().add_break(WD_BREAK.PAGE)


def campo(paragrafo_alvo, instrucao: str) -> None:
    """Insere um campo do Word (sumário ou número de página)."""
    run = paragrafo_alvo.add_run()
    for tipo, texto in (("begin", None), (None, instrucao), ("separate", None), ("end", None)):
        if texto is None:
            elemento = OxmlElement("w:fldChar")
            elemento.set(qn("w:fldCharType"), tipo)
        else:
            elemento = OxmlElement("w:instrText")
            elemento.set(qn("xml:space"), "preserve")
            elemento.text = texto
        run._r.append(elemento)


def numerar_paginas(doc: Documento) -> None:
    """Número de página no canto superior direito, exceto na capa."""
    secao = doc.sections[0]
    secao.different_first_page_header_footer = True
    p = secao.header.paragraphs[0]
    p.alignment = WD_ALIGN_PARAGRAPH.RIGHT
    campo(p, "PAGE")


__all__ = [
    "WD_SECTION",
    "campo",
    "citacao",
    "figura",
    "legenda",
    "lista",
    "novo_documento",
    "numerar_paginas",
    "paragrafo",
    "quebra_de_pagina",
    "tabela",
]
