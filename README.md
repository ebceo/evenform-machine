# Evenform content machine

Sistema gratuito che crea, fa approvare e pubblica i contenuti di @even.form.
Gira da solo su GitHub Actions (anche a PC spento), senza Claude a pagamento.

## Cosa succede ogni giorno (orari italiani, inverno)
- **08:00 – prepare**: prende i prossimi post dalla coda (`content/queue`), li disegna (caroselli + Reel con voce),
  li fa votare da Gemini e te li manda su Telegram con ✅ / ❌. Se la coda scende sotto 10 post, ne scrive di nuovi con Gemini.
- **ogni 15 min – sync**: legge i tuoi ✅/❌ e i messaggi di feedback.
- **15:00 – publish**: pubblica il post approvato più vecchio su Instagram e ti manda il link.
- **23:30 – stats**: salva views, salvataggi, condivisioni in `state/stats.csv` e ti manda il report.
  Il generatore usa questi dati per rifare i formati che funzionano.

## Telegram
- ✅ Approva / ❌ Scarta sotto ogni post. Dopo uno ❌ puoi scrivere il motivo: viene usato per i post successivi.
- `/status` → quanti post in attesa, approvati, pubblicati.
- **Video già pronto (vidIQ o altro)**: manda al bot il link `.mp4` e sotto la caption (oppure il file video fino a 20 MB con la caption). Al giro di sync successivo (ogni 15 min) il bot te lo rimanda con ✅ / ❌; dopo ✅ esce all'orario di pubblicazione. Senza caption usa quella standard con RESET.

## Comandi a mano
GitHub → tab **Actions** → scegli il workflow → **Run workflow**:
- `check`: controlla che Telegram, Gemini e Instagram funzionino.
- `voices`: ti manda su Telegram i campioni delle voci per i Reel.
- `prepare` / `publish`: forza un giro subito.

## Cambiare cose
- Orari: `.github/workflows/publish.yml` (cron in UTC: 14:00 UTC = 15:00 in Italia d'inverno).
- Post al giorno, voce, soglie: `config.json`.
- Regole dei contenuti: `engine/rules.md` e `engine/reel_rules.md`.
- Aggiungere post scritti a mano: un nuovo file JSON in `content/queue/` con lo stesso formato degli altri.

## Segreti (Settings → Secrets → Actions)
`IG_ACCESS_TOKEN`, `TELEGRAM_BOT_TOKEN`, `GEMINI_API_KEY`
