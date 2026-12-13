"""Robô: agenda no YouTube (canal Decor da Lulu) os itens "decor_youtube" do agenda.json.

Para cada item ainda não agendado: monta o Short (tools/short_decor.py) e envia pela API do YouTube como
privado + publishAt = mesmo horário do Instagram. Grava o id em agendado.json (chave do item, ex.: "yt-1").
Credenciais SÓ nos segredos YT_DECOR_CLIENT_ID, YT_DECOR_CLIENT_SECRET, YT_DECOR_REFRESH_TOKEN (nunca imprimir).
O projeto da API é dividido com o Below The Headline: no máximo 3 envios do Decor por rodada.
Uso: python3 tools/youtube_decor.py decor/2026-12-11 [decor/2026-12-12 ...]
"""
import datetime, json, os, sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import short_decor

LIMITE = 3
RODAPE = ("\n\nCódigo de cada produto na foto: copie e cole na busca da Shopee."
          "\nPosso receber comissão pelas compras feitas a partir das indicações (afiliada Shopee).")


def yt():
    from google.oauth2.credentials import Credentials
    from googleapiclient.discovery import build
    c = Credentials(None, refresh_token=os.environ["YT_DECOR_REFRESH_TOKEN"], client_id=os.environ["YT_DECOR_CLIENT_ID"],
                    client_secret=os.environ["YT_DECOR_CLIENT_SECRET"], token_uri="https://oauth2.googleapis.com/token",
                    scopes=["https://www.googleapis.com/auth/youtube.upload", "https://www.googleapis.com/auth/youtube"])
    return build("youtube", "v3", credentials=c, cache_discovery=False)


def envia(y, arquivo, it):
    from googleapiclient.http import MediaFileUpload
    pub = datetime.datetime.fromisoformat(it["dueAt"]).astimezone(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    body = {"snippet": {"title": it["titulo"][:100], "description": it.get("descricao", "") + RODAPE,
                        "tags": it.get("tags", ["decoração", "achadinhos shopee", "decor da lulu"]), "categoryId": "26",
                        "defaultLanguage": "pt-BR", "defaultAudioLanguage": "pt-BR"},
            "status": {"privacyStatus": "private", "publishAt": pub, "selfDeclaredMadeForKids": False,
                       # fotos de ambiente geradas por IA (Google Flow) com aparência real -> rótulo de conteúdo sintético
                       "containsSyntheticMedia": True}}
    req = y.videos().insert(part="snippet,status", body=body,
                            media_body=MediaFileUpload(arquivo, chunksize=8 * 1024 * 1024, resumable=True))
    r = None
    while r is None:
        _, r = req.next_chunk()
    return r["id"]


def main():
    faltam = [k for k in ("YT_DECOR_CLIENT_ID", "YT_DECOR_CLIENT_SECRET", "YT_DECOR_REFRESH_TOKEN") if not os.environ.get(k)]
    agora = datetime.datetime.now(datetime.timezone.utc) + datetime.timedelta(minutes=20)
    y, enviados = None, 0
    for dia in sys.argv[1:]:
        ap = os.path.join(dia, "agenda.json")
        if not dia.startswith("decor/") or not os.path.exists(ap):
            continue
        itens = [it for it in json.load(open(ap))["itens"] if it.get("canal") == "decor_youtube"]
        if not itens:
            continue
        op = os.path.join(dia, "agendado.json")
        feito = json.load(open(op)) if os.path.exists(op) else {}
        for it in itens:
            k = it["chave"]
            if feito.get(k, {}).get("id"):
                continue
            if datetime.datetime.fromisoformat(it["dueAt"]) <= agora:
                feito[k] = {"erro": "horário já passou"}; print(dia, k, "horário já passou"); continue
            try:
                arq = short_decor.monta(dia, it)
                if faltam:
                    feito[k] = {"erro": "faltam os segredos do YouTube: " + ", ".join(faltam)}; print(dia, k, feito[k]["erro"]); continue
                if enviados >= LIMITE:
                    print(dia, k, "PENDENTE: limite de envios desta rodada"); continue
                y = y or yt()
                vid = envia(y, arq, it); enviados += 1
                feito[k] = {"id": vid, "dueAt": it["dueAt"], "link": f"https://youtu.be/{vid}"}
                print(dia, k, "agendado:", f"https://youtu.be/{vid}")
            except Exception as e:  # não derruba o resto do robô (Buffer etc.)
                feito[k] = {"erro": str(e)[:300]}; print(dia, k, "ERRO:", str(e)[:300])
        json.dump(feito, open(op, "w"), ensure_ascii=False, indent=1)


if __name__ == "__main__":
    main()
