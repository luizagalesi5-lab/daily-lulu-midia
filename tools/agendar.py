"""Robô: agenda no Buffer o que está em AAAA-MM-DD/agenda.json (só existe depois do "pronto" da Luiza).

agenda.json = {"itens": [
  {"chave": "ig-1", "canal": "instagram", "dueAt": "2026-11-30T12:00:00-03:00", "texto": "...",
   "imagens": ["igr1-1.jpg", "igr1-2.jpg", "igr1-3.jpg"], "alt": ["...", "...", "..."]},
  {"chave": "ig-2", "canal": "instagram", "dueAt": "...", "texto": "...", "video": "video/post2-final.mp4"},
  {"chave": "pin-1-1", "canal": "pinterest", "dueAt": "...", "texto": "...", "imagem": "post1-1-pin.jpg",
   "alt": "...", "titulo": "...", "pasta": "<boardServiceId>", "link": "https://s.shopee.com.br/..."}
]}
Grava AAAA-MM-DD/agendado.json com o id do Buffer de cada item (não repete o que já foi).
Itens recusados pelo limite do Buffer ficam pendentes e são tentados de novo na próxima rodada.
Uso: BUFFER_API_KEY=... python3 tools/agendar.py <sha do commit> 2026-11-30 [...]
"""
import json, os, sys, urllib.request, datetime

API = "https://api.buffer.com"
REPO = "luizagalesi5-lab/daily-lulu-midia"
CANAL = {"instagram": "6ae3ee072f1f5ed64818a960", "pinterest": "6aea0eb3e29c69a1714cf5e9",
         "decor_instagram": "6aefecc362b70b94b0b8659f"}  # decor_instagram = @ do Decor da Lulu
ENUMS = {"schedulingType", "mode", "type"}


def gql(v, chave=None):
    if isinstance(v, dict):
        return "{" + ", ".join(f"{k}: {gql(x, k)}" for k, x in v.items()) + "}"
    if isinstance(v, list):
        return "[" + ", ".join(gql(x) for x in v) + "]"
    if isinstance(v, bool):
        return "true" if v else "false"
    if chave in ENUMS:
        return v
    return json.dumps(v, ensure_ascii=False)


def chama(entrada):
    q = ("mutation { createPost(input: " + gql(entrada) + ") { ... on PostActionSuccess { post { id dueAt } } "
         "... on MutationError { message } } }")
    req = urllib.request.Request(API, data=json.dumps({"query": q}).encode(), method="POST", headers={
        "Authorization": "Bearer " + os.environ["BUFFER_API_KEY"], "Content-Type": "application/json"})
    r = json.load(urllib.request.urlopen(req, timeout=60))
    if r.get("errors"):
        return None, "; ".join(e.get("message", "") for e in r["errors"])
    d = r["data"]["createPost"]
    return (d["post"]["id"], None) if d.get("post") else (None, d.get("message", "erro"))


def entrada(it, base):
    e = {"channelId": CANAL[it["canal"]], "text": it["texto"], "schedulingType": "automatic",
         "mode": "customScheduled", "dueAt": it["dueAt"]}
    if it["canal"] in ("instagram", "decor_instagram"):
        if it.get("video"):
            e["assets"] = [{"video": {"url": base + it["video"]}}]
            e["metadata"] = {"instagram": {"type": "reel", "shouldShareToFeed": True, "isAiGenerated": False}}
        else:
            alts = it.get("alt") or [""] * len(it["imagens"])
            e["assets"] = [{"image": {"url": base + f, "metadata": {"altText": a}}} for f, a in zip(it["imagens"], alts)]
            e["metadata"] = {"instagram": {"type": "post", "shouldShareToFeed": True, "isAiGenerated": False}}
    else:
        e["assets"] = [{"image": {"url": base + it["imagem"], "metadata": {"altText": it.get("alt", "")}}}]
        e["metadata"] = {"pinterest": {"boardServiceId": it["pasta"], "title": it["titulo"], "url": it["link"]}}
    return e


def checa():
    req = urllib.request.Request(API, data=json.dumps({"query": "query { account { email organizations { id name } } }"}).encode(),
                                 method="POST", headers={"Authorization": "Bearer " + os.environ.get("BUFFER_API_KEY", ""),
                                                         "Content-Type": "application/json"})
    try:
        r = json.load(urllib.request.urlopen(req, timeout=60))
        ok = bool(r.get("data", {}).get("account"))
        msg = "ok" if ok else "erro: " + json.dumps(r.get("errors"))[:300]
    except Exception as e:
        msg = "erro: " + str(e)[:300]
    open("tools/status-buffer.txt", "w").write(datetime.datetime.now().isoformat(timespec="minutes") + " chave do Buffer: " + msg + "\n")
    print("chave do Buffer:", msg)


def main():
    if sys.argv[1] == "--checa":
        return checa()
    if sys.argv[1] == "--rascunho":
        # teste de formato: cria 1 RASCUNHO (não agenda, não publica) de pin e de post do Instagram
        base = f"https://raw.githubusercontent.com/{REPO}/main/2026-11-29/"
        res = []
        for it in [{"canal": "pinterest", "texto": "TESTE (rascunho)", "imagem": "post2-1-pin.jpg", "titulo": "Teste",
                    "pasta": "1094867428102110306", "link": "https://s.shopee.com.br/9pgDxkdUCV", "dueAt": "2026-12-31T12:00:00-03:00"},
                   {"canal": "instagram", "texto": "TESTE (rascunho)", "video": "video/post2-final.mp4", "dueAt": "2026-12-31T12:00:00-03:00"}]:
            e = entrada(it, base); e["saveToDraft"] = True
            res.append(str(chama(e)))
        open("tools/status-buffer.txt", "a").write("rascunhos: " + " | ".join(res) + "\n"); print(res); return
    sha, dias = sys.argv[1], sys.argv[2:]
    agora = datetime.datetime.now(datetime.timezone.utc) + datetime.timedelta(minutes=5)
    for dia in dias:
        ap = os.path.join(dia, "agenda.json")
        if not os.path.exists(ap):
            continue
        op = os.path.join(dia, "agendado.json")
        feito = json.load(open(op)) if os.path.exists(op) else {}
        base = f"https://raw.githubusercontent.com/{REPO}/{sha}/{dia}/"
        for it in json.load(open(ap))["itens"]:
            k = it["chave"]
            if it.get("canal") in ("decor_youtube", "daily_youtube"):  # YouTube: quem agenda é tools/youtube_decor.py
                continue
            if feito.get(k, {}).get("id"):
                continue
            if datetime.datetime.fromisoformat(it["dueAt"]) <= agora:
                feito[k] = {"erro": "horário já passou"}; print(dia, k, "horário já passou"); continue
            pid, err = chama(entrada(it, base))
            feito[k] = {"id": pid, "dueAt": it["dueAt"]} if pid else {"erro": err}
            print(dia, k, pid or ("PENDENTE: " + err))
        json.dump(feito, open(op, "w"), ensure_ascii=False, indent=1)


if __name__ == "__main__":
    main()
