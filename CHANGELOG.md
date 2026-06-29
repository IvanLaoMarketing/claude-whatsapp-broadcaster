# Changelog - Ivan Lao WhatsApp Broadcaster

Tutte le modifiche rilevanti del plugin sono documentate qui.
Formato basato su Keep a Changelog. Versionamento semantico.

## [1.5.0] - 2026-06-29

Aggiornamento maggiore: doppio canale di invio (Cloud API + Marketing Messages
MM Lite), controlli di conformita' su testi e template, gate di conferma reale.

### Aggiunto
- Routing invio a doppio canale in `scripts/wab.py`:
  - Cloud API standard (`/messages`) e Marketing Messages MM Lite
    (`/marketing_messages`).
  - Scelta automatica per categoria template: i MARKETING vanno su MM Lite se il
    WABA e' idoneo, con fallback automatico a Cloud API; UTILITY e AUTHENTICATION
    restano sempre su Cloud API.
  - Nuovo flag `--mode auto|mmlite|cloud` per forzare il canale.
  - L'utente viene sempre informato della modalita' usata (riepilogo + log).
- Rilevamento idoneita' MM Lite via API (campo WABA
  `marketing_messages_lite_api_status`), senza bisogno di un invio di prova.
  Mostrato anche nel comando `limits`.
- Nuova colonna di log `modalita_invio` nell'Excel (MM_LITE / CLOUD_API).
- Modulo `scripts/policy.py` con due controlli:
  - `analyze_text`: conformita' del testo alle policy Meta (anti-spam, categorie
    vietate/regolate, MLM, urgenza, promesse, troppi link).
  - `lint_template`: regole di composizione template (placeholder non in
    apertura/chiusura, sequenzialita', limiti caratteri corpo/header/footer,
    footer senza variabili, max 2 bottoni URL, euristica "Leggi tutto" al 3o rigo).
- Nuovi sottocomandi:
  - `check-text` (analizza un testo o file vs policy Meta).
  - `template-lint` (controlla una definizione JSON o un template esistente).
- Gate di conferma reale nel comando `send`: senza `--yes` chiede conferma
  interattiva ("INVIA"); in esecuzione non interattiva si ferma e richiede `--yes`,
  in linea con la regola "nessun invio senza conferma".
- Controllo policy del testo integrato in `send` (blocco se categoria vietata,
  superabile con `--force` assumendo il rischio) e lint integrato in
  `template-create` (blocco se composizione non valida, superabile con `--force`).

### Corretto
- Bottoni URL dinamici: gestione automatica del parametro del bottone (errore
  Meta 131008 "Button at index N requires a parameter"). I bottoni URL con
  variabile non mappati esplicitamente vengono auto-completati con il numero
  destinatario; in alternativa si usa `button_url_params` nel mapping.

### Note
- I controlli di conformita' sono un aiuto, non sostituiscono la revisione
  ufficiale di Meta ne' una consulenza legale.
- Resta valido l'obbligo di consenso opt-in e conformita' GDPR / policy WhatsApp
  prima di ogni campagna.

## [1.4.0] - precedente
- Onboarding ambiente Claude Cowork (check sandbox + allowlist proxy) e fallback
  Make / n8n / Apps Script / locale / Postman.

## [1.3.2] - precedente
- Invio massivo via Cloud API standard, gestione multi-account WABA, validazione
  numeri E.164, deduplica, log per riga, invio a blocchi, controllo limiti e
  quality rating.
