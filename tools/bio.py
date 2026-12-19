"""Página de links da bio (Daily e Decor). Sem IA: monta a partir do que já foi aprovado.
Uso: python3 tools/bio.py [pasta_saida]     Sai: <saida>/daily/index.html, <saida>/decor/index.html e as fotos.
Entra na página: post com agenda.json (aprovado) e links.json. Cada post só aparece depois do horário (dueAt do ig-N).
?tt no fim do endereço troca os links para os do TikTok (Sub ID tiktok).
--verifica: pergunta à API da Shopee se cada peça segue no ar e com comissão; a que não segue sai da página."""
import datetime, glob, html, json, os, re, sys, time
from concurrent.futures import ThreadPoolExecutor
from PIL import Image

POSTS = 14  # quantos posts ficam na página
MARCA = {
 "daily": {"nome": "Daily da Lulu", "sub": "Os looks dos posts, com o link de cada peça", "dir": "", "canal": "instagram", "alto": 1.5,
           "cor": "#cfe6f2", "papel": "#f5fafc", "tinta": "#26323a", "acento": "#1f5f80"},
 "decor": {"nome": "Decor da Lulu", "sub": "Os achadinhos dos posts, com o link de cada peça", "dir": "decor/", "canal": "decor_instagram", "alto": 1.25,
           "cor": "#e8d8c0", "papel": "#fbf8f3", "tinta": "#33291f", "acento": "#6b4423"}}
E = lambda s: html.escape(str(s), quote=True)
ler = lambda p: json.load(open(p, encoding="utf-8"))


def limpa(t):
    """Título do pin vira nome da peça: sem emoji nem 'achadinho da Shopee'."""
    t = re.split(r"\s*\|\s*", t)[0]
    t = re.sub(r"(?i)\s*achadinhos? da shopee", "", t)
    t = re.sub(r"[^\w\s,.:()/+%-]", "", t)
    return re.sub(r"\s+", " ", t).strip(" ,.-:")


def posts(marca):
    m, saida = MARCA[marca], []
    for d in sorted(glob.glob(m["dir"] + "20[0-9][0-9]-[01][0-9]-[0-3][0-9]"), reverse=True):
        arq = [os.path.join(d, x) for x in ("manifesto.json", "agenda.json", "links.json")]
        if not all(map(os.path.exists, arq)):
            continue
        man, ag, lk = map(ler, arq)
        lk = lk.get("links", {})
        for p in reversed(man["posts"]):
            n = p["post"]
            ig = next((i for i in ag["itens"] if i["chave"] == f"ig-{n}" and i["canal"] == m["canal"]), None)
            if not ig:
                continue
            pecas = []
            for k, f in enumerate(p.get("fotos", []), 1):
                l = lk.get(str(f.get("produto")), {})
                if not l.get("instagram"):
                    continue
                if marca == "daily":
                    pin = next((i for i in ag["itens"] if i["chave"] == f"pin-{n}-{k}"), {})
                    yt = next((i for i in ag["itens"] if i["chave"] == f"yt-{n}"), {}).get("itens", [])
                    nome = limpa(pin.get("titulo", "")) or (yt[k - 1]["nome"] if k <= len(yt) else f"Look {k}")
                    foto = os.path.join(d, "originais", f["arquivo"])
                else:
                    nome, foto = f["nome"][:1].upper() + f["nome"][1:], os.path.join(d, f["arquivo"])
                if os.path.exists(foto):
                    pecas.append({"n": k, "nome": nome, "foto": foto, "anuncio": l.get("anuncio", ""), "ig": l["instagram"], "tt": l.get("tiktok", l["instagram"]), "corte": f.get("corte_ig", 0.105)})
            if pecas:
                saida.append({"id": f"{os.path.basename(d)}-{n}", "titulo": p.get("cta") or p.get("capa"), "em": ig["dueAt"], "pecas": pecas})
    saida.sort(key=lambda x: x["em"], reverse=True)
    agora = datetime.datetime.now(datetime.timezone.utc)
    # Natal sai da página sozinho depois do dia 25
    saida = [x for x in saida if "natal" not in x["titulo"].lower() or agora.date() <= datetime.date(int(x["em"][:4]), 12, 25)]
    futuro = [x for x in saida if datetime.datetime.fromisoformat(x["em"]) > agora]
    return futuro + [x for x in saida if x not in futuro][:POSTS]


def vencida(anuncio):
    """True só quando a API responde com clareza que não há oferta ou que a comissão acabou (ou acaba em 24 h). Na dúvida, False."""
    import shopee
    m = re.search(r"/(\d+)/(\d+)", anuncio)
    if not m:
        return False
    q = "{productOfferV2(shopId:%s,itemId:%s,limit:1){nodes{itemId commissionRate periodEndTime}}}" % m.groups()
    vazio = 0
    for t in range(4):
        try:
            d = shopee.chamar(q)
        except Exception:
            d = {"errors": 1}
        oferta = (d.get("data") or {}).get("productOfferV2")
        if "errors" in d or "http_error" in d or not oferta:
            time.sleep(3 * (t + 1)); continue
        nodes = oferta.get("nodes") or []
        if nodes:
            fim = int(nodes[0].get("periodEndTime") or 0)
            return float(nodes[0].get("commissionRate") or 0) <= 0 or 0 < fim < time.time() + 86400
        vazio += 1
        if vazio == 2:
            return True
        time.sleep(2)
    return None  # a API não respondeu


def verifica(listas):
    """Tira da página as peças vencidas. Se a API falhar muito ou condenar mais de 30%, não tira nada."""
    anuncios = sorted({c["anuncio"] for ps in listas for p in ps for c in p["pecas"] if c["anuncio"]})
    res = {}
    for a in anuncios:
        res[a] = vencida(a); time.sleep(0.5)
    fora, mudas = {a for a, v in res.items() if v}, sum(v is None for v in res.values())
    confia = anuncios and mudas <= len(anuncios) * .3 and len(fora) <= len(anuncios) * .3
    print(f"::{'notice' if confia else 'warning'}::Shopee: {len(anuncios)} pecas, {len(fora)} sem oferta, {mudas} sem resposta" + ("" if confia else " - nada foi tirado"))
    for a in sorted(fora):
        print("::notice::fora:", a, "|", "; ".join(f"{p['id']} {c['nome']}" for ps in listas for p in ps for c in p["pecas"] if c["anuncio"] == a))
    if confia:
        for ps in listas:
            for p in ps:
                p["pecas"] = [c for c in p["pecas"] if c["anuncio"] not in fora]
            ps[:] = [p for p in ps if p["pecas"]]


def foto(src, dst, corte, alto):
    im = Image.open(src).convert("RGB"); W, H = im.size
    h = min(H, round(W * alto)); y = min(round(H * corte), H - h)
    im.crop((0, y, W, y + h)).resize((560, round(560 * alto)), Image.LANCZOS).save(dst, quality=80, optimize=True, progressive=True)


CSS = """*{box-sizing:border-box;min-width:0}html{-webkit-text-size-adjust:100%}
body{margin:0;background:var(--papel);color:var(--tinta);font:16px/1.4 Figtree,system-ui,sans-serif;overflow-x:clip}
header{background:var(--cor);padding:34px 20px 26px;text-align:center}
h1,h2{font-family:"Patrick Hand","Comic Sans MS",cursive;font-weight:400;margin:0;text-wrap:balance}
h1{font-size:44px;line-height:1.05}header p{margin:8px auto 0;max-width:60ch;text-wrap:balance}
main{max-width:1000px;margin:auto;padding:0 16px 40px}
section{padding-top:30px}h2{font-size:28px;line-height:1.15;margin-bottom:14px}
.g{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:20px 12px}
@media(min-width:720px){.g{grid-template-columns:repeat(4,minmax(0,1fr))}.g.s{grid-template-columns:repeat(3,minmax(0,1fr))}}
a{color:inherit;text-decoration:none;display:flex;flex-direction:column;gap:8px}
.f{position:relative;display:block}img{display:block;width:100%;height:auto;aspect-ratio:1/var(--alto);object-fit:cover;border-radius:14px;background:var(--cor)}
.n{position:absolute;left:10px;top:10px;width:34px;height:34px;border-radius:50%;background:#fff;display:grid;place-items:center;font:23px/1 "Patrick Hand",cursive}
.t{font-weight:500;flex:1}.b{display:grid;place-items:center;min-height:44px;border-radius:12px;background:var(--acento);color:#fff;font-weight:600}
a:hover .b{filter:brightness(1.12)}a:focus-visible{outline:3px solid var(--acento);outline-offset:4px;border-radius:14px}
footer{background:var(--cor);text-align:center;padding:22px 20px;font-size:15px}[hidden]{display:none!important}"""
JS = """{const t=/[?&]tt\\b/.test(location.search);
if(t)for(const a of document.querySelectorAll('a[data-t]'))a.href=a.dataset.t;
const v=()=>{for(const s of document.querySelectorAll('section'))s.hidden=new Date(s.dataset.em)>new Date()};v();setInterval(v,60000)}"""


def pagina(marca, out, ps):
    m = MARCA[marca]
    base = os.path.join(out, marca); os.makedirs(os.path.join(base, "img"), exist_ok=True)
    agora, corpo, vistos = datetime.datetime.now(datetime.timezone.utc), [], 0
    with ThreadPoolExecutor(4) as ex:
        list(ex.map(lambda a: foto(*a), [(c["foto"], os.path.join(base, "img", f"{p['id']}-{c['n']}.jpg"), c["corte"], m["alto"]) for p in ps for c in p["pecas"]]))
    for p in ps:
        fut = datetime.datetime.fromisoformat(p["em"]) > agora
        cards = []
        for c in p["pecas"]:
            nome = f"{p['id']}-{c['n']}.jpg"
            cards.append(f'<a href="{E(c["ig"])}" data-t="{E(c["tt"])}" rel="noopener"><span class="f"><img src="img/{nome}" width="560" height="{round(560 * m["alto"])}" alt="{E(c["nome"])}"'
                         f'{" loading=lazy" if fut or vistos else ""}><span class="n">{c["n"]}</span></span><span class="t">{E(c["nome"])}</span><span class="b">Ver na Shopee</span></a>')
        vistos += not fut
        corpo.append(f'<section data-em="{E(p["em"])}"{" hidden" if fut else ""}><h2>{E(p["titulo"])}</h2><div class="g{" s" if len(cards) % 3 == 0 else ""}">{"".join(cards)}</div></section>')
    cores = ";".join(f"--{k}:{m[k]}" for k in ("cor", "papel", "tinta", "acento", "alto"))
    open(os.path.join(base, "index.html"), "w", encoding="utf-8").write(
        f'<!doctype html><html lang="pt-BR"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>{E(m["nome"])}</title>'
        f'<meta name="description" content="{E(m["sub"])}"><meta name="theme-color" content="{m["cor"]}">'
        '<link rel="preconnect" href="https://fonts.gstatic.com" crossorigin><link rel="stylesheet" href="https://fonts.googleapis.com/css2?family=Figtree:wght@400;500;600&family=Patrick+Hand&display=swap">'
        f'<style>:root{{color-scheme:light;{cores}}}{CSS}</style></head><body><header><h1>{E(m["nome"])}</h1><p>{E(m["sub"])}</p></header><main>{"".join(corpo)}</main>'
        f'<footer>Toque na peça para abrir na Shopee</footer><script>{JS}</script></body></html>')
    print(marca, len(ps), "posts,", sum(len(p["pecas"]) for p in ps), "peças")


if __name__ == "__main__":
    args = [a for a in sys.argv[1:] if not a.startswith("--")]
    tudo = {x: posts(x) for x in MARCA}
    if "--verifica" in sys.argv:
        verifica(list(tudo.values()))
    for x, ps in tudo.items():
        pagina(x, args[0] if args else "_site", ps)
