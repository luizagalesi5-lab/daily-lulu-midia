"""Decor da Lulu, formato novo (30/11): 1 peca por foto; foto 1 = capa (chamada) ; todas com etiqueta do nome + codigo.
Uso: python3 montar_decor2.py manifesto.json pasta_fotos pasta_saida
Sai: postN-i.jpg (768x1376), tkN-i.jpg (1080x1543), igN-i.jpg (1080x1350). Fonte Patrick Hand (igual montar_decor.py)."""
import json, sys, os
from PIL import Image, ImageDraw, ImageFont
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import montar_decor as m

def etiqueta(img, W, H, nome, cod, ig):
    """Nome + codigo sem caixa, alinhados a esquerda, na parede. Cor (preto ou branco) escolhida pelo contraste do fundo."""
    from PIL import ImageStat
    d = ImageDraw.Draw(img)
    f = ImageFont.truetype(m.PH, round(W * (0.062 if ig == 'tk' else 0.068)))
    fc = ImageFont.truetype(m.PH, round(W * (0.046 if ig == 'tk' else 0.05)))
    x = W * 0.07
    y = H * {'ig': 0.07, 't7': 0.07}.get(ig, 0.16)
    a1, d1 = f.getmetrics(); a2, d2 = fc.getmetrics()
    tw = max(m.measure(d, nome, f), d.textlength(cod or "", font=fc))
    box = (int(x), int(y), int(min(W, x + tw)), int(y + a1 + d1 + a2 + d2))
    lum = ImageStat.Stat(img.convert("L").crop(box)).mean[0]
    cor = m.PRETO if lum > 140 else (255, 255, 255)
    m.draw_text(img, d, x, y, nome, f, cor)
    if cod:
        d.text((x, y + (a1 + d1) * 1.0), cod, font=fc, fill=cor)
    return lum

def main(man, src, out):
    M = json.load(open(man)); os.makedirs(out, exist_ok=True)
    for p in M["posts"]:
        n = p["post"]
        for i, pr in enumerate(p["fotos"], 1):
            tk, ig_im, t7 = m.formatos(Image.open(os.path.join(src, pr["arquivo"])), pr.get("corte_ig", 0.105), pr.get("corte_t7", 0.10))  # corte opcional por foto
            for im, ig in ((tk, 'tk'), (ig_im, 'ig'), (t7, 't7')):
                W, H = im.size
                if i == 1:
                    m.capa_auto(im, W, H, p["capa"], ig, p.get({"ig": "capa_topo_ig", "t7": "capa_topo_t7"}.get(ig, "capa_topo")))
                    if pr.get("codigo") and ig != 't7':  # TikTok sem codigo (Luiza, 18/12/2026)
                        top = p.get({"ig": "capa_topo_ig", "t7": "capa_topo_t7"}.get(ig, "capa_topo")) or 0.19
                        px = im.load(); y = int(H * top); xs = [int(W * f) for f in (0.15, 0.2, 0.25, 0.75, 0.8)]
                        while y < H and not any(min(px[x, y]) > 245 for x in xs): y += 1
                        # desce ate o fim da caixa branca: so para depois de 4% da altura sem branco (as letras pretas nao contam como fim)
                        branco = lambda yy: any(min(px[x, yy]) > 245 for x in xs)
                        while y < H and any(branco(yy) for yy in range(y, min(H, y + int(H * 0.04)))): y += 1
                        d = ImageDraw.Draw(im); fc = ImageFont.truetype(m.PH, round(W * 0.046))
                        d.text((W / 2, y + W * 0.02), "cód. " + m.fmt(pr["codigo"]), font=fc, fill=m.PRETO, anchor="ma")
                else:
                    etiqueta(im, W, H, pr["nome"], "" if ig == 't7' else "cód. " + (m.fmt(pr.get("codigo")) or "XXX-XXX-XXX"), ig)
                im.save(os.path.join(out, f"{ {'ig': 'ig', 't7': 'tk'}.get(ig, 'post') }{n}-{i}.jpg"), quality=93)

if __name__ == "__main__":
    main(*sys.argv[1:4])
