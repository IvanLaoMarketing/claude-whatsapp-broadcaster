#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
policy.py - Ivan Lao WhatsApp Broadcaster
=========================================
Controlli di conformita' per:
  1) il TESTO dei messaggi rispetto alla WhatsApp Business Messaging Policy
     e alla Commerce Policy di Meta (anti-spam, categorie vietate, MLM, ecc.);
  2) la COMPOSIZIONE dei template rispetto alle regole di approvazione Meta
     (placeholder in apertura/chiusura, numero bottoni e link, limiti caratteri,
     euristica "leggi tutto" al terzo rigo).

    by Ivan Lao Marketing Automation - laoivan.com

NOTE IMPORTANTI
- Questi controlli sono un AIUTO alla conformita', non sostituiscono la
  revisione ufficiale di Meta ne' una consulenza legale. L'approvazione finale
  spetta a Meta. In caso di dubbio, l'utente decide e si assume il rischio.
- Le liste di parole sono euristiche e volutamente prudenti: segnalano, non
  bloccano in automatico. La decisione di inviare resta dell'utente.

Riferimenti (verificati 2026-06-29):
- WhatsApp Business Messaging Policy: https://whatsappbusiness.com/policy/
- Policy & spam enforcement:
  https://developers.facebook.com/documentation/business-messaging/whatsapp/policy-enforcement
- Template fundamentals / formatting:
  https://developers.facebook.com/documentation/business-messaging/whatsapp/templates/overview
"""

import re

# Soglie regole template (fonte: Meta template fundamentals + guideline BSP)
BODY_MAX_CHARS = 1024
HEADER_TEXT_MAX_CHARS = 60
FOOTER_MAX_CHARS = 60
HEADER_MAX_VARS = 1
BODY_MAX_VARS = 10          # limite prudenziale comune; alcuni BSP arrivano a 15
MAX_BUTTONS_TOTAL = 10
MAX_URL_BUTTONS = 2
MAX_PHONE_BUTTONS = 1
MAX_QUICK_REPLY = 10
READ_MORE_MIN_LINES = 3    # euristica "leggi tutto": il 1o paragrafo dovrebbe
                            # arrivare almeno al 3o rigo per invogliare l'espansione

PLACEHOLDER_RE = re.compile(r"\{\{\s*([A-Za-z0-9_]+)\s*\}\}")

# --- categorie di contenuto a rischio / vietate (euristica, IT + EN) ----------
# Vietate o fortemente regolate dalla Commerce/Messaging Policy di Meta.
PROHIBITED = {
    "armi": ["arma", "armi", "pistola", "munizioni", "weapon", "gun", "ammo", "firearm"],
    "droghe": ["droga", "droghe", "cannabis", "cocaina", "stupefacenti", "drug", "narcotic"],
    "alcol_tabacco": ["sigarette", "tabacco", "svapo", "e-cig", "vape", "cigarette", "tobacco"],
    "adulti": ["porno", "escort", "sesso a pagamento", "contenuti per adulti", "adult content"],
    "gambling": ["scommesse", "casino", "casino'", "slot", "betting", "gambling", "poker online"],
    "farmaci": ["farmaci senza ricetta", "viagra", "pillole dimagranti", "prescription drugs"],
    "crypto_schemi": ["investimento garantito", "raddoppia il tuo", "rendimento garantito",
                      "guadagno garantito", "guaranteed return", "double your money"],
    "mlm": ["network marketing", "guadagna da casa", "lavora da casa e guadagna",
            "schema piramidale", "downline", "reclutamento guadagni", "mlm",
            "diventa ricco", "get rich", "work from home and earn"],
}

# --- pattern tipici di spam / pratiche scoraggiate ----------------------------
SPAM_RULES = [
    ("eccesso_maiuscolo", re.compile(r"\b[A-ZÀ-Ý]{6,}\b"),
     "Parole tutte in MAIUSCOLO: percepite come urlo/spam.",
     "Usa la capitalizzazione normale, evidenzia con il grassetto *cosi*."),
    ("eccesso_punti", re.compile(r"[!?]{3,}"),
     "Troppi punti esclamativi/interrogativi consecutivi.",
     "Massimo uno per frase."),
    ("urgenza", re.compile(r"\b(agisci subito|solo per oggi|ultim[oae] (posti|ore)|affrettati|clicca subito|compra ora|act now|buy now|limited time)\b", re.I),
     "Linguaggio di urgenza aggressiva: tipico dello spam promozionale.",
     "Riformula in tono informativo e rispettoso."),
    ("promesse", re.compile(r"\b(100% gratis|gratis al 100%|soldi facili|guadagni facili|senza sforzo|risultati garantiti|free money|easy money)\b", re.I),
     "Promesse esagerate o irrealistiche.",
     "Sostituisci con benefici concreti e verificabili."),
    ("clickbait", re.compile(r"\b(clicca qui|click here|tap here|premi qui)\b", re.I),
     "Call-to-action generica da clickbait.",
     "Usa un bottone con etichetta chiara invece di 'clicca qui'."),
]

URL_RE = re.compile(r"https?://\S+", re.I)


def analyze_text(text):
    """Analizza il testo di un messaggio rispetto alle policy Meta.
    Ritorna dict {level, issues}. level in: ok | warn | block.
    issues = lista di {severity, rule, detail, suggestion}."""
    text = text or ""
    low = text.lower()
    issues = []

    for cat, words in PROHIBITED.items():
        hit = [w for w in words if w in low]
        if hit:
            issues.append({
                "severity": "block",
                "rule": "categoria_vietata:" + cat,
                "detail": "Possibile contenuto vietato/regolato (" + cat
                          + "): termini '" + "', '".join(hit) + "'.",
                "suggestion": "Verifica la Commerce Policy: questo contenuto puo' "
                              "portare a blocco del numero. Rimuovi o riformula.",
            })

    for name, rx, detail, sugg in SPAM_RULES:
        if rx.search(text):
            issues.append({"severity": "warn", "rule": "spam:" + name,
                           "detail": detail, "suggestion": sugg})

    n_links = len(URL_RE.findall(text))
    if n_links >= 3:
        issues.append({
            "severity": "warn", "rule": "spam:troppi_link",
            "detail": "Il testo contiene " + str(n_links) + " link.",
            "suggestion": "Riduci i link nel corpo: preferisci 1 link o un bottone URL.",
        })

    has_block = any(i["severity"] == "block" for i in issues)
    has_warn = any(i["severity"] == "warn" for i in issues)
    level = "block" if has_block else ("warn" if has_warn else "ok")
    return {"level": level, "issues": issues}


def _count_lines_first_paragraph(text, width=40):
    """Stima quante 'righe' occupa il primo paragrafo (fino alla prima riga
    vuota). Stima a ~width caratteri per riga sul client WhatsApp."""
    if not text:
        return 0
    first = re.split(r"\n\s*\n", text.strip(), maxsplit=1)[0]
    lines = 0
    for raw in first.split("\n"):
        seg = raw.strip()
        lines += max(1, -(-len(seg) // width))  # ceil division
    return lines


def lint_template(tpl):
    """Controlla la composizione di un template rispetto alle regole Meta.
    `tpl` accetta sia il formato 'parsed' (header/body_text/buttons...) sia un
    dict di definizione con 'components'. Ritorna {level, issues}."""
    issues = []

    header = None
    body_text = ""
    footer_text = ""
    buttons = []

    if "components" in tpl:  # definizione grezza per Meta
        for c in tpl.get("components", []):
            ctype = str(c.get("type", "")).upper()
            if ctype == "HEADER":
                header = {"format": str(c.get("format", "TEXT")).upper(),
                          "text": c.get("text", "") or ""}
            elif ctype == "BODY":
                body_text = c.get("text", "") or ""
            elif ctype == "FOOTER":
                footer_text = c.get("text", "") or ""
            elif ctype == "BUTTONS":
                for b in c.get("buttons", []):
                    buttons.append({"type": str(b.get("type", "")).upper(),
                                    "text": b.get("text", ""), "url": b.get("url", "")})
    else:  # formato parsed di wab.py
        header = tpl.get("header")
        body_text = tpl.get("body_text", "") or ""
        footer_text = tpl.get("footer_text", "") or ""
        buttons = tpl.get("buttons", []) or []

    def add(sev, rule, detail, sugg):
        issues.append({"severity": sev, "rule": rule, "detail": detail,
                       "suggestion": sugg})

    # --- BODY ---
    body_vars = PLACEHOLDER_RE.findall(body_text)
    stripped = body_text.strip()
    if stripped:
        if PLACEHOLDER_RE.match(stripped):
            add("block", "placeholder_apertura",
                "Il corpo NON puo' iniziare con un placeholder.",
                "Anteponi del testo fisso, es: 'Ciao {{1}}'.")
        if PLACEHOLDER_RE.search(stripped) and PLACEHOLDER_RE.search(stripped[::-1][:0] or "") is None:
            # controllo fine: ultimo token non-spazio e' un placeholder?
            if re.search(r"\{\{\s*[A-Za-z0-9_]+\s*\}\}\s*$", stripped):
                add("block", "placeholder_chiusura",
                    "Il corpo NON puo' terminare con un placeholder.",
                    "Aggiungi testo fisso dopo l'ultima variabile.")
    if len(body_text) > BODY_MAX_CHARS:
        add("block", "corpo_troppo_lungo",
            "Corpo di " + str(len(body_text)) + " caratteri (max "
            + str(BODY_MAX_CHARS) + ").",
            "Accorcia il testo sotto " + str(BODY_MAX_CHARS) + " caratteri.")
    # sequenzialita' placeholder numerici 1,2,3...
    nums = [int(p) for p in body_vars if str(p).isdigit()]
    if nums:
        expected = list(range(1, len(nums) + 1))
        if sorted(nums) != expected:
            add("block", "placeholder_non_sequenziali",
                "Placeholder numerici non sequenziali: " + str(nums) + ".",
                "Numera in ordine 1,2,3 senza salti ne' ripetizioni.")
    if len([p for p in body_vars]) > BODY_MAX_VARS:
        add("warn", "troppi_placeholder",
            "Il corpo ha " + str(len(body_vars)) + " variabili (consigliato <= "
            + str(BODY_MAX_VARS) + ").",
            "Riduci le variabili o allunga il testo fisso tra una e l'altra.")
    if re.search(r" {5,}", body_text) or "\t" in body_text:
        add("warn", "spazi_anomali",
            "Spazi multipli (5+) o tabulazioni nel corpo: Meta puo' rifiutare.",
            "Usa spazi singoli e niente tab.")

    # --- euristica leggi tutto ---
    fp_lines = _count_lines_first_paragraph(body_text)
    if stripped and fp_lines < READ_MORE_MIN_LINES:
        add("warn", "leggi_tutto",
            "Il primo paragrafo occupa ~" + str(fp_lines) + " righe: WhatsApp "
            "mostra 'Leggi tutto' intorno al 3o rigo, qui l'anteprima e' corta.",
            "Porta il primo paragrafo ad almeno 3 righe con un gancio che "
            "invogli ad espandere (domanda, beneficio, curiosita').")

    # --- HEADER ---
    if header:
        fmt = str(header.get("format", "TEXT")).upper()
        if fmt == "TEXT":
            htext = header.get("text", "") or ""
            if len(htext) > HEADER_TEXT_MAX_CHARS:
                add("block", "header_lungo",
                    "Intestazione testo di " + str(len(htext)) + " caratteri (max "
                    + str(HEADER_TEXT_MAX_CHARS) + ").",
                    "Accorcia l'intestazione.")
            if len(PLACEHOLDER_RE.findall(htext)) > HEADER_MAX_VARS:
                add("block", "header_troppe_var",
                    "L'intestazione puo' avere al massimo " + str(HEADER_MAX_VARS)
                    + " variabile.",
                    "Lascia una sola variabile nell'header.")

    # --- FOOTER ---
    if footer_text:
        if len(footer_text) > FOOTER_MAX_CHARS:
            add("block", "footer_lungo",
                "Footer di " + str(len(footer_text)) + " caratteri (max "
                + str(FOOTER_MAX_CHARS) + ").",
                "Accorcia il footer.")
        if PLACEHOLDER_RE.search(footer_text):
            add("block", "footer_variabile",
                "Il footer NON puo' contenere variabili.",
                "Rimuovi i placeholder dal footer.")

    # --- BUTTONS ---
    if buttons:
        n_url = sum(1 for b in buttons if b.get("type") == "URL")
        n_phone = sum(1 for b in buttons if b.get("type") in ("PHONE_NUMBER", "PHONE"))
        n_qr = sum(1 for b in buttons if b.get("type") == "QUICK_REPLY")
        if len(buttons) > MAX_BUTTONS_TOTAL:
            add("block", "troppi_bottoni",
                str(len(buttons)) + " bottoni (max " + str(MAX_BUTTONS_TOTAL) + ").",
                "Riduci il numero totale di bottoni.")
        if n_url > MAX_URL_BUTTONS:
            add("block", "troppi_link",
                str(n_url) + " bottoni URL (max " + str(MAX_URL_BUTTONS) + ").",
                "Non puoi mettere 3 link: tieni al massimo 2 bottoni URL.")
        if n_phone > MAX_PHONE_BUTTONS:
            add("block", "troppi_telefoni",
                str(n_phone) + " bottoni telefono (max " + str(MAX_PHONE_BUTTONS) + ").",
                "Tieni un solo bottone di chiamata.")
        if n_qr > MAX_QUICK_REPLY:
            add("block", "troppe_quick_reply",
                str(n_qr) + " quick reply (max " + str(MAX_QUICK_REPLY) + ").",
                "Riduci i bottoni di risposta rapida.")

    has_block = any(i["severity"] == "block" for i in issues)
    has_warn = any(i["severity"] == "warn" for i in issues)
    level = "block" if has_block else ("warn" if has_warn else "ok")
    return {"level": level, "issues": issues}


def format_report(result, titolo="Controllo conformita'"):
    """Rende leggibile un risultato di analyze_text / lint_template."""
    lines = ["  " + titolo + ": " + result["level"].upper()]
    if not result["issues"]:
        lines.append("    nessun problema rilevato.")
        return "\n".join(lines)
    for i in result["issues"]:
        mark = "[BLOCCO]" if i["severity"] == "block" else "[avviso]"
        lines.append("    " + mark + " " + i["rule"])
        lines.append("        " + i["detail"])
        lines.append("        -> " + i["suggestion"])
    return "\n".join(lines)
