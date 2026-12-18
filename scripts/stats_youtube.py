"""
Teste: le estatisticas dos videos enviados (uploaded.json) usando os mesmos tokens do upload.
So leitura. Mostra o que a API devolve, ou o erro, canal por canal.
"""
import json
import os
from datetime import date, timedelta
from pathlib import Path

from google.oauth2.credentials import Credentials
from googleapiclient.discovery import build

ROOT = Path(__file__).resolve().parent.parent
TOKEN_ENV = {"en": "YT_REFRESH_TOKEN_EN", "pt": "YT_REFRESH_TOKEN_PT", "aa": "YT_REFRESH_TOKEN_AA"}


def creds(channel):
    tok = os.environ.get(TOKEN_ENV[channel], "").strip()
    if not tok:
        return None
    c = Credentials(token=None, refresh_token=tok, token_uri="https://oauth2.googleapis.com/token",
                    client_id=os.environ["YT_CLIENT_ID"], client_secret=os.environ["YT_CLIENT_SECRET"])
    from google.auth.transport.requests import Request
    c.refresh(Request())
    return c


def main():
    ids = {}
    for up in sorted((ROOT / "videos").glob("*/*/uploaded.json")):
        d = json.loads(up.read_text(encoding="utf-8"))
        ids.setdefault(d["channel"], []).append((up.parent.name, d["video_id"]))
    out = {}
    for ch, vids in ids.items():
        print(f"\n=== canal {ch} ({len(vids)} videos)")
        res = {"videos": vids}
        try:
            c = creds(ch)
        except Exception as e:
            print("  token: ERRO", e); out[ch] = {"erro_token": str(e)}; continue
        if not c:
            print("  sem token"); continue
        print("  escopos do token:", getattr(c, "granted_scopes", None) or c.scopes)
        yt = build("youtube", "v3", credentials=c, cache_discovery=False)
        try:
            r = yt.videos().list(part="snippet,statistics,status,contentDetails",
                                 id=",".join(v for _, v in vids)).execute()
            res["videos_list"] = [{"id": i["id"], "titulo": i["snippet"]["title"], "stats": i.get("statistics"),
                                   "status": i.get("status"), "duracao": i["contentDetails"]["duration"]}
                                  for i in r.get("items", [])]
            print("  videos.list OK:", json.dumps(res["videos_list"], ensure_ascii=False)[:3000])
        except Exception as e:
            print("  videos.list ERRO:", str(e)[:500]); res["videos_list_erro"] = str(e)[:500]
        try:
            ya = build("youtubeAnalytics", "v2", credentials=c, cache_discovery=False)
            r = ya.reports().query(ids="channel==MINE", startDate=(date.today() - timedelta(days=7)).isoformat(),
                                   endDate=date.today().isoformat(), metrics="views,averageViewPercentage,likes",
                                   dimensions="video", sort="-views", maxResults=25).execute()
            print("  analytics OK:", json.dumps(r.get("rows"), ensure_ascii=False))
            res["analytics"] = r.get("rows")
        except Exception as e:
            print("  analytics ERRO:", str(e)[:500]); res["analytics_erro"] = str(e)[:500]
        out[ch] = res
    summary = os.environ.get("GITHUB_STEP_SUMMARY")
    if summary:
        with open(summary, "a", encoding="utf-8") as fh:
            fh.write("```json\n" + json.dumps(out, indent=2, ensure_ascii=False)[:60000] + "\n```\n")


if __name__ == "__main__":
    main()
