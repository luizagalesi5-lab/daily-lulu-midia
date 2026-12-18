"""Shopee Afiliados - Open API (GraphQL). Credenciais vêm dos secrets
SHOPEE_APP_ID e SHOPEE_SECRET do GitHub; nunca são impressas.

Uso:
  python3 tools/shopee.py --checa   -> grava tools/status-shopee.txt
  python3 tools/shopee.py --auto    -> para cada pasta AAAA-MM-DD/:
      busca.json     sem candidatos.json -> busca por termos e grava candidatos.json
      escolhidos.json sem links.json     -> gera links de afiliado (Sub ID por rede) em links.json

busca.json:
  {"termos": ["vestido longo chiffon babado", ...],
   "excluir": ["<itemId já usado>", ...],          (opcional)
   "minComissao": 0.10, "minVendas": 300, "maxPreco": 200, "minNota": 4.5, "porTermo": 50}  (opcionais)
escolhidos.json:
  {"itens": ["<itemId>", ...]}   ou   {"itens": [{"itemId": "...", "url": "<link do anúncio>"}]}
"""
import glob, hashlib, json, os, re, sys, time, urllib.request, urllib.error

URL = "https://open-api.affiliate.shopee.com.br/graphql"
REDES = ["instagram", "pinterest", "tiktok"]
CAMPOS = ("itemId productName commissionRate sales priceMin priceMax ratingStar "
          "shopName shopId productLink offerLink imageUrl")


def chamar(query, variables=None):
    app_id = os.environ.get("SHOPEE_APP_ID", "").strip()
    secret = os.environ.get("SHOPEE_SECRET", "").strip()
    if not app_id or not secret:
        raise RuntimeError("secrets SHOPEE_APP_ID/SHOPEE_SECRET ausentes")
    body = {"query": query}
    if variables:
        body["variables"] = variables
    payload = json.dumps(body, separators=(",", ":"))
    ts = str(int(time.time()))
    sig = hashlib.sha256((app_id + ts + payload + secret).encode()).hexdigest()
    req = urllib.request.Request(URL, data=payload.encode(), method="POST", headers={
        "Content-Type": "application/json",
        "Authorization": f"SHA256 Credential={app_id}, Timestamp={ts}, Signature={sig}",
    })
    try:
        with urllib.request.urlopen(req, timeout=30) as r:
            return json.loads(r.read())
    except urllib.error.HTTPError as e:
        return {"http_error": e.code, "body": e.read().decode(errors="replace")[:500]}


def checa():
    q = ("{productOfferV2(limit:2,sortType:2,keyword:\"vestido\"){nodes{itemId productName "
         "commissionRate sales priceMin ratingStar offerLink} pageInfo{page hasNextPage}}}")
    try:
        r = chamar(q)
        nodes = (((r.get("data") or {}).get("productOfferV2") or {}).get("nodes")) or []
        if nodes:
            linhas = [f"ok ({time.strftime('%Y-%m-%d %H:%M UTC', time.gmtime())})"]
            for n in nodes:
                linhas.append(f"- {n.get('itemId')} | com. {n.get('commissionRate')} | vendas {n.get('sales')} | {n.get('productName','')[:60]}")
            linhas.append("offerLink: " + ("tem" if nodes[0].get("offerLink") else "vazio"))
            txt = "\n".join(linhas)
        else:
            txt = "erro: " + json.dumps(r, ensure_ascii=False)[:800]
    except Exception as e:
        txt = f"erro: {type(e).__name__}: {e}"
    open("tools/status-shopee.txt", "w").write(txt + "\n")
    print(txt.splitlines()[0])


# ---------- busca ----------

def num(v, padrao=0.0):
    try:
        return float(v)
    except (TypeError, ValueError):
        return padrao


def buscar_termo(termo, limite):
    """Duas ordenações (mais vendidos e maior comissão) para não perder bons itens."""
    achados, erros = {}, []
    q = ("query($k:String,$s:Int,$p:Int,$l:Int){productOfferV2(keyword:$k,sortType:$s,page:$p,limit:$l)"
         "{nodes{" + CAMPOS + "}}}")
    # 1 = relevância, 2 = mais vendidos, 5 = maior comissão; 2 páginas de cada.
    for sort in (2, 5, 1):
        for pagina in (1, 2):
            for tentativa in range(4):  # a API devolve "System Error" [10000] quando recebe pedidos rápidos demais
                r = chamar(q, {"k": termo, "s": sort, "p": pagina, "l": limite})
                if "errors" not in r and "http_error" not in r:
                    break
                time.sleep(4 * (tentativa + 1))
            else:
                erros.append(f"sort {sort} p{pagina}: " + json.dumps(r.get("errors") or r, ensure_ascii=False)[:200])
                continue
            for n in ((r.get("data") or {}).get("productOfferV2") or {}).get("nodes") or []:
                achados[str(n.get("itemId"))] = n
            time.sleep(2)
    return achados, erros


def busca(pasta):
    cfg = json.load(open(os.path.join(pasta, "busca.json"), encoding="utf-8"))
    excluir = {str(x) for x in cfg.get("excluir", [])}
    min_com = num(cfg.get("minComissao"), 0.10)
    min_vendas = num(cfg.get("minVendas"), 300)
    max_preco = num(cfg.get("maxPreco"), 200)
    min_nota = num(cfg.get("minNota"), 4.5)
    limite = int(cfg.get("porTermo", 50))

    todos, erros, por_termo = {}, [], {}
    for termo in cfg.get("termos", []):
        achados, e = buscar_termo(termo, limite)
        erros += [f"{termo}: {x}" for x in e]
        por_termo[termo] = len(achados)
        for iid, n in achados.items():
            n.setdefault("_termo", termo)
            todos.setdefault(iid, n)

    candidatos = []
    for iid, n in todos.items():
        com, vendas, preco, nota = num(n.get("commissionRate")), num(n.get("sales")), num(n.get("priceMin")), num(n.get("ratingStar"))
        if iid in excluir or com < min_com or vendas <= min_vendas or preco > max_preco or nota < min_nota:
            continue
        nome = n.get("productName") or ""
        if re.search(r"lingerie|calcinha|suti[aã]|cueca|infantil|masculin|beb[eê]|rec[eé]m[ -]nascid|crian[cç]a|menina|meses|anos\b|batizado|anágua|anagua|saiote|suplex|fitness", nome, re.I):
            continue
        candidatos.append({
            "itemId": iid, "nome": nome[:90], "comissao": round(com, 3), "vendas": int(vendas),
            "preco": round(preco, 2), "precoMax": round(num(n.get("priceMax")), 2), "nota": round(nota, 2),
            "loja": n.get("shopName"), "shopId": str(n.get("shopId")), "termo": n.get("_termo"),
            "anuncio": n.get("productLink"), "imagem": n.get("imageUrl"),
        })
    # Comissão pesa mais (objetivo nº 1), vendas como prova social.
    candidatos.sort(key=lambda c: (c["comissao"] >= 0.20, c["comissao"] * min(c["vendas"], 20000)), reverse=True)
    saida = {"geradoEm": time.strftime("%Y-%m-%d %H:%M UTC", time.gmtime()), "porTermo": por_termo,
             "total": len(candidatos), "candidatos": candidatos[:60]}
    if erros:
        saida["erros"] = erros[:10]
    json.dump(saida, open(os.path.join(pasta, "candidatos.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    print(f"{pasta}: {len(candidatos)} candidatos ({len(todos)} achados, {len(erros)} erros)")


# ---------- links ----------

def link_curto(url, sub):
    q = "mutation($u:String!,$s:[String!]){generateShortLink(input:{originUrl:$u,subIds:$s}){shortLink}}"
    r = chamar(q, {"u": url, "s": [sub]})
    link = (((r.get("data") or {}).get("generateShortLink") or {}).get("shortLink"))
    if not link:
        raise RuntimeError(json.dumps(r.get("errors") or r, ensure_ascii=False)[:300])
    return link


def links(pasta):
    cfg = json.load(open(os.path.join(pasta, "escolhidos.json"), encoding="utf-8"))
    saida, erros = {}, []
    if os.path.exists(os.path.join(pasta, "links.json")):  # troca de peça: mantém os links já feitos e só cria os que faltam
        saida = json.load(open(os.path.join(pasta, "links.json"), encoding="utf-8")).get("links", {})
    # Endereço do anúncio: primeiro o que as buscas já trouxeram (candidatos.json de qualquer dia).
    conhecidos = {}
    for f in glob.glob("*/candidatos.json") + glob.glob("decor/*/candidatos.json"):
        try:
            for c in json.load(open(f, encoding="utf-8")).get("candidatos", []):
                conhecidos[str(c.get("itemId"))] = c.get("anuncio")
        except Exception:
            pass
    for item in cfg.get("itens", []):
        if isinstance(item, dict):
            iid, url = str(item.get("itemId")), item.get("url")
        else:
            iid, url = str(item), None
        if iid in saida:
            continue
        url = url or conhecidos.get(iid)
        if not url:
            q = "query($i:Int64){productOfferV2(itemId:$i,limit:1){nodes{productLink}}}"
            r = chamar(q, {"i": int(iid)})
            nodes = ((r.get("data") or {}).get("productOfferV2") or {}).get("nodes") or []
            url = nodes[0].get("productLink") if nodes else None
        if not url:
            erros.append(f"{iid}: anúncio não encontrado")
            continue
        saida[iid] = {"anuncio": url}
        for rede in REDES + ["youtube"]:  # Daily e Decor: link próprio (Sub ID youtube) para a descrição do Short
            try:
                saida[iid][rede] = link_curto(url, rede)
            except Exception as e:
                erros.append(f"{iid}/{rede}: {e}")
            time.sleep(1)
    res = {"geradoEm": time.strftime("%Y-%m-%d %H:%M UTC", time.gmtime()), "links": saida}
    if erros:
        res["erros"] = erros
    json.dump(res, open(os.path.join(pasta, "links.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    print(f"{pasta}: links de {len(saida)} itens ({len(erros)} erros)")


def falta_link(pasta):
    """Há peça em escolhidos.json que ainda não está em links.json?"""
    ler = lambda f: json.load(open(os.path.join(pasta, f), encoding="utf-8"))
    ids = {str(i.get("itemId") if isinstance(i, dict) else i) for i in ler("escolhidos.json").get("itens", [])}
    return not ids <= set(ler("links.json").get("links", {}))


def links_youtube(pasta):
    """Decor: acrescenta o link com Sub ID "youtube" aos itens do links.json que ainda não têm (posts já feitos)."""
    p = os.path.join(pasta, "links.json")
    res = json.load(open(p, encoding="utf-8"))
    novos = 0
    for iid, d in res.get("links", {}).items():
        if d.get("youtube") or not d.get("anuncio"):
            continue
        try:
            d["youtube"] = link_curto(d["anuncio"], "youtube"); novos += 1
        except Exception as e:
            res.setdefault("erros", []).append(f"{iid}/youtube: {e}")
        time.sleep(1)
    if novos:
        json.dump(res, open(p, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    print(f"{pasta}: {novos} links do YouTube")


def verifica(pasta):
    """verifica.json {"itens": [itemId | {"itemId","shopId"}]} -> verificado.json: o produto ainda tem oferta de afiliado?"""
    cfg = json.load(open(os.path.join(pasta, "verifica.json"), encoding="utf-8"))
    out = {}
    campos = "itemId productName priceMin sales commissionRate ratingStar periodStartTime periodEndTime"
    for it in cfg.get("itens", []):
        iid, sid = (str(it.get("itemId")), it.get("shopId")) if isinstance(it, dict) else (str(it), None)
        try:
            filtro = (f"shopId:{int(sid)}," if sid else "") + f"itemId:{int(iid)}"  # números direto na consulta ("wrong type" com variável)
            r = chamar("{productOfferV2(%s,limit:1){nodes{%s}}}" % (filtro, campos))
            nodes = ((r.get("data") or {}).get("productOfferV2") or {}).get("nodes") or []
            out[iid] = dict(nodes[0], noAr=True) if nodes else {"noAr": False, "resposta": json.dumps(r, ensure_ascii=False)[:300]}
        except Exception as e:
            out[iid] = {"erro": str(e)[:200]}
        time.sleep(1)
    res = {"geradoEm": time.strftime("%Y-%m-%d %H:%M UTC", time.gmtime()), "itens": out}
    json.dump(res, open(os.path.join(pasta, "verificado.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    print(f"{pasta}: {sum(1 for v in out.values() if v.get('noAr'))} de {len(out)} no ar")


def short_futuro(pasta):
    """Decor: a pasta tem um Short do YouTube agendado para depois de agora (agendado.json, chave yt-N)?"""
    import datetime
    try:
        ag = json.load(open(os.path.join(pasta, "agendado.json"), encoding="utf-8"))
    except Exception:
        return False
    agora = datetime.datetime.now(datetime.timezone.utc)
    return any(k.startswith("yt-") and v.get("dueAt") and datetime.datetime.fromisoformat(v["dueAt"]) > agora
               for k, v in ag.items() if isinstance(v, dict))


def auto():
    dias = "20[0-9][0-9]-[01][0-9]-[0-3][0-9]"
    for pasta in sorted(glob.glob(dias) + glob.glob("decor/" + dias)):  # Daily da Lulu e Decor da Lulu
        tem = lambda f: os.path.exists(os.path.join(pasta, f))
        try:
            if tem("busca.json") and not tem("candidatos.json"):
                busca(pasta)
            if tem("escolhidos.json") and (not tem("links.json") or (os.path.basename(pasta) >= time.strftime("%Y-%m-%d") and falta_link(pasta))):
                links(pasta)
            # Daily e Decor: posts de hoje em diante sem o link do YouTube (Short) ganham o link com Sub ID "youtube"
            if (tem("links.json") and (os.path.basename(pasta) >= time.strftime("%Y-%m-%d") or short_futuro(pasta))
                    and '"youtube"' not in open(os.path.join(pasta, "links.json"), encoding="utf-8").read()):
                links_youtube(pasta)
            if tem("verifica.json") and not tem("verificado.json"):
                verifica(pasta)
        except Exception as e:
            print(f"{pasta}: erro {type(e).__name__}: {e}")


if __name__ == "__main__":
    if "--checa" in sys.argv:
        checa()
    if "--auto" in sys.argv:
        auto()
