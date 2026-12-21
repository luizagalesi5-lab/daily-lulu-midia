"""Robô: agenda no YouTube os Shorts do Decor da Lulu (itens "decor_youtube", pastas decor/AAAA-MM-DD) e do
Daily da Lulu (itens "daily_youtube", pastas AAAA-MM-DD na raiz). Cada canal tem a sua chave (refresh token);
o ID e a chave secreta do cliente OAuth são os mesmos (YT_DECOR_CLIENT_ID / YT_DECOR_CLIENT_SECRET).

Para cada item ainda não agendado: monta o Short (tools/short_decor.py) e envia pela API do YouTube como
privado + publishAt = mesmo horário do Instagram. Grava o id em agendado.json (chave do item, ex.: "yt-1").
Credenciais SÓ nos segredos YT_DECOR_CLIENT_ID, YT_DECOR_CLIENT_SECRET, YT_DECOR_REFRESH_TOKEN e
YT_DAILY_REFRESH_TOKEN (nunca imprimir).
Cota: o projeto da API é dividido com o Below The Headline (~6 envios/dia no total). Combinado: Decor 1 + Daily 2
por dia; por rodada, no máximo LIMITE envios por canal e LIMITE_TOTAL somando os dois.
Uso: python3 tools/youtube_decor.py decor/2026-12-11 [decor/2026-12-12 ...]
"""
import datetime, json, os, re, sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import short_decor

LIMITE = 3
LIMITE_TOTAL = 4
CANAIS = {
    "decor_youtube": {"token": "YT_DECOR_REFRESH_TOKEN", "tags": ["decoração", "achadinhos shopee", "decor da lulu"]},
    "daily_youtube": {"token": "YT_DAILY_REFRESH_TOKEN",
                      "tags": ["moda feminina", "achadinhos shopee", "look do dia", "daily da lulu"]},
}
RODAPE = ("\n\nCódigo de cada produto na foto: copie e cole na busca da Shopee."
          "\nPosso receber comissão pelas compras feitas a partir das indicações (afiliada Shopee).")
RODAPE_LINKS = ("\n\nTambém dá para copiar o código de cada produto na foto e colar na busca da Shopee."
                "\nOs links são de afiliada: posso receber comissão pelas compras feitas a partir deles.")


RODAPE_CODIGO = ("\n\nSe preferir, copie o código da peça e cole na busca da Shopee."
                 "\nOs links são de afiliada: posso receber comissão pelas compras feitas a partir deles.")


def arte_sem_codigo(dia, it):
    """Daily: desde 23/12/2026 (ou post com "semCodigo") o código sai só no texto, nunca na arte (Luiza, 21/12/2026)."""
    if it.get("canal") != "daily_youtube":
        return False
    man = json.load(open(os.path.join(dia, "manifesto.json"), encoding="utf-8"))
    n = int(re.sub(r"\D", "", it.get("chave", "yt-1")) or 1)
    return str(man.get("data", "")) >= "2026-12-23" or any(p.get("semCodigo") for p in man["posts"] if int(p.get("post", 1)) == n)


def lista_links(dia, it):
    """Linhas "1. Nome: link" com o link de afiliada (Sub ID youtube; se faltar, o do Instagram) de cada foto do Short."""
    try:
        man = json.load(open(os.path.join(dia, "manifesto.json"), encoding="utf-8"))
        lk = json.load(open(os.path.join(dia, "links.json"), encoding="utf-8")).get("links", {})
    except Exception:
        return []
    n = int(re.sub(r"\D", "", it.get("chave", "yt-1")) or 1)
    post = next((p for p in man.get("posts", []) if int(p.get("post", 1)) == n), (man.get("posts") or [{}])[0])
    fotos, out = post.get("fotos", []), []
    imgs = it.get("imagens") or [f"-{i + 1}.jpg" for i in range(len(fotos))]  # vídeo da modelo: todas as peças do post
    for k, img in enumerate(imgs):
        m = re.search(r"-(\d+)\.jpg$", img)
        i = int(m.group(1)) - 1 if m else k
        if i >= len(fotos):
            return []
        d = lk.get(str(fotos[i].get("produto")), {})
        url = d.get("youtube") or d.get("instagram")
        if not url:
            return []
        its = it.get("itens") or []
        nome = (its[k].get("nome") if k < len(its) else "") or fotos[i].get("nome", "") or f"Peça {k + 1}"
        c = fotos[i].get("codigo") or ""
        cod = f" (código {c[:3]}-{c[3:6]}-{c[6:]})" if len(c) == 9 and arte_sem_codigo(dia, it) else ""
        out.append(f"{k + 1}. {nome}: {url}{cod}")
    return out


def descricao(dia, it):
    linhas = lista_links(dia, it)
    onde = "no vídeo" if it.get("video") else "na foto"
    if linhas and arte_sem_codigo(dia, it):
        rod = RODAPE_CODIGO if any("(código " in x for x in linhas) else RODAPE_CODIGO.replace("\n\nSe preferir, copie o código da peça e cole na busca da Shopee.\n", "\n\n")
        return it.get("descricao", "") + "\n\nLinks dos produtos na Shopee:\n" + "\n".join(linhas) + rod
    if not linhas:
        return it.get("descricao", "") + RODAPE.replace("na foto", onde)
    return it.get("descricao", "") + "\n\nLinks dos produtos na Shopee:\n" + "\n".join(linhas) + RODAPE_LINKS.replace("na foto", onde)


def yt(token="YT_DECOR_REFRESH_TOKEN"):
    from google.oauth2.credentials import Credentials
    from googleapiclient.discovery import build
    c = Credentials(None, refresh_token=os.environ[token], client_id=os.environ["YT_DECOR_CLIENT_ID"],
                    client_secret=os.environ["YT_DECOR_CLIENT_SECRET"], token_uri="https://oauth2.googleapis.com/token",
                    scopes=["https://www.googleapis.com/auth/youtube.upload", "https://www.googleapis.com/auth/youtube"])
    return build("youtube", "v3", credentials=c, cache_discovery=False)


def envia(y, arquivo, it, dia=""):
    from googleapiclient.http import MediaFileUpload
    pub = datetime.datetime.fromisoformat(it["dueAt"]).astimezone(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    body = {"snippet": {"title": it["titulo"][:100], "description": descricao(dia, it)[:4900],
                        "tags": it.get("tags", CANAIS.get(it.get("canal"), CANAIS["decor_youtube"])["tags"]), "categoryId": "26",
                        "defaultLanguage": "pt-BR", "defaultAudioLanguage": "pt-BR"},
            "status": {"privacyStatus": "private", "publishAt": pub, "selfDeclaredMadeForKids": False,
                       "containsSyntheticMedia": False}}  # decisão da Luiza (13/12/2026): sem o rótulo de IA
    req = y.videos().insert(part="snippet,status", body=body,
                            media_body=MediaFileUpload(arquivo, chunksize=8 * 1024 * 1024, resumable=True))
    r = None
    while r is None:
        _, r = req.next_chunk()
    return r["id"]


def atualiza_descricao(y, vid, texto):
    r = y.videos().list(part="snippet", id=vid).execute()
    if not r.get("items"):
        raise RuntimeError("vídeo não encontrado")
    sn = r["items"][0]["snippet"]
    novo = {k: sn[k] for k in ("title", "categoryId", "tags", "defaultLanguage", "defaultAudioLanguage") if k in sn}
    novo["description"] = texto[:4900]
    y.videos().update(part="snippet", body={"id": vid, "snippet": novo}).execute()


def main():
    agora = datetime.datetime.now(datetime.timezone.utc) + datetime.timedelta(minutes=20)
    clientes, enviados = {}, {}
    for dia in sys.argv[1:]:
        ap = os.path.join(dia, "agenda.json")
        if not os.path.exists(ap):
            continue
        canal = "decor_youtube" if dia.startswith("decor/") else "daily_youtube"
        cfg = CANAIS[canal]
        faltam = [k for k in ("YT_DECOR_CLIENT_ID", "YT_DECOR_CLIENT_SECRET", cfg["token"]) if not os.environ.get(k)]
        itens = [it for it in json.load(open(ap))["itens"] if it.get("canal") == canal]
        if not itens:
            continue
        op = os.path.join(dia, "agendado.json")
        feito = json.load(open(op)) if os.path.exists(op) else {}

        def cliente():
            if canal not in clientes:
                clientes[canal] = yt(cfg["token"])
            return clientes[canal]

        for it in itens:
            k = it["chave"]
            if feito.get(k, {}).get("id"):
                # Short já agendado e ainda não publicado: põe os links dos produtos na descrição (uma vez só)
                if (not faltam and not feito[k].get("descLinks") and lista_links(dia, it)
                        and datetime.datetime.fromisoformat(feito[k].get("dueAt", it["dueAt"])) > agora):
                    try:
                        atualiza_descricao(cliente(), feito[k]["id"], descricao(dia, it))
                        feito[k]["descLinks"] = True; print(dia, k, "descrição com links atualizada")
                    except Exception as e:
                        print(dia, k, "ERRO ao atualizar descrição:", str(e)[:300])
                continue
            if datetime.datetime.fromisoformat(it["dueAt"]) <= agora:
                feito[k] = {"erro": "horário já passou"}; print(dia, k, "horário já passou"); continue
            try:
                arq = short_decor.prepara(dia, it)
                if faltam:
                    feito[k] = {"erro": "faltam os segredos do YouTube: " + ", ".join(faltam)}; print(dia, k, feito[k]["erro"]); continue
                if enviados.get(canal, 0) >= LIMITE or sum(enviados.values()) >= LIMITE_TOTAL:
                    print(dia, k, "PENDENTE: limite de envios desta rodada"); continue
                vid = envia(cliente(), arq, it, dia); enviados[canal] = enviados.get(canal, 0) + 1
                feito[k] = {"id": vid, "dueAt": it["dueAt"], "link": f"https://youtu.be/{vid}"}
                print(dia, k, "agendado:", f"https://youtu.be/{vid}")
            except Exception as e:  # não derruba o resto do robô (Buffer etc.)
                feito[k] = {"erro": str(e)[:300]}; print(dia, k, "ERRO:", str(e)[:300])
        json.dump(feito, open(op, "w"), ensure_ascii=False, indent=1)


if __name__ == "__main__":
    main()
