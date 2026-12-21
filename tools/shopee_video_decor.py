"""Robô: 1 vídeo do Shopee Vídeo por peça do Decor (Luiza, 13/12/2026).

Para cada foto do manifesto (foto limpa, sem código: a peça vai marcada no vídeo) faz
<dia>/saida/shopee/sv-<i>.mp4: 1080x1920, 30 fps, 8 s, zoom/movimento lento e música de domínio público
da pasta musicas/ (lista em musicas/CREDITOS.md), trocando de música a cada vídeo, em rodízio.
Não refaz vídeo que já existe (para refazer, apague o arquivo).
Uso: python3 tools/shopee_video_decor.py decor/2026-12-14 [decor/2026-12-15 ...]
"""
import datetime, json, os, subprocess, sys

RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DUR, FPS, W, H = 8, 30, 1080, 1920
# movimentos alternados: aproxima, afasta, desce, sobe
MOV = [
    ("1+0.10*on/{n}", "iw/2-iw/zoom/2", "ih/2-ih/zoom/2"),
    ("1.10-0.10*on/{n}", "iw/2-iw/zoom/2", "ih/2-ih/zoom/2"),
    ("1.08", "iw/2-iw/zoom/2", "(ih-ih/zoom)*on/{n}"),
    ("1.08", "iw/2-iw/zoom/2", "(ih-ih/zoom)*(1-on/{n})"),
]


def musicas():
    p = os.path.join(RAIZ, "musicas")
    return [os.path.join(p, f) for f in sorted(os.listdir(p)) if f.lower().endswith((".mp3", ".m4a", ".ogg", ".wav"))
            and not f.startswith("21-handel")]  # YouTube reivindicou a melodia (16/12/2026)


def monta(foto, dst, k, musica):
    n = DUR * FPS
    z, x, y = (s.format(n=n) for s in MOV[k % len(MOV)])
    vf = (f"[0:v]crop=iw:min(ih\\,iw*16/9):0:(ih-min(ih\\,iw*16/9))/2,scale={W * 2}:{H * 2},"
          f"zoompan=z='{z}':x='{x}':y='{y}':d={n}:s={W}x{H}:fps={FPS},format=yuv420p[v];"
          f"[1:a]atrim=0:{DUR},afade=t=in:d=0.4,afade=t=out:st={DUR - 1.2}:d=1.2,volume=0.8[a]")
    subprocess.run(["ffmpeg", "-y", "-v", "error", "-loop", "1", "-i", foto, "-i", musica, "-filter_complex", vf,
                    "-map", "[v]", "-map", "[a]", "-t", str(DUR), "-c:v", "libx264", "-preset", "veryfast", "-crf", "21",
                    "-c:a", "aac", "-b:a", "128k", "-movflags", "+faststart", dst], check=True)


def dia(pasta):
    mp = os.path.join(pasta, "manifesto.json")
    if not pasta.replace("\\", "/").startswith("decor/") or not os.path.exists(mp):
        return
    man = json.load(open(mp, encoding="utf8"))
    fotos = [f for p in man["posts"] for f in p["fotos"]]
    ms = musicas()
    base = datetime.date.fromisoformat(man["data"]).toordinal() * len(fotos)
    out = os.path.join(pasta, "saida", "shopee"); os.makedirs(out, exist_ok=True)
    for i, f in enumerate(fotos, 1):
        dst = os.path.join(out, f"sv-{i}.mp4")
        if os.path.exists(dst):
            continue
        m = ms[(base + i) % len(ms)]
        monta(os.path.join(pasta, f["arquivo"]), dst, i - 1, m)
        print("shopee vídeo:", dst, "música:", os.path.basename(m))


if __name__ == "__main__":
    for d in sys.argv[1:]:
        dia(d)
