"""
Estatisticas dos canais (so leitura), com os mesmos tokens do upload.
Para cada canal: todos os videos do canal (nao so os enviados pelo GitHub) com views/curtidas/
comentarios, e do YouTube Analytics: retencao por video, paises e fontes de trafego.
O resultado sai no log e no resumo da execucao (aba Actions).
Precisa de tokens com youtube.readonly e yt-analytics.readonly (ver scripts/gerar_token.py).
O YouTube Analytics so mostra dados 2 a 3 dias depois, entao videos novos podem vir vazios.
"""
import json
import os
from datetime import date, timedelta

from google.auth.transport.requests import Request
from google.oauth2.credentials import Credentials
from googleapiclient.discovery import build

TOKEN_ENV = {"en": "YT_REFRESH_TOKEN_EN", "pt": "YT_REFRESH_TOKEN_PT", "aa": "YT_REFRESH_TOKEN_AA"}
DIAS = int(os.environ.get("DIAS", "28") or 28)


def creds(channel):
    tok = os.environ.get(TOKEN_ENV[channel], "").strip()
    if not tok:
        return None
    c = Credentials(token=None, refresh_token=tok, token_uri="https://oauth2.googleapis.com/token",
                    client_id=os.environ["YT_CLIENT_ID"], client_secret=os.environ["YT_CLIENT_SECRET"])
    c.refresh(Request())
    return c


def safe(label, fn):
    try:
        return fn()
    except Exception as e:
        msg = str(e)[:400]
        print(f"  {label} ERRO: {msg}")
        return {"erro": msg}


def canal(ch):
    c = creds(ch)
    if not c:
        return {"erro": "sem token"}
    yt = build("youtube", "v3", credentials=c, cache_discovery=False)
    ya = build("youtubeAnalytics", "v2", credentials=c, cache_discovery=False)
    me = yt.channels().list(part="snippet,statistics,contentDetails", mine=True).execute()["items"][0]
    res = {"canal": me["snippet"]["title"], "id": me["id"], "inscritos": me["statistics"].get("subscriberCount"),
           "views_total": me["statistics"].get("viewCount")}
    uploads = me["contentDetails"]["relatedPlaylists"]["uploads"]
    ids = []
    req = yt.playlistItems().list(part="contentDetails", playlistId=uploads, maxResults=50)
    while req and len(ids) < 200:
        r = req.execute()
        ids += [i["contentDetails"]["videoId"] for i in r.get("items", [])]
        req = yt.playlistItems().list_next(req, r)
    videos = []
    for k in range(0, len(ids), 50):
        r = yt.videos().list(part="snippet,statistics,status,contentDetails", id=",".join(ids[k:k + 50])).execute()
        for v in r.get("items", []):
            s = v.get("statistics", {})
            views = int(s.get("viewCount", 0))
            inter = int(s.get("likeCount", 0)) + int(s.get("commentCount", 0))
            videos.append({"id": v["id"], "titulo": v["snippet"]["title"], "publicado": v["snippet"]["publishedAt"],
                           "privacidade": v["status"]["privacyStatus"], "duracao": v["contentDetails"]["duration"],
                           "bloqueio_regiao": v["contentDetails"].get("regionRestriction"),
                           "status_upload": v["status"].get("uploadStatus"),
                           "motivo_rejeicao": v["status"].get("rejectionReason") or v["status"].get("failureReason"),
                           "licenciado": v["contentDetails"].get("licensedContent"),
                           "views": views, "curtidas": int(s.get("likeCount", 0)),
                           "comentarios": int(s.get("commentCount", 0)),
                           "engajamento_%": round(100 * inter / views, 2) if views else None})
    res["videos"] = sorted(videos, key=lambda x: -x["views"])
    ini, fim = (date.today() - timedelta(days=DIAS)).isoformat(), date.today().isoformat()

    def q(**kw):
        r = ya.reports().query(ids="channel==MINE", startDate=ini, endDate=fim, **kw).execute()
        cols = [h["name"] for h in r.get("columnHeaders", [])]
        return [dict(zip(cols, row)) for row in r.get("rows", [])]

    res["analytics_por_video"] = safe("analytics video", lambda: q(
        metrics="views,engagedViews,averageViewDuration,averageViewPercentage,likes,shares,subscribersGained",
        dimensions="video", sort="-views", maxResults=50))
    res["paises"] = safe("paises", lambda: q(metrics="views", dimensions="country", sort="-views", maxResults=15))
    res["trafego"] = safe("trafego", lambda: q(metrics="views", dimensions="insightTrafficSourceType", sort="-views"))
    tot = sum(p["views"] for p in res["paises"]) if isinstance(res["paises"], list) else 0
    if tot:
        us = sum(p["views"] for p in res["paises"] if p["country"] == "US")
        res["eua_%"] = round(100 * us / tot, 1)
    return res


def main():
    out = {}
    for ch in TOKEN_ENV:
        if os.environ.get("CANAL") and os.environ["CANAL"] != ch:
            continue
        print(f"\n=== canal {ch}")
        out[ch] = safe(f"canal {ch}", lambda: canal(ch))
        print("RESULTADO_JSON " + json.dumps({ch: out[ch]}, ensure_ascii=False))
    summary = os.environ.get("GITHUB_STEP_SUMMARY")
    if summary:
        with open(summary, "a", encoding="utf-8") as fh:
            for ch, r in out.items():
                if not isinstance(r, dict) or "videos" not in r:
                    fh.write(f"### {ch}: {r}\n")
                    continue
                fh.write(f"### {r['canal']} ({r['inscritos']} inscritos)"
                         + (f" | EUA: {r['eua_%']}%" if "eua_%" in r else "") + "\n\n")
                fh.write("| Video | Views | Curtidas | Engaj. % |\n|---|---|---|---|\n")
                for v in r["videos"]:
                    fh.write(f"| {v['titulo'][:60]} | {v['views']} | {v['curtidas']} | {v['engajamento_%']} |\n")
                fh.write("\n")


if __name__ == "__main__":
    main()
