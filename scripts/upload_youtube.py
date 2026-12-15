"""
Sobe no YouTube cada pasta de videos/ que tenha meta.json e ainda nao tenha uploaded.json.

O canal e definido pela pasta:
  videos/what-happens-inside/<nome>/   -> canal What Happens Inside (ingles)
  videos/zoom-pixel/<nome>/            -> canal Zoom Pixel (portugues)

Dentro de cada pasta de video:
  video.mp4      (obrigatorio)
  meta.json      (obrigatorio: titulo, descricao, tags...)
  capa.png|jpg   (opcional: capa personalizada, ate 2 MB)

Depois do envio, o script grava videos/<nome>/uploaded.json com o ID e o link do video,
para a mesma pasta nunca ser enviada duas vezes.

Variaveis de ambiente (vem dos Secrets do GitHub):
  YT_CLIENT_ID, YT_CLIENT_SECRET
  YT_REFRESH_TOKEN_EN   -> canal What Happens Inside (ingles)
  YT_REFRESH_TOKEN_PT   -> canal Zoom Pixel (portugues), opcional
  ONLY_FOLDER           -> opcional: envia so essa pasta (ex.: videos/meu-video)
  DRY_RUN=1             -> so mostra o que faria, sem enviar
"""
import json
import os
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
VIDEOS = ROOT / "videos"
SCOPES = ["https://www.googleapis.com/auth/youtube.upload"]
TOKEN_ENV = {"en": "YT_REFRESH_TOKEN_EN", "pt": "YT_REFRESH_TOKEN_PT"}
# pasta do canal -> (canal, idioma padrao)
CHANNEL_DIRS = {"what-happens-inside": ("en", "en"), "zoom-pixel": ("pt", "pt-BR")}

DEFAULTS = {
    "channel": "en",
    "privacy": "public",          # public | unlisted | private
    "category_id": "28",          # Ciencia e Tecnologia
    "language": "en",
    "made_for_kids": False,
    "notify_subscribers": True,
    "tags": [],
    "publish_at": None,           # ex.: "2026-12-16T15:00:00-03:00" (o video fica privado ate essa hora)
}


def load_meta(folder: Path) -> dict:
    meta = dict(DEFAULTS)
    channel, lang = CHANNEL_DIRS[folder.parent.name]
    meta["channel"], meta["language"] = channel, lang
    data = json.loads((folder / "meta.json").read_text(encoding="utf-8"))
    data.pop("channel", None)  # o canal vem sempre da pasta
    meta.update(data)
    for key in ("title", "description"):
        if not str(meta.get(key, "")).strip():
            raise ValueError(f"{folder.name}: meta.json precisa de '{key}'")
    if len(meta["title"]) > 100:
        raise ValueError(f"{folder.name}: o titulo passa de 100 caracteres")
    if meta["channel"] not in TOKEN_ENV:
        raise ValueError(f"{folder.name}: 'channel' deve ser 'en' ou 'pt'")
    return meta


def pending_folders() -> list:
    only = os.environ.get("ONLY_FOLDER", "").strip().strip("/")
    folders = []
    candidates = []
    for cdir in CHANNEL_DIRS:
        base = VIDEOS / cdir
        if base.exists():
            candidates += sorted(base.iterdir())
    for f in candidates:
        if not f.is_dir() or f.name.startswith(("_", ".")):
            continue
        if only and f.resolve() != (ROOT / only).resolve():
            continue
        if (f / "meta.json").exists() and not (f / "uploaded.json").exists():
            if not (f / "video.mp4").exists():
                print(f"!! {f.name}: falta o video.mp4, pulando")
                continue
            folders.append(f)
    return folders


def youtube_client(channel: str):
    from google.oauth2.credentials import Credentials
    from googleapiclient.discovery import build

    token = os.environ.get(TOKEN_ENV[channel], "").strip()
    if not token:
        raise RuntimeError(f"Secret {TOKEN_ENV[channel]} nao configurado")
    creds = Credentials(
        token=None,
        refresh_token=token,
        token_uri="https://oauth2.googleapis.com/token",
        client_id=os.environ["YT_CLIENT_ID"],
        client_secret=os.environ["YT_CLIENT_SECRET"],
        scopes=SCOPES,
    )
    return build("youtube", "v3", credentials=creds, cache_discovery=False)


def upload(yt, folder: Path, meta: dict) -> str:
    from googleapiclient.http import MediaFileUpload

    status = {
        "privacyStatus": meta["privacy"],
        "selfDeclaredMadeForKids": bool(meta["made_for_kids"]),
        "embeddable": True,
        "license": "youtube",
    }
    if meta.get("publish_at"):
        status["privacyStatus"] = "private"   # o YouTube exige privado para agendar
        status["publishAt"] = meta["publish_at"]

    body = {
        "snippet": {
            "title": meta["title"],
            "description": meta["description"],
            "tags": meta["tags"],
            "categoryId": str(meta["category_id"]),
            "defaultLanguage": meta["language"],
            "defaultAudioLanguage": meta["language"],
        },
        "status": status,
    }
    media = MediaFileUpload(str(folder / "video.mp4"), mimetype="video/mp4", chunksize=8 * 1024 * 1024, resumable=True)
    req = yt.videos().insert(part="snippet,status", body=body, media_body=media,
                             notifySubscribers=bool(meta["notify_subscribers"]))
    response, tries = None, 0
    while response is None:
        try:
            st, response = req.next_chunk()
            if st:
                print(f"   enviando... {int(st.progress() * 100)}%")
        except Exception as e:  # erros de rede passageiros: tenta de novo
            tries += 1
            if tries > 5:
                raise
            print(f"   falha temporaria ({e}); tentando de novo em {2 ** tries}s")
            time.sleep(2 ** tries)
    return response["id"]


def set_thumbnail(yt, folder: Path, video_id: str) -> str:
    from googleapiclient.http import MediaFileUpload

    for name, mime in (("capa.png", "image/png"), ("capa.jpg", "image/jpeg"), ("capa.jpeg", "image/jpeg")):
        p = folder / name
        if p.exists():
            if p.stat().st_size > 2 * 1024 * 1024:
                return f"capa ignorada: {name} passa de 2 MB"
            try:
                yt.thumbnails().set(videoId=video_id, media_body=MediaFileUpload(str(p), mimetype=mime)).execute()
                return f"capa {name} aplicada"
            except Exception as e:
                return f"capa NAO aplicada ({e}). Confira se o canal esta verificado em youtube.com/verify"
    return "sem capa na pasta"


def main() -> int:
    folders = pending_folders()
    if not folders:
        print("Nada novo para enviar.")
        return 0
    dry = os.environ.get("DRY_RUN") == "1"
    failed = 0
    for folder in folders:
        try:
            meta = load_meta(folder)
        except Exception as e:
            print(f"!! {e}")
            failed += 1
            continue
        print(f"-> {folder.parent.name}/{folder.name}: '{meta['title']}' ({meta['privacy']})")
        if dry:
            continue
        try:
            yt = youtube_client(meta["channel"])
            vid = upload(yt, folder, meta)
            thumb = set_thumbnail(yt, folder, vid)
            info = {"video_id": vid, "url": f"https://www.youtube.com/watch?v={vid}",
                    "channel": meta["channel"], "privacy": meta["privacy"], "thumbnail": thumb,
                    "uploaded_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())}
            (folder / "uploaded.json").write_text(json.dumps(info, indent=2, ensure_ascii=False), encoding="utf-8")
            print(f"   OK: {info['url']} | {thumb}")
            summary = os.environ.get("GITHUB_STEP_SUMMARY")
            if summary:
                with open(summary, "a", encoding="utf-8") as fh:
                    fh.write(f"- **{meta['title']}** → {info['url']} ({thumb})\n")
        except Exception as e:
            print(f"!! {folder.name}: erro no envio: {e}")
            failed += 1
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
