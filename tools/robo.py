"""Robô do GitHub (sem IA): monta tudo de um dia a partir da ficha.

Entrada na pasta do dia (AAAA-MM-DD/):
  manifesto.json   ficha do dia (posts, fotos, cta, legendas) — escrita pelo Claude
  originais/       fotos aprovadas do Flow
  codigos.json     opcional: {"<id do produto>": "ABCDEFGHI", ...} — os códigos da Luiza
  video/postN.mp4  opcional: vídeo bruto do Flow (3 cenas, uma por foto do post N)

Saída na mesma pasta: postN-i.jpg, igrN-i.jpg, postN-i-pin.jpg, tt/ttN-i.jpg, video/postN-final.mp4 (Instagram), video/postN-tt.mp4 (TikTok, sem código)
Uso: python3 tools/robo.py 2026-11-30 [2026-12-01 ...]
"""
import json, os, subprocess, sys
T = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, T)


def aplica_codigos(dia):
    mp, cp = os.path.join(dia, "manifesto.json"), os.path.join(dia, "codigos.json")
    if not os.path.exists(cp):
        return 0
    cod = json.load(open(cp)); m = json.load(open(mp)); n = 0
    for p in m["posts"]:
        for f in p["fotos"]:
            c = cod.get(str(f.get("produto", "")))
            if c and f.get("codigo") != c:
                f["codigo"] = c; n += 1
    json.dump(m, open(mp, "w"), ensure_ascii=False, indent=1)
    return n


def video(dia, tiktok=False):
    """Coloca número, código e chamadas no vídeo de cada post que tiver video/postN.mp4.
    tiktok=True: sai postN-tt.mp4, sem código (Luiza, 18/12/2026)."""
    from PIL import Image
    import arte
    m = json.load(open(os.path.join(dia, "manifesto.json"))); V = os.path.join(dia, "video")
    for p in m["posts"]:
        src = os.path.join(V, f"post{p['post']}.mp4")
        if not os.path.exists(src):
            continue
        dur = float(subprocess.check_output(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", src]))
        W, H = map(int, subprocess.check_output(["ffprobe", "-v", "error", "-select_streams", "v:0", "-show_entries",
                                                 "stream=width,height", "-of", "csv=p=0", src]).decode().strip().split(","))
        n = len(p["fotos"]); cena = dur / n
        sem = tiktok or p.get("semCodigo") or str(m.get("data", "")) >= "2026-12-23"  # arte sem código (Luiza, 21/12/2026)
        ins, filt, ult = ["-i", src], [], "0:v"
        def png(nome, desenha):
            im = Image.new("RGBA", (W, H), (0, 0, 0, 0)); desenha(im); cam = os.path.join(V, nome); im.save(cam); return cam
        camadas = []
        for i, f in enumerate(p["fotos"], 1):
            def d(im, i=i, f=f):
                arte.desenha_num(im, i)
                if f.get("codigo") and not sem: arte.desenha_codigo(im, f["codigo"])
            camadas.append((png(f"_ov{p['post']}-{i}.png", d), f"between(t,{(i-1)*cena:.2f},{i*cena:.2f})"))
        camadas.append((png(f"_cta{p['post']}a.png", lambda im: arte.desenha_cta(im, p["cta"], 0.62)), "lt(t,2.5)"))
        fim = "Qual é o seu favorito? 🤍" if sem else p.get("ctaFinal", "Copia o código e cola na busca da Shopee 🛍️")
        camadas.append((png(f"_cta{p['post']}b.png", lambda im: arte.desenha_cta(im, fim, 0.62)), f"gte(t,{dur-2:.2f})"))
        for k, (cam, quando) in enumerate(camadas, 1):
            ins += ["-i", cam]; saida = "v" if k == len(camadas) else f"s{k}"
            filt.append(f"[{ult}][{k}:v]overlay=enable='{quando}'[{saida}]"); ult = saida
        dst = os.path.join(V, f"post{p['post']}-{'tt' if tiktok else 'final'}.mp4")
        subprocess.run(["ffmpeg", "-y", "-v", "error", *ins, "-filter_complex", ";".join(filt), "-map", "[v]", "-an",
                        "-c:v", "libx264", "-preset", "veryfast", "-crf", "18", "-pix_fmt", "yuv420p",
                        "-movflags", "+faststart", dst], check=True)
        for cam, _ in camadas: os.remove(cam)
        print("vídeo:", dst)


def main():
    for dia in sys.argv[1:]:
        if not os.path.exists(os.path.join(dia, "manifesto.json")):
            print("sem manifesto:", dia); continue
        print(dia, "códigos aplicados:", aplica_codigos(dia))
        if dia.startswith("decor/"):
            # Decor da Lulu: 1 peça por foto; sai em <dia>/saida/ (postN-i, tkN-i, igN-i)
            subprocess.run(["python3", f"{T}/montar_decor2.py", os.path.join(dia, "manifesto.json"), dia,
                            os.path.join(dia, "saida")], check=True)
            # Shopee Vídeo: 1 vídeo por peça, com música de domínio público (saida/shopee/sv-i.mp4)
            subprocess.run(["python3", f"{T}/shopee_video_decor.py", dia], check=False)
            continue
        subprocess.run(["python3", f"{T}/montar_dia.py", dia], check=True)
        subprocess.run(["python3", f"{T}/montar_tt34.py", dia, os.path.join(dia, "tt")], check=True)
        video(dia)
        video(dia, tiktok=True)


if __name__ == "__main__":
    main()
