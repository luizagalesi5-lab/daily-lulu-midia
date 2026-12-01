"""Shopee Afiliados - Open API (GraphQL). Credenciais vêm dos secrets
SHOPEE_APP_ID e SHOPEE_SECRET do GitHub; nunca são impressas.
Uso: python3 tools/shopee.py --checa   -> grava tools/status-shopee.txt
"""
import hashlib, json, os, sys, time, urllib.request, urllib.error

URL = "https://open-api.affiliate.shopee.com.br/graphql"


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


if __name__ == "__main__":
    if "--checa" in sys.argv:
        checa()
