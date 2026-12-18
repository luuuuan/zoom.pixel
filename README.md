# Postar no YouTube pelo GitHub Actions

Toda vez que você sobe uma pasta nova em `videos/`, o GitHub posta o vídeo no YouTube sozinho: título, descrição, tags, capa e agendamento, tudo lido do `meta.json`. Depois ele grava um `uploaded.json` com o link, para nunca postar o mesmo vídeo duas vezes.

## 1. Google Cloud (uma vez só)

1. Entre em https://console.cloud.google.com e crie um projeto (ex.: `postador-youtube`).
2. Em **APIs e serviços → Biblioteca**, ative a **YouTube Data API v3** e a **YouTube Analytics API** (a segunda é para as estatísticas).
3. Em **Tela de consentimento OAuth**:
   - Tipo **Externo**, preencha o nome do app e o seu e-mail.
   - Em **Usuários de teste**, adicione o e-mail da conta dos canais.
   - Depois clique em **Publicar app** (status "Em produção"). Se ficar em "Teste", o token **expira a cada 7 dias** e o workflow para de funcionar. Não precisa da verificação do Google para uso próprio: na hora do login vai aparecer "app não verificado", e é só clicar em Avançado → continuar.
4. Em **Credenciais → Criar credenciais → ID do cliente OAuth**, escolha **App para computador** e baixe o JSON (renomeie para `client_secret.json`). **Não suba esse arquivo no GitHub.**

## 2. Gerar o token de cada canal (no seu computador)

```bash
pip install google-auth-oauthlib
python scripts/gerar_token.py client_secret.json
```

O navegador abre: entre com a conta e escolha o canal **What Happens Inside**. Na tela de permissões, **marque todas as caixas** (postar, ver os vídeos e ver o YouTube Analytics). Copie o *refresh token* que aparece. Para o Zoom Pixel e o Asked and Answered, rode de novo e escolha o canal certo.

> Tokens gerados antes de 18/12/2026 só têm permissão para postar. Para o workflow **Estatisticas YouTube** funcionar, gere de novo e troque o secret do canal.

## 3. Secrets no GitHub

No repositório: **Settings → Secrets and variables → Actions → New repository secret**

| Secret | Valor |
|---|---|
| `YT_CLIENT_ID` | o `client_id` do client_secret.json |
| `YT_CLIENT_SECRET` | o `client_secret` do client_secret.json |
| `YT_REFRESH_TOKEN_EN` | token do What Happens Inside |
| `YT_REFRESH_TOKEN_PT` | token do Zoom Pixel (opcional) |
| `YT_REFRESH_TOKEN_AA` | token do Asked and Answered (opcional) |

## 4. Postar um vídeo

O **canal é escolhido pela pasta**:

```
videos/
  what-happens-inside/        -> canal What Happens Inside (inglês)
    what-happens-when-you-sneeze/
      video.mp4
      capa.png               (opcional, até 2 MB)
      meta.json
  zoom-pixel/                 -> canal Zoom Pixel (português)
  asked-and-answered/         -> canal Asked and Answered (inglês, cortes de campanha)
    o-que-acontece-quando-voce-espirra/
      video.mp4
      capa.png
      meta.json
```

Em cada canal tem uma pasta `_exemplo` com um `meta.json` de modelo. Copie e ajuste:

- `title` e `description`: obrigatórios. O título pode ter até 100 caracteres.
- `tags`: lista de palavras-chave.
- `privacy`: `"public"`, `"unlisted"` ou `"private"`.
- `publish_at`: para agendar, ex.: `"2026-12-16T15:00:00-03:00"` (o vídeo fica privado até essa hora). Use `null` para postar na hora.

O idioma já vem certo: inglês no What Happens Inside e no Asked and Answered, português no Zoom Pixel. A categoria é Ciência e Tecnologia, menos no Asked and Answered, que usa Entretenimento (dá para trocar com `"category_id"` no meta.json).

Dê commit e push. O workflow roda sozinho (para publicar de novo um vídeo, apague o `uploaded.json` da pasta e dê push) e o link aparece no resumo da execução, na aba **Actions**, e no `uploaded.json` da pasta.

Também dá para rodar pelo botão **Actions → Postar no YouTube → Run workflow**, com a opção **"So testar"**, que mostra o que seria postado sem enviar nada.

Pastas que começam com `_` (como `_exemplo`) são ignoradas.

**Trocar só a capa:** em Actions → Postar no YouTube → Run workflow, coloque a pasta do vídeo e marque **"So trocar a capa"**. Para trocar a capa de um vídeo que não foi enviado pelo GitHub, informe também o **video_id**. Lembre que, em Shorts, a capa personalizada aparece na busca, nas hashtags e na página do canal, mas não no feed principal de Shorts.

## ⚠️ Auditoria da API (importante)

Enquanto o seu projeto do Google Cloud **não passar na auditoria do YouTube**, todo vídeo enviado pela API fica **travado como privado**, sem direito a recurso. Para pedir a auditoria, preencha o formulário **YouTube API Services – Audit and Quota Extension Form**: https://support.google.com/youtube/contact/yt_api_form

Até a aprovação sair, faça só um teste com um vídeo, para ver se tudo funciona, e continue postando pelo Zapier ou pelo app.

A verificação do canal por telefone (youtube.com/verify) é outra coisa: ela só libera a **capa personalizada**.

## Limites

- A cota grátis é de 10.000 unidades por dia, e cada upload gasta 1.600. Isso dá uns **6 vídeos por dia** no total.
- O GitHub não aceita arquivos acima de 100 MB. Os Shorts de 40s ficam bem abaixo disso.
