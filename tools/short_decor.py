"""Decor da Lulu: monta o Short do YouTube (1080x1920) a partir das fotos do Instagram do post.

Entrada: a pasta do dia (decor/AAAA-MM-DD) e um item "decor_youtube" do agenda.json:
  {"chave": "yt-1", "canal": "decor_youtube", "dueAt": "...", "titulo": "...", "descricao": "...",
   "imagens": ["saida/ig1-1.jpg", ...],
   "abertura": ["frase grande", "frase menor"],
   "itens": [{"nome": "Abajur de madeira", "motivo": "Luz quentinha = clima de hotel à noite"}, ...],
   "final": ["Qual você levaria? Comenta o número!", "Código na foto: cola na busca da Shopee"]}
Abertura e final usam uma colagem das fotos; cada foto aparece inteira (sem corte nem zoom),
com "N/total · nome" e o motivo no alto (a parte de baixo do Short fica coberta pelos botões do YouTube).
Música: se existir a pasta indicada em MUSICAS_DIR (ou musicas/ na raiz), escolhe uma faixa por sorteio fixo
(data + chave), senão o vídeo sai sem som.
Sai: <dia>/saida/<chave>.mp4
Uso: python3 tools/short_decor.py decor/2026-12-11 yt-1
"""
import hashlib, json, os, subprocess, sys, tempfile
from PIL import Image, ImageDraw, ImageEnhance, ImageFilter, ImageFont

T = os.path.dirname(os.path.abspath(__file__))
B = os.path.join(T, "fonts", "Poppins-Bold.ttf")
M = os.path.join(T, "fonts", "Poppins-Medium.ttf")
W, H = 1080, 1920
S, Y0 = 0.85, 450            # foto a 85% da largura, a partir de y=450
D_ABRE, D_FOTO, D_FIM, FADE = 3.2, 3.5, 3.6, 0.4


def wrap(d, t, f, maxw):
    linhas, cur = [], ""
    for w in t.split():
        s = (cur + " " + w).strip()
        if d.textlength(s, font=f) <= maxw:
            cur = s
        else:
            linhas.append(cur); cur = w
    return linhas + [cur]


def bloco(d, t, f, y, cor, pilula=None):
    linhas = wrap(d, t, f, 880); lh = int(f.size * 1.3); ws = [d.textlength(l, font=f) for l in linhas]
    if pilula:
        mw = max(ws)
        d.rounded_rectangle([(W - mw) / 2 - 34, y - 14, (W + mw) / 2 + 34, y + lh * len(linhas) + 10], radius=30, fill=pilula)
    for l, w in zip(linhas, ws):
        d.text(((W - w) / 2, y), l, font=f, fill=cor); y += lh
    return y


def colagem(fotos):
    g = Image.new("RGB", (1080, 1350), (245, 240, 232)); n = len(fotos)
    cols, rows = 2, (n + 1) // 2
    w, h = 1080 // cols - 6, 1350 // rows - 6
    for k, im in enumerate(fotos):
        lw = 1080 if n % 2 and k == n - 1 else w                # número ímpar: a última ocupa a largura toda
        t = im.resize((lw, int(lw * im.height / im.width)))
        t = t.crop((0, max(0, t.height - h), lw, t.height))      # parte de baixo: tira o texto do topo da foto
        g.paste(t, ((k % cols) * (w + 12), (k // cols) * (h + 9)))
    return g


def quadro(im, topo, sub, destaque=False):
    fundo = im.resize((270, 340)).filter(ImageFilter.GaussianBlur(12)).resize((W, H))
    c = ImageEnhance.Brightness(fundo).enhance(0.6)
    iw, ih = int(1080 * S), int(1080 * S * im.height / im.width)
    c.paste(im.resize((iw, ih), Image.LANCZOS), ((W - iw) // 2, Y0))
    d = ImageDraw.Draw(c)
    y = bloco(d, topo, ImageFont.truetype(B, 60), 150, (255, 255, 255))
    if sub:
        bloco(d, sub, ImageFont.truetype(B if destaque else M, 40), y + 24, (70, 50, 30), pilula=(255, 255, 255))
    return c


def musica(semente):
    pasta = os.environ.get("MUSICAS_DIR") or os.path.join(os.path.dirname(T), "musicas")
    if not os.path.isdir(pasta):
        return None
    fx = sorted(f for f in os.listdir(pasta) if f.lower().endswith((".mp3", ".m4a", ".wav", ".aac", ".ogg"))
                and not f.startswith("21-handel"))  # YouTube reivindicou a melodia (Short de 16/12/2026)
    if not fx:
        return None
    return os.path.join(pasta, fx[int(hashlib.md5(semente.encode()).hexdigest(), 16) % len(fx)])


def monta(dia, item):
    fotos = [Image.open(os.path.join(dia, f)).convert("RGB") for f in item["imagens"]]
    itens = item["itens"]
    if len(itens) != len(fotos):
        raise SystemExit(f"{item['chave']}: {len(fotos)} fotos e {len(itens)} itens de texto")
    n = len(fotos); g = colagem(fotos)
    quadros = [(quadro(g, *item["abertura"], destaque=True), D_ABRE)]
    for i, (im, it) in enumerate(zip(fotos, itens), 1):
        quadros.append((quadro(im, f"{i}/{n} · {it['nome']}", it.get("motivo", "")), D_FOTO))
    quadros.append((quadro(g, *item["final"], destaque=True), D_FIM))

    tmp = tempfile.mkdtemp(); ins = []
    for k, (q, dur) in enumerate(quadros):
        p = os.path.join(tmp, f"q{k}.png"); q.save(p); ins += ["-loop", "1", "-t", str(dur), "-i", p]
    filt, ant, off = [], "[0:v]", 0.0
    for k in range(1, len(quadros)):
        off += quadros[k - 1][1] - FADE
        filt.append(f"{ant}[{k}:v]xfade=transition=fade:duration={FADE}:offset={off:.2f}[v{k}]"); ant = f"[v{k}]"
    total = sum(d for _, d in quadros) - FADE * (len(quadros) - 1)
    filt.append(f"{ant}format=yuv420p,fps=30[v]")
    m = musica(dia + item["chave"]); na = len(quadros)
    if m:
        ins += ["-i", m]
        filt.append(f"[{na}:a]atrim=0:{total:.2f},afade=t=in:d=0.5,afade=t=out:st={total - 1.5:.2f}:d=1.5,volume=0.8[a]")
        amap = ["-map", "[a]"]
    else:
        ins += ["-f", "lavfi", "-i", "anullsrc=r=44100:cl=stereo"]; amap = ["-map", f"{na}:a", "-shortest"]
    dst = os.path.join(dia, "saida", item["chave"] + ".mp4"); os.makedirs(os.path.dirname(dst), exist_ok=True)
    subprocess.run(["ffmpeg", "-y", "-v", "error", *ins, "-filter_complex", ";".join(filt), "-map", "[v]", *amap,
                    "-t", f"{total:.2f}", "-c:v", "libx264", "-preset", "veryfast", "-crf", "20", "-c:a", "aac",
                    "-movflags", "+faststart", dst], check=True)
    print("short:", dst, f"({total:.1f}s)", "música: " + os.path.basename(m) if m else "sem música")
    return dst


def video_com_musica(dia, item):
    """Daily: o vídeo da modelo que já foi pro Instagram (item["video"]) vira o Short, trocando o som por uma música
    de domínio público (sem música disponível, mantém o som original). Nada é gerado no Flow."""
    src = os.path.join(dia, item["video"])
    dur = float(subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", src],
                               capture_output=True, text=True, check=True).stdout.strip())
    dur = min(dur, 175.0)
    dst = os.path.join(dia, "saida", item["chave"] + ".mp4"); os.makedirs(os.path.dirname(dst), exist_ok=True)
    m = musica(dia + item["chave"])
    if m:
        cmd = ["ffmpeg", "-y", "-v", "error", "-i", src, "-stream_loop", "-1", "-i", m, "-map", "0:v", "-map", "1:a",
               "-af", f"afade=t=in:d=0.5,afade=t=out:st={max(dur - 1.5, 0):.2f}:d=1.5,volume=0.8", "-t", f"{dur:.2f}",
               "-c:v", "copy", "-c:a", "aac", "-movflags", "+faststart", dst]
    else:
        cmd = ["ffmpeg", "-y", "-v", "error", "-i", src, "-t", f"{dur:.2f}", "-c", "copy", "-movflags", "+faststart", dst]
    subprocess.run(cmd, check=True)
    print("short (vídeo):", dst, f"({dur:.1f}s)", "música: " + os.path.basename(m) if m else "som original")
    return dst


def prepara(dia, item):
    """Short pronto para envio: vídeo da modelo (item com "video") ou montagem das fotos (item com "imagens")."""
    return video_com_musica(dia, item) if item.get("video") else monta(dia, item)


def main():
    dia, chave = sys.argv[1], sys.argv[2]
    for it in json.load(open(os.path.join(dia, "agenda.json")))["itens"]:
        if it["chave"] == chave:
            return prepara(dia, it)
    raise SystemExit("item não encontrado: " + chave)


if __name__ == "__main__":
    main()
