"""Veille : nouvelles de chaque action, et comment des sources de camps différents racontent un même sujet.

Rien ici n'entre dans les calculs. Les titres sont lus chaque jour ; les analyses de dessous.json sont écrites à la main et datées."""
import csv, html, json, os, re, subprocess, time, unicodedata
from concurrent.futures import ThreadPoolExecutor
from datetime import date, datetime, timedelta, timezone
from email.utils import parsedate_to_datetime
from pathlib import Path
import xml.etree.ElementTree as ET

ICI = Path(__file__).parent
CACHE, JOURNAL = ICI / "donnees" / "veille.json", ICI / "donnees" / "veille.csv"
CAMPS = {"etat": "Médias d'État russes et chinois", "public": "Médias financés par d'autres États", "prive": "Presse privée", "enquete": "Enquête et presse indépendante", "analyse": "Chercheurs et revues"}
# nom : (camp, qui est derrière, langue, adresse)
SOURCES = {
    "TASS": ("etat", "État russe", "en", "https://tass.com/rss/v2.xml"),
    "CGTN": ("etat", "État chinois", "en", "https://www.cgtn.com/subscribe/rss/section/world.xml"),
    "Global Times": ("etat", "Parti communiste chinois", "en", "https://www.globaltimes.cn/rss/outbrain.xml"),
    "BBC": ("public", "Royaume-Uni", "en", "https://feeds.bbci.co.uk/news/world/rss.xml"),
    "BBC éco": ("public", "Royaume-Uni", "en", "https://feeds.bbci.co.uk/news/business/rss.xml"),
    "BBC tech": ("public", "Royaume-Uni", "en", "https://feeds.bbci.co.uk/news/technology/rss.xml"),
    "France 24": ("public", "France", "fr", "https://www.france24.com/fr/rss"),
    "DW": ("public", "Allemagne", "en", "https://rss.dw.com/rdf/rss-en-all"),
    "Al Jazeera": ("public", "Qatar", "en", "https://www.aljazeera.com/xml/rss/all.xml"),
    "Focus Taiwan": ("public", "Taïwan", "en", "https://feeds.feedburner.com/rsscna/engnews"),
    "Le Monde": ("prive", "France", "fr", "https://www.lemonde.fr/international/rss_full.xml"),
    "Le Monde éco": ("prive", "France", "fr", "https://www.lemonde.fr/economie/rss_full.xml"),
    "Le Monde IA": ("prive", "France", "fr", "https://www.lemonde.fr/intelligence-artificielle/rss_full.xml"),
    "CNBC tech": ("prive", "États-Unis", "en", "https://search.cnbc.com/rs/search/combinedcms/view.xml?partnerId=wrss01&id=19854910"),
    "SCMP": ("prive", "Hong Kong, groupe Alibaba", "en", "https://www.scmp.com/rss/91/feed"),
    "The Hindu": ("prive", "Inde", "en", "https://www.thehindu.com/news/international/feeder/default.rss"),
    "Mediapart": ("enquete", "abonnés, France", "fr", "https://www.mediapart.fr/articles/feed"),
    "ProPublica": ("enquete", "dons, États-Unis", "en", "https://www.propublica.org/feeds/propublica/main"),
    "The Intercept": ("enquete", "dons, États-Unis", "en", "https://theintercept.com/feed/?rss"),
    "Bellingcat": ("enquete", "dons, Pays-Bas", "en", "https://www.bellingcat.com/feed/"),
    "ICIJ": ("enquete", "dons, consortium", "en", "https://www.icij.org/feed/"),
    "OCCRP": ("enquete", "dons, consortium", "en", "https://www.occrp.org/en/feed"),
    "Meduza": ("enquete", "russe, en exil", "en", "https://meduza.io/rss/en/all"),
    "404 Media": ("enquete", "abonnés, États-Unis", "en", "https://www.404media.co/rss/"),
    "Rest of World": ("enquete", "fondation, États-Unis", "en", "https://restofworld.org/feed/latest/"),
    "Le Monde diplomatique": ("analyse", "France", "fr", "https://www.monde-diplomatique.fr/rss/"),
    "Le Grand Continent": ("analyse", "France", "fr", "https://legrandcontinent.eu/fr/feed/"),
    "The Conversation": ("analyse", "universitaires", "fr", "https://theconversation.com/fr/articles.atom"),
    "IRIS": ("analyse", "institut français", "fr", "https://www.iris-france.org/feed/"),
    "Crisis Group": ("analyse", "ONG de prévention des conflits", "en", "https://www.crisisgroup.org/rss.xml"),
    "Responsible Statecraft": ("analyse", "institut Quincy, contre les interventions", "en", "https://responsiblestatecraft.org/feeds/feed.rss"),
    "VoxEU": ("analyse", "économistes", "en", "https://cepr.org/rss/vox-content"),
    "Orient XXI": ("analyse", "France", "fr", "https://orientxxi.info/?page=backend&lang=fr"),
    "Alternatives économiques": ("analyse", "coopérative française", "fr", "https://www.alternatives-economiques.fr/rss.xml"),
}
THEMES = {  # AI et IA en majuscules seulement : « j'ai » n'est pas l'intelligence artificielle
    "ia": ("L'intelligence artificielle", r"\b(AI|IA)\b|(?i:artificial intelligence|intelligence artificielle|\bnvidia\b|\bopenai\b|\banthropic\b|\bdeepseek\b|\bchatgpt\b|data cent(er|re)s?\b)"),
    "puces": ("La guerre des puces", r"(?i:\b(micro)?chips?\b|semiconduct|semi-conducteur|\bpuces\b|\btsmc\b|\basml\b|export control)"),
    "petrole": ("Ormuz et le pétrole", r"(?i:h?ormuz|\biran|\boil\b|p[ée]trol|\bopec\b|\bopep\b|\btankers?\b|\bbrent\b|\bcrude\b)"),
    "cuba": ("La frappe sur Cuba", r"(?i:\bcuba|havan)"),
    "taux": ("La Fed et les taux", r"\bFed\b|\b(BCE|ECB)\b|(?i:federal reserve|interest rates?|taux d.int[ée]r[eê]t|inflation|central bank|banque centrale)"),
    "taiwan": ("Taïwan", r"(?i:ta[iï]wan|taipei)"),
}
ALIAS = {"TSM": ["Taiwan Semiconductor", "Taiwan Semi"], "GOOGL": ["Google"], "MC.PA": ["Louis Vuitton"], "XOM": ["Exxon"], "JPM": ["JPMorgan", "JP Morgan"], "NVO": ["Novo Nordisk"], "OR.PA": ["L'Oreal"], "NESN.SW": ["Nestle"], "AMD": ["AMD"], "GE": ["GE Aerospace"]}
AMBIGUS = {"Visa", "Orange", "Shell", "Target", "Linde", "Total", "Apple", "Amazon"}        # dans la presse générale, ces mots ont un autre sens
PUB = re.compile(r"should you buy|stocks? (to|that|you|i'?d|could)|here'?s (how|why|what)|millionaire|history says|set-it|market (forecast|size|report|analysis|to reach|outlook)|global forecast|profiling|transactions? in own|shareholding|transactions disclosure|"
                 r"better (value|buy)|undervalued|dividend (income|stock)|\bbuy now\b|magnificent|no.brainer|price target|upgraded to|right now\?|wall street bulls|smartest|fair value|same thing every|statistical case|hottest stock|zacks|trending stock|need to know|should know|strategic business report|dividend dollars|how to play|buy the dip|\ba buy\b|bargain|^prediction|\bpicks\b|fresh attention|is it a b|market gains|broader market|market upswing|\bportfolio\b|etfs? (for|worth)|(sell|buy) (over|before)|monthly statement|voting rights|research report", re.I)


def curl(url):
    """Plusieurs sites refusent les visiteurs sans nom de navigateur."""
    for i in range(2):
        r = subprocess.run(["/usr/bin/curl", "-sSL", "--compressed", "--max-time", "12", "--proto-redir", "=https", "-A", "Mozilla/5.0", url], capture_output=True)
        if r.returncode == 0 and r.stdout.strip(): return r.stdout
        time.sleep(1 + i)
    raise RuntimeError("pas de réponse")


def lire_flux(nom, brut, maintenant, jours=7):
    """RSS, RDF et Atom. Sans entités déclarées, liens web seulement."""
    if b"<!ENTITY" in brut: raise ValueError("flux refusé")
    out = []
    for it in ET.fromstring(brut.strip()).iter():
        if it.tag.split("}")[-1] not in ("item", "entry"): continue
        v = {}
        for x in it:
            k = x.tag.split("}")[-1]; t = "".join(x.itertext()).strip() or (x.get("href") or "" if x.get("rel", "alternate") == "alternate" else "")
            if t: v.setdefault(k, t)
        titre = re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", html.unescape(v.get("title", "")))).strip(); titre = re.sub(r"\s+", " ", re.sub(r"\s*[—–]\s+", " : ", "".join(c for c in titre if unicodedata.category(c) not in ("So", "Sk", "Cf", "Cs")))).strip(" :→←➡"); lien = v.get("link", "").strip(); d = v.get("pubDate") or v.get("published") or v.get("date") or v.get("updated")
        if not titre or not re.match(r"https?://\S+$", lien) or not d: continue
        try: d = parsedate_to_datetime(d)
        except (TypeError, ValueError):
            try: d = datetime.fromisoformat(d.replace("Z", "+00:00"))
            except ValueError: continue
        if not d.tzinfo: d = d.replace(tzinfo=timezone.utc)
        if maintenant - timedelta(days=jours) <= d <= maintenant + timedelta(days=1): out.append({"source": nom, "titre": titre[:220], "lien": lien, "date": d.astimezone(timezone.utc).isoformat()})
    return out


def uniques(L):
    vus, out = set(), []
    for a in sorted(L, key=lambda a: a["date"], reverse=True):
        k = a["titre"].lower()
        if k not in vus: vus.add(k); out.append(a)
    return out


def croiser(articles):
    """Pour chaque sujet : combien de titres par camp, les plus récents (une source ne parle qu'une fois par camp), et les camps muets."""
    out = {}
    for k, (nom, motif) in THEMES.items():
        r = re.compile(motif); L = [a for a in articles if r.search(a["titre"])]; camps = []
        for c, n in CAMPS.items():
            M = [a for a in L if SOURCES[a["source"]][0] == c]; vus, T = set(), []
            for a in M:
                s = a["source"].split()[0] if a["source"] not in ("Le Monde diplomatique", "Le Grand Continent") else a["source"]
                if s not in vus: vus.add(s); T.append(a)
            camps.append({"cle": c, "nom": n, "n": len(M), "titres": T[:3]})
        out[k] = {"nom": nom, "n": len(L), "camps": camps}
    return out


def noms(f):
    m = re.match(r"^(.*?)(?:\s*\((.*)\))?$", f["nom"]); return [x for x in (m[1], m[2], *ALIAS.get(f["t"], [])) if x]


def parle_de(f, titre, presse=False):
    t = titre.replace("’", "'")
    return any(re.search(rf"(?<![\w-]){re.escape(n)}(?![\w-])", t) for n in noms(f) if not (presse and n in AMBIGUS))


def nouvelles(f, flux, presse):
    """Titres qui nomment l'entreprise, sans les articles qui poussent à acheter."""
    bons = [a for a in flux if parle_de(f, a["titre"])]; nets = [a for a in bons if not PUB.search(a["titre"])]
    L = uniques(nets + [a for a in presse if parle_de(f, a["titre"], True)])
    return {"n": len(L), "ecartes": len(bons) - len(nets), "titres": L[:4]}


def consigner(r, jour):
    """Une ligne par jour et par sujet : de quoi tester un jour si l'agitation de la presse aide à prévoir celle des cours."""
    L = {}
    if JOURNAL.exists():
        with JOURNAL.open() as f: L = {(l["date"], l["sujet"]): l for l in csv.DictReader(f)}
    for k, v in [*r["themes"].items(), *r["actions"].items()]: L[(jour, k)] = {"date": jour, "sujet": k, "titres": v["n"]}
    with JOURNAL.open("w", newline="") as f:
        w = csv.DictWriter(f, ["date", "sujet", "titres"], lineterminator="\n"); w.writeheader(); w.writerows(L.values())


def lire(fiches, age_max_h=1):
    if CACHE.exists() and time.time() - CACHE.stat().st_mtime < age_max_h * 3600: return json.loads(CACHE.read_text())
    now, muets = datetime.now(timezone.utc), []
    def un(nom, url, jours=7):
        try: return lire_flux(nom, curl(url), now, jours)
        except Exception: muets.append(nom); return []
    with ThreadPoolExecutor(12) as ex: P = uniques(sum(ex.map(lambda s: un(s, SOURCES[s][3]), SOURCES), []))
    sources_muettes = list(muets)
    with ThreadPoolExecutor(6) as ex: Y = list(ex.map(lambda f: un("Yahoo Finance", f"https://feeds.finance.yahoo.com/rss/2.0/headline?s={f['t']}&region=US&lang=en-US", 10), fiches))
    r = {"quand": now.astimezone().strftime("%d/%m/%Y à %H h %M"), "n": len(P), "sources": len(SOURCES), "muettes": sources_muettes, "themes": croiser(P), "actions": {f["t"]: nouvelles(f, y, P) for f, y in zip(fiches, Y)},
         "alertes": [f"Presse : {len(sources_muettes)} sources sur {len(SOURCES)} n'ont pas répondu"] if len(sources_muettes) > len(SOURCES) / 3 else []}
    if P:
        CACHE.parent.mkdir(exist_ok=True); CACHE.write_text(json.dumps(r, ensure_ascii=False, indent=1))
        if os.environ.get("GITHUB_ACTIONS") == "true": consigner(r, now.date().isoformat())
    return r


def dessous(aujourdhui=None):
    """Analyses écrites, avec leur âge : au-delà de deux semaines, la page prévient."""
    D = json.loads((ICI / "dessous.json").read_text())
    for d in D.values(): d["age"] = ((aujourdhui or date.today()) - date.fromisoformat(d["date"])).days
    return D


if __name__ == "__main__":
    import actions
    r = lire(actions.fiches(), 0); print(r["quand"], r["n"], "titres, muettes :", r["muettes"])
    for k, t in r["themes"].items():
        print("##", t["nom"], t["n"])
        for c in t["camps"]: print("  ", c["cle"], c["n"], [f'{a["source"]}: {a["titre"][:80]}' for a in c["titres"]])
    for t, a in r["actions"].items(): print(t, a["n"], a["ecartes"], [f'{x["source"]}: {x["titre"][:75]}' for x in a["titres"][:2]])
