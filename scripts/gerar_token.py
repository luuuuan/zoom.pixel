"""
Roda UMA vez no seu computador para gerar o refresh token de um canal.

  pip install google-auth-oauthlib
  python scripts/gerar_token.py client_secret.json

Abre o navegador: entre com a conta Google do canal e, se aparecer a lista
de canais, escolha o canal certo (What Happens Inside, Zoom Pixel ou Asked and Answered).
No final ele mostra o refresh token: copie e cole no Secret do GitHub
(YT_REFRESH_TOKEN_EN para o What Happens Inside, YT_REFRESH_TOKEN_PT para o Zoom Pixel,
YT_REFRESH_TOKEN_AA para o Asked and Answered). Repita uma vez para cada canal.

O token pede 3 permissoes: postar, ler os videos e ler o YouTube Analytics.
Na tela do Google, marque TODAS as caixas. Se uma ficar desmarcada, a parte dela nao funciona.
"""
import sys

from google_auth_oauthlib.flow import InstalledAppFlow

SCOPES = [
    "https://www.googleapis.com/auth/youtube.upload",        # postar videos
    "https://www.googleapis.com/auth/youtube.readonly",      # ler videos, views, curtidas
    "https://www.googleapis.com/auth/yt-analytics.readonly", # retencao, pais, idade (YouTube Analytics)
]

if len(sys.argv) < 2:
    sys.exit("uso: python scripts/gerar_token.py client_secret.json")

flow = InstalledAppFlow.from_client_secrets_file(sys.argv[1], SCOPES)
creds = flow.run_local_server(port=0, prompt="consent", access_type="offline")
faltando = [s for s in SCOPES if s not in (creds.granted_scopes or SCOPES)]
if faltando:
    print("\n!! ATENCAO: estas permissoes NAO foram aceitas (rode de novo e marque todas):")
    for f in faltando:
        print("   -", f)
print("\nREFRESH TOKEN (guarde como Secret no GitHub, nao compartilhe):\n")
print(creds.refresh_token)
print("\nYT_CLIENT_ID     =", creds.client_id)
print("YT_CLIENT_SECRET = (o 'client_secret' que esta dentro do seu client_secret.json)")
