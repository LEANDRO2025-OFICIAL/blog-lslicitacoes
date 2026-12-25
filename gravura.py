"""Capas do blog: gravura de linhas, como a de cédula, desenhada a partir do endereço do texto.

Cada tema tem uma família de desenho; cada texto, uma variação própria e sempre igual a cada geração.
"""
import math, zlib

LARG, ALT = 640, 480
TINTAS = ('<linearGradient id="t" x1="0" y1="0" x2="1" y2=".8"><stop stop-color="#fff4d4"/>'
          '<stop offset=".42" stop-color="#eebe67"/><stop offset=".75" stop-color="#b67c32"/>'
          '<stop offset="1" stop-color="#ffe7a7"/></linearGradient>')


def sorteio(chave):
    n = zlib.crc32(chave.encode())

    def entre(a, b):
        nonlocal n
        n = (n * 1103515245 + 12345) & 0x7FFFFFFF
        return a + (b - a) * (n >> 8) / (0x7FFFFFFF >> 8)
    return entre


def caminho(pontos, fecha=False):
    return "M" + "L".join(f"{x:.1f} {y:.1f}" for x, y in pontos) + ("Z" if fecha else "")


def anel(raio, lobos, fundo, torcao=0):
    """Curva fechada ondulada; repetida em leque, vira a roseta."""
    passos = 16 * lobos
    pts = []
    for i in range(passos):
        a = 2 * math.pi * i / passos
        r = raio * (1 + fundo * math.sin(lobos * a) + torcao * math.sin(2 * lobos * a + 1))
        pts.append((r * math.cos(a), r * math.sin(a)))
    return caminho(pts, True)


def leque(ident, lobos, n, abre=1):
    """Cópias giradas dentro de um lobo. Com abre < 1 o desenho não fecha e a forma do anel aparece."""
    giro = 360 / lobos / n * abre
    return "".join(f'<use href="#{ident}" transform="rotate({i * giro:.2f})"/>' for i in range(n))


def roseta(s, x, y, escala, prefixo):
    a, b = round(s(2.5, 6.5)), round(s(4, 9))
    defs = (f'<path id="{prefixo}a" d="{anel(172, a, s(.14, .3), s(0, .09))}"/>'
            f'<path id="{prefixo}b" d="{anel(84, b, s(.14, .28))}"/>')
    return defs, (f'<g transform="translate({x} {y}) scale({escala:.2f}) rotate({s(0, 60):.1f})">'
                  f'{leque(prefixo + "a", a, 24, s(.4, .7))}{leque(prefixo + "b", b, 14, .6)}</g>')


def licitacoes(s):
    return roseta(s, round(s(300, 400)), round(s(215, 265)), s(1.0, 1.2), "r")


def contratos(s):
    """Dois anéis presos um ao outro: as duas partes do contrato."""
    d1, g1 = roseta(s, 222, 240, .82, "r")
    d2, g2 = roseta(s, 418, 240, .82, "s")
    return d1 + d2, g1 + g2


def concessoes(s):
    """Feixes contínuos que atravessam a capa, como estrada, trilho e linha de transmissão."""
    defs, corpo = "", ""
    for i in range(2):
        ondas, fase = s(1.1, 2.4), s(0, 6)
        pts = [(x, 100 * math.sin(fase + ondas * 2 * math.pi * x / 900) * (.72 + .28 * math.cos(x / 150 + fase)))
               for x in range(-60, 901, 15)]
        defs += f'<path id="f{i}" d="{caminho(pts)}"/>'
        n = 25
        usos = "".join(f'<use href="#f{i}" transform="translate(0 {(j - n // 2) * 2.4:.1f}) scale(1 {1 - 2 * j / (n - 1):.3f})"/>'
                       for j in range(n))
        corpo += (f'<g transform="translate({-60 - 60 * i} {150 + 190 * i}) '
                  f'rotate({s(-13, 13):.1f} 380 0)">{usos}</g>')
    return defs, corpo


def leiloes(s):
    """Lances que saem do mesmo centro e se cruzam."""
    curva, n = s(40, 200), 4 * round(s(8, 17))
    defs = (f'<path id="l" d="M46 0C110 {-curva:.0f} 190 {curva:.0f} 255 {s(-30, 30):.0f}S330 {-curva * .6:.0f} 420 0"/>'
            f'<path id="c" d="{anel(40, 8, .12)}"/>')
    raios = "".join(f'<use href="#l" transform="rotate({i * 360 / n:.2f})"/>'
                    f'<use href="#l" transform="rotate({i * 360 / n:.2f}) scale(1 -1)"/>' for i in range(n))
    return defs, (f'<g transform="translate({s(130, 510):.0f} {s(100, 380):.0f}) scale({s(.95, 1.35):.2f})">{raios}{leque("c", 8, 8)}</g>')


FAMILIAS = {"licitacoes": licitacoes, "contratos": contratos,
            "ppps-e-concessoes": concessoes, "leiloes-da-b3": leiloes}


def desenha(chave, tema):
    defs, corpo = FAMILIAS.get(tema, licitacoes)(sorteio(chave))
    return (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {LARG} {ALT}" fill="none">'
            f'<defs>{TINTAS}{defs}</defs><path fill="#0b203b" d="M0 0h{LARG}v{ALT}H0z"/>'
            f'<g stroke="url(#t)" stroke-width=".9">{corpo}</g></svg>\n')
