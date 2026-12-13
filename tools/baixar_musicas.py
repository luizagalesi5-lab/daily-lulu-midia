"""Robô (uma vez): baixa ~20 músicas calmas em DOMÍNIO PÚBLICO para os Shorts do Decor.

Fonte: gravações do Musopen no Wikimedia Commons (composição antiga + gravação liberada pelo Musopen em domínio público).
Para cada busca: pega o 1º arquivo de áudio cuja licença no Commons é domínio público/CC0 E cujo crédito/autor cita Musopen.
Corta 60 s a partir do início, com fade, e salva em musicas/NN-nome.mp3. Grava musicas/CREDITOS.md (título, link, licença).
Uso: python3 tools/baixar_musicas.py
"""
import json, os, re, subprocess, urllib.parse, urllib.request

API = "https://commons.wikimedia.org/w/api.php"
UA = {"User-Agent": "daily-lulu-midia/1.0 (github.com/luizagalesi5-lab/daily-lulu-midia)"}
OUT = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "musicas")
BUSCAS_1 = [
    "Satie gymnopedies Musopen", "Chopin nocturne Musopen", "Debussy arabesque Musopen", "Debussy reverie Musopen",
    "Grieg morning Musopen", "Bach air Musopen", "Pachelbel canon Musopen", "Schumann traumerei Musopen",
    "Liszt liebestraum Musopen", "Mendelssohn song without words Musopen", "Tchaikovsky barcarolle Musopen",
    "Faure pavane Musopen", "Massenet meditation Musopen", "Elgar salut d'amour Musopen", "Schubert serenade Musopen",
    "Brahms intermezzo Musopen", "Saint-Saens swan Musopen", "Mozart andante Musopen", "Beethoven moonlight sonata Musopen",
    "Field nocturne Musopen", "Chopin prelude Musopen", "Chopin waltz Musopen", "Debussy clair de lune Musopen",
    "Grieg lyric pieces Musopen", "Bach prelude Musopen",
]
# 2ª rodada (13/12): completar até 20, com peças calmas e algumas leves/alegres
BUSCAS = [
    "Gymnopedie Musopen", "Satie gnossienne Musopen", "Chopin nocturne op 9 Musopen", "Debussy Musopen",
    "Schubert impromptu Musopen", "Mendelssohn Musopen", "Field nocturne", "Grieg Musopen", "Mozart piano sonata Musopen",
    "Haydn andante Musopen", "Beethoven fur elise Musopen", "Bach goldberg aria Musopen", "Vivaldi spring Musopen",
    "Mozart serenade Musopen", "Boccherini minuet Musopen", "Handel Musopen", "Haydn Musopen", "Schubert Musopen",
    "Chopin mazurka Musopen", "Tchaikovsky Musopen", "Dvorak humoresque Musopen", "Mozart romanze Musopen",
]
EVITAR = re.compile(r"presto|allegro con fuoco|agitato|furioso|funeral|march|marcha|dies irae|requiem", re.I)
PD = re.compile(r"public domain|cc0|pd\b|pdm", re.I)


def abre(url, timeout=120):
    """Baixa com pausa e nova tentativa quando o Wikimedia pede calma (erro 429)."""
    import time, urllib.error
    for tent in range(6):
        try:
            time.sleep(4)
            return urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=timeout).read()
        except urllib.error.HTTPError as e:
            if e.code != 429 or tent == 5:
                raise
            time.sleep(30 * (tent + 1))


def get(params):
    return json.loads(abre(API + "?" + urllib.parse.urlencode({**params, "format": "json"}), 60))


def limpa(s):
    return re.sub(r"<[^>]+>", "", s or "").strip()


def main():
    os.makedirs(OUT, exist_ok=True)
    cp = os.path.join(OUT, "CREDITOS.md")
    antigos = [l for l in open(cp, encoding="utf-8").read().splitlines() if re.match(r"\| \d\d \|", l)] if os.path.exists(cp) else []
    creditos = antigos[:]
    vistos = {"File:" + l.split("|")[2].strip() for l in antigos}
    n = max([int(f[:2]) for f in os.listdir(OUT) if f[:2].isdigit()] or [0])
    for q in BUSCAS:
        if len(creditos) >= 20:
            break
        r = get({"action": "query", "generator": "search", "gsrsearch": q + " filetype:audio", "gsrnamespace": 6,
                 "gsrlimit": 8, "prop": "imageinfo", "iiprop": "url|extmetadata|mime"})
        pags = sorted((r.get("query") or {}).get("pages", {}).values(), key=lambda p: p.get("index", 99))
        for p in pags:
            t = p["title"]
            if t in vistos or not p.get("imageinfo") or EVITAR.search(t):
                continue
            ii = p["imageinfo"][0]; md = ii.get("extmetadata", {})
            lic = limpa(md.get("LicenseShortName", {}).get("value", ""))
            quem = " ".join(limpa(md.get(k, {}).get("value", "")) for k in ("Artist", "Credit", "ImageDescription"))
            if not ii.get("mime", "").startswith(("audio/", "application/ogg")) or not PD.search(lic) or "musopen" not in quem.lower():
                continue
            vistos.add(t); n += 1
            nome = re.sub(r"[^a-z0-9]+", "-", t.split(":", 1)[1].rsplit(".", 1)[0].lower()).strip("-")[:50]
            bruto = os.path.join(OUT, "_bruto")
            try:
                dados = abre(ii["url"])
            except Exception as e:
                print("falhou:", t, e); vistos.add(t); n -= 1; continue
            with open(bruto, "wb") as f:
                f.write(dados)
            dst = os.path.join(OUT, f"{n:02d}-{nome}.mp3")
            subprocess.run(["ffmpeg", "-y", "-v", "error", "-i", bruto, "-t", "60", "-af", "afade=t=out:st=57:d=3,loudnorm=I=-18",
                            "-ac", "2", "-ar", "44100", "-b:a", "128k", dst], check=True)
            os.remove(bruto)
            creditos.append(f"| {n:02d} | {t.split(':', 1)[1]} | {lic} | {p.get('fullurl') or 'https://commons.wikimedia.org/wiki/' + urllib.parse.quote(t.replace(' ', '_'))} |")
            print("ok:", dst, "|", lic)
            break
    open(os.path.join(OUT, "CREDITOS.md"), "w", encoding="utf-8").write(
        "# Músicas dos Shorts do Decor (domínio público)\n\nGravações do Musopen no Wikimedia Commons, em domínio público "
        "(composição e gravação). Trechos de 60 s.\n\n| Nº | Arquivo original | Licença no Commons | Link |\n|---|---|---|---|\n"
        + "\n".join(creditos) + "\n")
    print(len(creditos), "músicas")


if __name__ == "__main__":
    main()
