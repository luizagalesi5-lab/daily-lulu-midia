"""Decor da Lulu, formato novo (30/11): 1 peca por foto; foto 1 = capa (chamada) ; todas com etiqueta do nome + codigo.
Uso: python3 montar_decor2.py manifesto.json pasta_fotos pasta_saida
Sai: postN-i.jpg (768x1376), tkN-i.jpg (1080x1543), igN-i.jpg (1080x1350). Fonte Patrick Hand (igual montar_decor.py)."""
import json, sys, os
from PIL import Image, ImageDraw, ImageFont
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import montar_decor as m

def etiqueta(img, W, H, nome, ig):
    d = ImageDraw.Draw(img)
    f = ImageFont.truetype(m.PH, round(W * (0.05 if ig == 'tk' else 0.055)))
    pad = W * 0.026
    tw = m.measure(d, nome, f)
    asc, desc = f.getmetrics()
    bw, bh = tw + 2 * pad, asc + desc + pad * 0.9
    x0 = (W - bw) / 2
    y0 = H * {'ig': 0.09, 't7': 0.09}.get(ig, 0.17)
    d.rounded_rectangle([x0, y0, x0 + bw, y0 + bh], radius=W * 0.02, fill=(255, 255, 255))
    m.draw_text(img, d, x0 + pad, y0 + (bh - asc - desc) / 2, nome, f, m.PRETO)

def main(man, src, out):
    M = json.load(open(man)); os.makedirs(out, exist_ok=True)
    for p in M["posts"]:
        n = p["post"]
        for i, pr in enumerate(p["fotos"], 1):
            tk, ig_im, t7 = m.formatos(Image.open(os.path.join(src, pr["arquivo"])))
            for im, ig in ((tk, 'tk'), (ig_im, 'ig'), (t7, 't7')):
                W, H = im.size
                if i == 1:
                    m.capa_auto(im, W, H, p["capa"], ig, p.get({"ig": "capa_topo_ig", "t7": "capa_topo_t7"}.get(ig, "capa_topo")))
                else:
                    etiqueta(im, W, H, pr["nome"], ig)
                m.codigo(im, W, H, m.fmt(pr.get("codigo")), ig)
                im.save(os.path.join(out, f"{ {'ig': 'ig', 't7': 'tk'}.get(ig, 'post') }{n}-{i}.jpg"), quality=93)

if __name__ == "__main__":
    main(*sys.argv[1:4])
