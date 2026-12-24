"""The protection is part of this browser, so its pages say SYBA and never Shield, extension or Chrome
(Henry 2026-12-24: "Keep protection and remove extension branding"). The Chrome Web Store build keeps its own texts.

`rename` changes the texts a person can read; `left` lists any it missed, and bundle.py stops on those.
"""
import json
import re

FILES = ("background/background.js", "blocked/blocked.html", "blocked/blocked.js", "content/content.js", "lib/api.js",
         "lib/i18n.js",
         "lib/on-device.js", "offscreen/on-device.html", "offscreen/on-device.js", "options/options.html", "options/options.js",
         "sidepanel/sidepanel.html", "sidepanel/sidepanel.js", "sidepanel/guard.js", "sidepanel/panel-access.js",
         "welcome/welcome.html", "welcome/welcome.js", "welcome/walkthrough.js")

# In order: a longer text comes before a shorter one that is part of it.
TEXTS = (
    ("SYBA Shield Browser Extension", "SYBA Browser"),
    # English
    ("PIN THE EXTENSION", "SYBA IS IN YOUR TOOLBAR"),
    ("Click the puzzle icon in your toolbar, then the pin next to SYBA Shield. The teal shield should stay visible.",
     "Click the SYBA icon in your toolbar to open this panel."),
    ("Click the shield to see why", "Click the SYBA icon to see why"),
    ("Tap the shield to review", "Click the SYBA icon to review"),
    ("SYBA Shield — click to start (1 permission prompt, all 4 grants)", "SYBA: click to start"),
    ("Read the extension privacy policy", "Read the privacy policy"),
    ("Every request the extension can make", "Every request SYBA's protection can make"),
    ("the extension downloads", "SYBA downloads"),
    ("with the extension version", "with the version number"),
    ("includes this extension", "includes this protection"),
    ("that includes the extension", "that includes this protection"),
    ("connects this extension to", "connects this browser to"),
    ("Sign out (extension only)", "Sign out of the protection"),
    ("Signed out of extension.", "Signed out."),
    ("in <code>chrome.storage</code>, never", "in this browser, never"),
    ("Connect to extension", "Connect this browser"),
    ("extension token", "sign-in token"),
    ("Chrome does not let extensions", "The browser does not let SYBA"),
    ("Chrome does not let SYBA", "The browser does not let SYBA"),
    ("Chrome keeps every extension out of it, SYBA included.", "The store does not let SYBA check its pages."),
    ("one of Chrome\\'s own pages", "one of the browser\\'s own pages"),
    ("belongs to another extension", "belongs to something you added to the browser"),
    ("Chrome keeps extensions out of local files unless you allow it on the Extensions page.",
     "The browser keeps SYBA out of local files."),
    ("choose \"Allow\" in the Chrome prompt", "choose \"Allow\" in the prompt"),
    ("A Chrome notification", "A notification"),
    ("One Chrome prompt.", "One question."),
    ("Waiting for Chrome", "Waiting for your answer"),
    ("in Chrome settings", "in the settings"),
    ("Chrome permissions changed", "The permissions changed"),
    ("Asking Chrome...", "Asking..."),
    ("ask Chrome for", "ask the browser for"),
    ("Chrome's sandbox", "the browser's sandbox"),
    ("Run Chrome's", "Run the browser's"),
    ("Chrome’s prompt", "The prompt"),
    # Dutch
    ("Klik op het puzzelicoon in uw werkbalk en daarna op de speld naast SYBA Shield. Het schild blijft dan zichtbaar.",
     "Klik op het SYBA-icoon in uw werkbalk om dit paneel te openen."),
    ("ZET DE EXTENSIE VAST", "SYBA STAAT IN UW WERKBALK"),
    ("Lees het privacybeleid van de extensie", "Lees het privacybeleid"),
    ("Elk verzoek dat de extensie kan doen", "Elk verzoek dat de bescherming van SYBA kan doen"),
    ("downloadt de extensie een", "downloadt SYBA een"),
    ("met de extensieversie", "met het versienummer"),
    ("deze extensie bevat", "deze bescherming bevat"),
    ("dat de extensie bevat", "dat deze bescherming bevat"),
    ("Ik vraag Chrome om", "Ik vraag de browser om"),
    ("Eén vraag van Chrome.", "Eén vraag."),
    ("Een melding van Chrome wanneer", "Een melding wanneer"),
    ("Wachten op Chrome", "Wachten op uw antwoord"),
    ("De rechten in Chrome zijn", "De rechten zijn"),
    ("Chrome heeft daar nog geen", "De browser heeft daar nog geen"),
    ("in de Chrome-instellingen", "in de instellingen"),
    ("Chrome laat extensies die niet lezen", "De browser laat SYBA die niet lezen"),
    ("Chrome laat extensies", "De browser laat SYBA"),
    ("Chrome laat SYBA", "De browser laat SYBA"),
    ("Chrome houdt elke extensie hierbuiten, ook SYBA.", "De winkel laat SYBA zijn pagina's niet controleren."),
    ("een pagina van Chrome zelf", "een pagina van de browser zelf"),
    ("hoort bij een andere extensie", "hoort bij iets dat u aan de browser hebt toegevoegd"),
    ("Chrome houdt extensies weg van lokale bestanden, tenzij u dat toestaat op de pagina Extensies.",
     "De browser houdt SYBA weg van lokale bestanden."),
    ("Chrome gaf geen", "De browser gaf geen"),
    ("Chrome toont", "De browser toont"),
    ("Chrome blokkeert", "De browser blokkeert"),
    # French
    ("ÉPINGLEZ L\\'EXTENSION", "SYBA EST DANS VOTRE BARRE D\\'OUTILS"),
    ("Cliquez sur l\\'icône puzzle de votre barre d\\'outils, puis sur l\\'épingle à côté de SYBA Shield. Le bouclier reste visible.",
     "Cliquez sur l\\'icône SYBA de votre barre d\\'outils pour ouvrir ce panneau."),
    ("Je demanderai à Chrome", "Je demanderai au navigateur"),
    ("Une seule demande de Chrome.", "Une seule demande."),
    ("Une notification Chrome quand", "Une notification quand"),
    ("En attente de Chrome", "En attente de votre réponse"),
    ("Les autorisations Chrome ont", "Les autorisations ont"),
    ("dans les paramètres de Chrome", "dans les paramètres"),
    ("Chrome ne laisse pas les extensions", "Le navigateur ne laisse pas SYBA"),
    ("Chrome ne laisse pas SYBA", "Le navigateur ne laisse pas SYBA"),
    ("Chrome en tient toutes les extensions à l\\'écart, SYBA compris.", "La boutique ne laisse pas SYBA vérifier ses pages."),
    ("une page de Chrome lui-même", "une page du navigateur lui-même"),
    ("appartient à une autre extension", "appartient à un module que vous avez ajouté au navigateur"),
    ("Chrome tient les extensions à l\\'écart des fichiers locaux, sauf si vous l\\'autorisez sur la page Extensions.",
     "Le navigateur tient SYBA à l\\'écart des fichiers locaux."),
    ("Chrome n\\'a pas", "Le navigateur n\\'a pas"),
    ("Chrome ne les a pas", "Le navigateur ne les a pas"),
    ("Chrome affiche", "Le navigateur affiche"),
    ("Chrome bloque", "Le navigateur bloque"),
    ("la politique de confidentialité de l\\'extension", "la politique de confidentialité"),
    ("Chaque requête que l\\'extension peut faire", "Chaque requête que la protection SYBA peut faire"),
    ("l'extension télécharge", "SYBA télécharge"),
    ("avec la version de l\\'extension", "avec le numéro de version"),
    ("inclut cette extension", "inclut cette protection"),
    ("qui inclut l\\'extension", "qui inclut cette protection"),
    # What is left of the names
    ("SYBA SHIELD", "SYBA"),
    ("SYBA Shield — ", "SYBA: "),
    ("SYBA Shield", "SYBA"),
    ("Chrome has not granted", "The browser has not granted"),
    ("Chrome did not grant", "The browser did not grant"),
    ("Chrome shows PDFs", "The browser shows PDFs"),
    ("Chrome blocks screenshots", "The browser blocks screenshots"),
    ("Chrome asks you once", "The browser asks you once"),
    ("Chrome is already asking", "The browser is already asking"),
    ("Chrome blocked the grant", "The browser blocked the grant"),
)
STORE = "Chrome Web Store"  # the name of a website people visit, which stays
CODE = re.compile(r"chrome-extension:|/api/extension|/privacy/extension|from=extension|source: 'extension'|chrome\.(?:runtime|storage)")
NAMES = re.compile(r"\bshield\b|\bextensi(?:on|e)\w*|\bChrome\b", re.I)


def readable(name, text):
    """The texts of a file a person can read: words between tags, labels, and strings that are more than an identifier."""
    if name.endswith(".html"):
        text = re.sub(r"<!--.*?-->|<script.*?</script>|<style.*?</style>", "", text, flags=re.S)
        found = re.findall(r">([^<]+)<", text) + re.findall(r'(?:alt|title|aria-label|placeholder)="([^"]+)"', text)
        return [" ".join(each.split()) for each in found]
    text = re.sub(r"/\*.*?\*/", "", text, flags=re.S)
    text = re.sub(r"(?m)(^|\s)//.*$", "", text)
    strings = re.findall(r"'((?:[^'\\\n]|\\.)*)'|\"((?:[^\"\\\n]|\\.)*)\"|`((?:[^`\\]|\\.)*)`", text)
    found = (" ".join(re.sub(r"\$\{[^}]*\}", "", "".join(each)).split()) for each in strings)
    return [each for each in found if " " in each or each[:1].isupper()]


def rename(target):
    for name in FILES:
        path = target / name
        text = path.read_text(encoding="utf-8").replace(STORE, "\0")
        for old, new in TEXTS:
            # A new text with an apostrophe would end a string that is written in apostrophes.
            if "'" in new and "\\'" not in new and name.endswith(".js"):
                text = re.sub(re.escape(old), lambda found: new.replace("'", "’"), text)
            else:
                text = text.replace(old, new)
        path.write_text(text.replace("\0", STORE), encoding="utf-8")
    for path in sorted((target / "_locales").glob("*/messages.json")):
        messages = json.loads(path.read_text(encoding="utf-8"))
        for entry in messages.values():
            entry.pop("description", None)
            entry["message"] = entry["message"].replace("SYBA Shield", "SYBA").replace("Chrome", "the browser")
        path.write_text(json.dumps(messages, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def left(target):
    """Every readable text that still carries one of the names."""
    missed = []
    for path in sorted(target.rglob("*")):
        name = path.relative_to(target).as_posix()
        if path.suffix not in (".html", ".js") or name == "lib/email-signals.js":  # matches words in other people's mail
            continue
        for text in readable(name, path.read_text(encoding="utf-8")):
            if NAMES.search(text.replace(STORE, "")) and not CODE.search(text):
                missed.append(f"{name}: {text[:160]}")
    return missed
