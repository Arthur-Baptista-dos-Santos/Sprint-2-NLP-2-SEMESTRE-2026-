"""Prepara as figuras do documento: tons claros, sem cores e com recorte para leitura.

As capturas originais continuam intactas em ``evidencias/prints*``. Aqui há somente
recorte, conversão para tons de cinza e, nas telas escuras, inversão de luminosidade.
Nenhum texto é editado. Na plataforma, o recorte deixa de fora o painel lateral de
alertas.
"""

from __future__ import annotations

from pathlib import Path

from PIL import Image, ImageChops, ImageOps, ImageStat

from forzy_pln import DIR_EVIDENCIAS

DESTINO = DIR_EVIDENCIAS / "figuras" / "impressao"
TOPO = 96  # cabeçalho da interface de demonstração
PAINEL_CONVERSA = (422, 1418)  # colunas do painel de conversa, em pixels
LARGURA_PLATAFORMA = 1086  # antes do painel lateral de alertas


def _clarear(imagem: Image.Image) -> Image.Image:
    cinza = ImageOps.grayscale(imagem)
    if ImageStat.Stat(cinza).mean[0] < 110:
        cinza = ImageOps.invert(cinza)
    cinza = ImageOps.autocontrast(cinza, cutoff=(0, 1))
    # Gama maior que 1 escurece os tons médios: o texto secundário fica legível no papel.
    return cinza.point(lambda v: round(255 * (v / 255) ** 1.9))


def _aparar_base(imagem: Image.Image, margem: int = 14) -> Image.Image:
    """Remove a faixa vazia inferior."""
    fundo = Image.new("L", imagem.size, imagem.getpixel((2, imagem.height - 2)))
    caixa = ImageChops.difference(imagem, fundo).point(lambda v: 255 if v > 6 else 0).getbbox()
    if caixa is None:
        return imagem
    return imagem.crop((0, 0, imagem.width, min(caixa[3] + margem, imagem.height)))


def preparar_figuras() -> list[Path]:
    """Gera as versões para impressão e devolve os caminhos criados."""
    criadas: list[Path] = []
    for origem in sorted((DIR_EVIDENCIAS / "prints").glob("*.png")):
        imagem = Image.open(origem).convert("RGB")
        # O cenário mecânico fica inteiro para mostrar o estado operacional injetado.
        esquerda, direita = (0, imagem.width) if origem.stem.startswith("02_") else PAINEL_CONVERSA
        recorte = _aparar_base(_clarear(imagem.crop((esquerda, TOPO, direita, imagem.height))))
        destino = DESTINO / "prints" / origem.name
        destino.parent.mkdir(parents=True, exist_ok=True)
        recorte.save(destino)
        criadas.append(destino)
    for origem in sorted((DIR_EVIDENCIAS / "prints_plataforma").glob("*.png")):
        imagem = Image.open(origem).convert("RGB")
        recorte = _clarear(imagem.crop((0, 0, LARGURA_PLATAFORMA, imagem.height)))
        destino = DESTINO / "plataforma" / origem.name
        destino.parent.mkdir(parents=True, exist_ok=True)
        recorte.save(destino)
        criadas.append(destino)
    return criadas


if __name__ == "__main__":
    print(len(preparar_figuras()), "figuras preparadas")
