"""Aplica a arte da Daily da Lulu nas fotos do carrossel.

Uso:
  python3 arte.py capa  entrada.jpg saida.jpg --cta "Top vestidos de festa da Shopee 💚" [--codigo ABCDEFGHI]
  python3 arte.py foto  entrada.jpg saida.jpg [--codigo ABCDEFGHI]
  python3 arte.py pin   entrada.jpg saida.jpg          (foto limpa)

Padrão aprovado em 29/10/2026: fonte Patrick Hand, CTA em caixa branca
arredondada com letra preta a ~2/3 da altura, código só com as 9 letras
(XXX-XXX-XXX) em preto no canto superior direito.
"""
import argparse, os, re, shutil
from PIL import Image, ImageDraw, ImageFilter, ImageFont

AQUI = os.path.dirname(os.path.abspath(__file__))
FONTE = os.path.join(AQUI, "PatrickHand-Regular.ttf")
EMOJI_DIR = os.path.join(AQUI, "emoji")  # PNGs Twemoji 64px, nome = codepoints em hex

H_TOPO = 0.15  # código a 15% da altura (fora da área da barra de pesquisa do TikTok)

EMOJI_RE =re.compile("[\U0001F000-\U0001FAFF☀-➿️‍]+")


def fmt_codigo(c):
    c = re.sub(r"[^A-Za-z]", "", c or "").upper()
    if len(c) != 9:
        raise SystemExit(f"Código precisa ter 9 letras, recebi {len(c)}: {c!r}")
    return f"{c[:3]}-{c[3:6]}-{c[6:]}"


def emoji_png(seq):
    cps = [f"{ord(ch):x}" for ch in seq]
    for nome in ("-".join(cps), "-".join(c for c in cps if c != "fe0f")):
        p = os.path.join(EMOJI_DIR, nome + ".png")
        if os.path.exists(p):
            return Image.open(p).convert("RGBA")
    return None


def desenha_codigo(img, codigo, y=None, tam=0.042):
    d = ImageDraw.Draw(img)
    W = img.width
    f = ImageFont.truetype(FONTE, round(W * tam))
    txt = fmt_codigo(codigo)
    # Abaixo da barra superior do TikTok (lupa/pesquisa fica no topo direito).
    d.text((W - round(W * 0.042), round((H_TOPO if y is None else y) * img.height)), txt, font=f, fill=(17, 17, 17), anchor="ra")


def desenha_num(img, num):
    """Número da peça (1, 2, 3) num círculo branco no alto à esquerda."""
    W, H = img.size; r = round(W * 0.055); cx, cy = round(W * 0.09), round(H * 0.17)
    cam = Image.new("RGBA", img.size, (0, 0, 0, 0)); dc = ImageDraw.Draw(cam)
    dc.ellipse([cx - r, cy - r, cx + r, cy + r], fill=(255, 255, 255, 255)); img.alpha_composite(cam)
    f = ImageFont.truetype(FONTE, round(r * 1.5))
    ImageDraw.Draw(img).text((cx, cy + 2), str(num), font=f, fill=(214, 51, 108), anchor="mm")


def desenha_codigo_grande(img, codigo, y=0.80):
    """Código da Shopee em destaque (slide de detalhe), caixa branca centralizada."""
    W, H = img.size; txt = "Código Shopee: " + fmt_codigo(codigo)
    f = ImageFont.truetype(FONTE, round(W * 0.06)); larg = f.getlength(txt)
    pad, alt = round(W * 0.035), round(W * 0.095); bx0 = (W - larg) / 2 - pad; by0 = round(H * y)
    cam = Image.new("RGBA", img.size, (0, 0, 0, 0)); dc = ImageDraw.Draw(cam)
    dc.rounded_rectangle([bx0, by0, bx0 + larg + 2 * pad, by0 + alt], radius=round(W * 0.02), fill=(255, 255, 255, 240)); img.alpha_composite(cam)
    ImageDraw.Draw(img).text((W / 2, by0 + alt / 2 + 2), txt, font=f, fill=(17, 17, 17), anchor="mm")


def desenha_cta_solta(img, cta, y):
    """Estilo "inspiração" (Luiza, 17/12/2026): texto branco solto na foto, sem caixa, com sombra suave. "|" quebra a linha."""
    W, H = img.size
    f = ImageFont.truetype(FONTE, round(W * 0.078)); te = round(f.size * 0.85); alt = round(f.size * 1.05)
    linhas = [[(("e" if EMOJI_RE.fullmatch(s) else "t"), s) for s in re.split("(" + EMOJI_RE.pattern + ")", l.strip()) if s] for l in cta.split("|")]
    texto = Image.new("RGBA", img.size, (0, 0, 0, 0)); d = ImageDraw.Draw(texto)
    for n, partes in enumerate(linhas):
        x = (W - sum(f.getlength(s) if k == "t" else te for k, s in partes)) / 2
        ym = round(H * y) + alt * n + alt / 2
        for k, s in partes:
            if k == "t":
                d.text((x, ym), s, font=f, fill=(255, 255, 255, 255), anchor="lm"); x += f.getlength(s)
            else:
                png = emoji_png(s)
                if png: texto.alpha_composite(png.resize((te, te), Image.LANCZOS), (round(x), round(ym - te / 2)))
                x += te
    forma = texto.getchannel("A").filter(ImageFilter.MaxFilter(5)).filter(ImageFilter.GaussianBlur(W * 0.006))
    sombra = Image.new("RGBA", img.size, (30, 20, 15, 0)); sombra.putalpha(forma.point(lambda a: min(230, round(a * 1.1))))
    img.alpha_composite(sombra); img.alpha_composite(texto)


def desenha_cta(img, cta, y=0.66):
    if cta.startswith("~"):  # "~texto" no manifesto = estilo solto, sem caixa
        return desenha_cta_solta(img, cta[1:], y - 0.04)
    W, H = img.size
    f = ImageFont.truetype(FONTE, round(W * 0.047))
    partes = [(m.start(), m.end()) for m in EMOJI_RE.finditer(cta)]
    pedacos, pos = [], 0
    for a, b in partes:
        if a > pos:
            pedacos.append(("t", cta[pos:a]))
        pedacos.append(("e", cta[a:b]))
        pos = b
    if pos < len(cta):
        pedacos.append(("t", cta[pos:]))
    tam_emoji = round(f.size * 1.0)
    larg = 0
    for tipo, s in pedacos:
        larg += f.getlength(s) if tipo == "t" else tam_emoji
    pad_x, alt = round(W * 0.026), round(W * 0.076)
    bx0 = (W - larg) / 2 - pad_x
    by0 = round(H * y)
    caixa = Image.new("RGBA", img.size, (0, 0, 0, 0))
    dc = ImageDraw.Draw(caixa)
    dc.rounded_rectangle([bx0, by0, bx0 + larg + 2 * pad_x, by0 + alt], radius=round(W * 0.016), fill=(255, 255, 255, 255))
    img.alpha_composite(caixa)
    d = ImageDraw.Draw(img)
    x, ymid = bx0 + pad_x, by0 + alt / 2
    for tipo, s in pedacos:
        if tipo == "t":
            d.text((x, ymid + 2), s, font=f, fill=(17, 17, 17), anchor="lm")
            x += f.getlength(s)
        else:
            png = emoji_png(s)
            if png:
                png = png.resize((tam_emoji, tam_emoji), Image.LANCZOS)
                img.alpha_composite(png, (round(x), round(ymid - tam_emoji / 2)))
            x += tam_emoji


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("modo", choices=["capa", "foto", "pin"])
    ap.add_argument("entrada")
    ap.add_argument("saida")
    ap.add_argument("--cta")
    ap.add_argument("--codigo")
    ap.add_argument("--ig", action="store_true", help="padrão Instagram 4:5: código no alto (6%%), maior; CTA a 72%%")
    a = ap.parse_args()
    img = Image.open(a.entrada).convert("RGBA")
    if a.modo == "capa":
        if not a.cta:
            raise SystemExit("A capa precisa de --cta")
        desenha_cta(img, a.cta, 0.72 if a.ig else 0.66)
    if a.modo in ("capa", "foto") and a.codigo:
        desenha_codigo(img, a.codigo, 0.045, 0.05) if a.ig else desenha_codigo(img, a.codigo)
    img.convert("RGB").save(a.saida, "JPEG", quality=92)


if __name__ == "__main__":
    main()
