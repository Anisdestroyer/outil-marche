"""Lecture de l'actualité : probabilités des grands événements et titres de presse liés.

Les probabilités viennent de marchés de prévision, lus sans compte et sans jamais parier :
Kalshi (argent réel) et Manifold (monnaie fictive). L'outil ne les invente pas."""
import csv, html, json, os, re, subprocess, time, urllib.parse as U
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone
from email.utils import parsedate_to_datetime
from pathlib import Path
import xml.etree.ElementTree as ET

ICI = Path(__file__).parent
CACHE = ICI / "donnees" / "actualite.json"
JOURNAL = ICI / "donnees" / "probabilites.csv"
K = "https://api.elections.kalshi.com/trade-api/v2"
MF = "https://api.manifold.markets/v0"
FLUX = {"Le Monde": "https://www.lemonde.fr/international/rss_full.xml", "Le Monde éco": "https://www.lemonde.fr/economie/rss_full.xml",
        "France 24": "https://www.france24.com/fr/rss", "BBC": "https://feeds.bbci.co.uk/news/world/rss.xml",
        "BBC éco": "https://feeds.bbci.co.uk/news/business/rss.xml", "Al Jazeera": "https://www.aljazeera.com/xml/rss/all.xml",
        "Fed": "https://www.federalreserve.gov/feeds/press_monetary.xml"}

# Guerres : (nom, recherche Manifold, la question doit contenir, ne doit pas contenir, mots dans la presse, canal vers les marchés)
GUERRES = [
    ("Invasion de Taïwan par la Chine", "China full-scale invasion of Taiwan", r"^Will China .*(invasion of|invade) Taiwan (before|by)", r"kinmen|if ",
     r"ta[iï]wan", "Puces électroniques (TSMC) et commerce mondial : le choc le plus lourd pour les actions."),
    ("Attaque russe contre un pays de l'OTAN", "Russia invade NATO country", r"^Will Russia (invade|launch a military invasion of) a NATO country", r"^if|conditional",
     r"\b(otan|nato)\b|pays baltes|baltic|estoni|lituani|lithuania|letton|latvia|polo(gne|and)", "Énergie et actions européennes en première ligne."),
    ("Guerre entre grandes puissances", "serious war major military powers", r"^Will a serious war break out between two of the major", r"^if",
     r"world war|guerre mondiale|troisième guerre|nuclear war|guerre nucléaire", "Aucun précédent moderne pour chiffrer l'effet."),
    ("Conflit armé États-Unis – Chine", "armed conflict between China and the US", r"armed conflict between (China and the US|the US and China)", r"^if|conditional",
     r"(chin|p[ée]kin|beijing).*(armée|milita|navy|marine)|south china sea|mer de chine", "Technologie, commerce et chaînes d'approvisionnement."),
    ("Conflit militaire États-Unis – Cuba", "Military conflict US and Cuba", r"military conflict between the US and Cuba", r"^if",
     r"\bcuba|havan", "Effet direct limité sur les marchés mondiaux."),
    ("Arme nucléaire utilisée dans un conflit", "nuclear weapon used militarily", r"nuclear weapon (be )?used (militarily|offensively)", r"^if|iran|condition",
     r"nucl[ée]aire|nuclear", "Aucun précédent moderne pour chiffrer l'effet."),
    ("L'Iran se dote de l'arme nucléaire", "Iran nuclear weapon by the end of 2030", r"^Will Iran (have|acquire) a nuclear weapon by", r"condition|2026",
     r"iran|téhéran|tehran", "Pétrole, puis inflation, puis taux d'intérêt."),
]
IA = [
    ("Éclatement de la bulle de l'IA", "AI bubble pop", r"^Will the AI bubble (pop|burst) before 20\d\d", r"^if|conditional", r"\bbulle\b|\bbubble\b", "Puces, centres de données et grandes valeurs technologiques : les plus lourdes des indices."),
    ("Crise financière causée par l'IA", "AI crash", r"^Will AI cause a financial crash", r"^if|conditional", r"\bbulle\b|\bbubble\b", "Toutes les actions, par la dette qui finance les centres de données."),
]
# Kalshi : (série, nom, rubrique, forme, mots dans la presse, canal). « liste » = candidats, « date » = « avant telle date »
KALSHI = [
    ("KXFRENCHPRES", "Présidentielle française 2027", "election", "liste", r"présidentielle (française|de 2027)|\b(le pen|bardella|lisnard|m[ée]lenchon)\b|french (presidential|election)|élysée",
     "Dette française (OAT), banques et actions françaises."),
    ("KXPRESPERSON", "Présidentielle américaine 2028", "election", "liste", r"\b(2028|vance|ossoff|newsom|rubio)\b", "Impôts, droits de douane, dépenses publiques."),
    ("KXUKPARTY", "Prochaines élections britanniques", "election", "liste", r"\b(labour|reform uk|farage|downing street|tories|conservative party)\b", "Livre sterling et dette britannique."),
    ("KXSPANISHPM", "Premier ministre espagnol après les prochaines élections", "election", "liste", r"feij[oó]|s[aá]nchez|espagn|spain|spanish", "Effet surtout national."),
    ("KXIMPEACH", "Destitution de Trump votée par la Chambre", "politique", "date", r"impeach|destitution", "Volatilité à court terme."),
    ("KXGREENTERRITORY", "Prise de contrôle d'une partie du Groenland par les États-Unis", "politique", "date", r"gr[oe]+nland", "Unité de l'OTAN, défense européenne."),
    ("KXHORMUZNORM", "Retour à la normale du trafic à Ormuz", "conflit", "date", r"ormuz|hormuz", "Pétrole et gaz : un retour à la normale ferait plutôt baisser les prix."),
    ("KXUSAIRANAGREEMENT", "Accord nucléaire États-Unis – Iran", "conflit", "date", r"iran|téhéran|tehran", "Un accord ferait plutôt baisser le pétrole."),
    ("KXFEDDECISION", "Prochaine décision de la Fed", "eco", "liste", r"\bfed\b|federal reserve|warsh|interest rate|taux d.int[ée]r[eê]t", "Taux plus haut = pression sur les actions, surtout technologiques."),
    ("KXRECSSNBER", "Récession aux États-Unis", "eco", "date", r"r[ée]cession|\bgdp\b|\bpib\b|chômage|unemployment", "Le facteur économique le plus lié aux grandes baisses."),
]
TRAD = {"Fed maintains rate": "Taux inchangé", "Labour party": "Travaillistes", "Conservative party": "Conservateurs", "Reform party": "Reform UK",
        "Democratic party": "Démocrates", "Republican party": "Républicains"}


def curl(url, essais=3):
    for i in range(essais):
        r = subprocess.run(["/usr/bin/curl", "-sSL", "--max-time", "12", url], capture_output=True)
        if r.returncode == 0 and r.stdout and b"too_many_requests" not in r.stdout[:200]:
            return r.stdout
        if i < essais - 1: time.sleep(1.5 * (i + 1))
    raise RuntimeError(f"pas de réponse de {U.urlparse(url).netloc}")


def sur_un_an(p, jours):
    """Ramène « avant telle date » à 12 mois, en supposant un risque constant dans le temps."""
    return 1 - (1 - p) ** (365 / jours) if jours > 30 and p < 1 else None


def nombre(v):
    try: return float(v or 0)
    except (TypeError, ValueError): return 0.


def cote(m):
    """Milieu de la fourchette achat-vente ; dernier échange si elle est trop large."""
    a, v, d = (nombre(m.get(k)) for k in ("yes_bid_dollars", "yes_ask_dollars", "last_price_dollars"))
    return (a + v) / 2 if v > 0 and v - a <= .10 else d


def libelle(t):
    t = TRAD.get(t, t)
    m = re.fullmatch(r"(Hike|Cut) (>?)(\d+)bps", t)
    if m: return f"{'Hausse' if m[1] == 'Hike' else 'Baisse'} de {'plus de ' if m[2] else ''}{int(m[3])/100:.2f} pt".replace(".", ",")
    return t


def lire_kalshi(suivi, maintenant):
    serie, nom, rubrique, forme, presse, canal = suivi
    ev = json.loads(curl(f"{K}/events?series_ticker={serie}&status=open&with_nested_markets=true&limit=20")).get("events") or []
    cand = []
    for e in ev:
        ms = [m for m in e.get("markets", []) if m.get("status") == "active"]
        for m in ms: m["_j"] = (datetime.fromisoformat(m["close_time"].replace("Z", "+00:00")) - maintenant).days
        ms = [m for m in ms if m["_j"] >= 0]
        if ms: cand.append((e, ms))
    if not cand: return None
    if forme == "liste":
        e, ms = min(cand, key=lambda c: min(m["_j"] for m in c[1]))
        ms = sorted(ms, key=cote, reverse=True)[:4]
    else:                                            # l'échéance la plus proche de 12 mois
        e, m = min(((e, m) for e, l in cand for m in l), key=lambda c: (c[1]["_j"] < 90, abs(c[1]["_j"] - 380)))
        ms = [m]
    issues = []
    for i, m in enumerate(ms):
        avant = None
        if i < 2:
            try:
                time.sleep(.35)
                t = int(maintenant.timestamp())
                c = json.loads(curl(f"{K}/series/{serie}/markets/{m['ticker']}/candlesticks?start_ts={t-33*86400}&end_ts={t-29*86400}&period_interval=1440", 2)).get("candlesticks") or []
                for x in c:
                    a, v = (nombre((x.get(k) or {}).get("close_dollars")) for k in ("yes_bid", "yes_ask"))
                    if v > 0 and v - a <= .10: avant = (a + v) / 2
            except Exception: pass
        issues.append({"cle": m["ticker"], "nom": libelle(m.get("yes_sub_title") or "Oui") if forme == "liste" else "Oui", "p": cote(m), "avant": avant})
    vol = sum(nombre(m.get("volume_fp")) for m in e["markets"])
    ecart = max(nombre(m.get("yes_ask_dollars")) - nombre(m.get("yes_bid_dollars")) for m in ms[:2])
    return {"nom": nom, "rubrique": rubrique, "forme": forme, "question": e["title"] + ("" if forme == "liste" else f" ({ms[0].get('yes_sub_title', '')})"),
            "issues": issues, "jours": ms[0]["_j"], "source": "Kalshi, argent réel", "suivi": f"{vol:,.0f} contrats".replace(",", " "),
            "solide": "bonne" if vol > 300000 and ecart <= .03 else "moyenne", "lien": f"https://kalshi.com/markets/{serie.lower()}", "presse": presse, "canal": canal}


def lire_manifold(suivi, maintenant, rubrique="guerre"):
    nom, cherche, oui, non, presse, canal = suivi
    q = U.urlencode({"term": cherche, "filter": "open", "contractType": "BINARY", "sort": "liquidity", "limit": 40})
    l = [m for m in json.loads(curl(f"{MF}/search-markets?{q}")) if re.search(oui, m["question"], re.I) and not re.search(non, m["question"], re.I)]
    t = maintenant.timestamp() * 1000
    l = [m for m in l if m.get("closeTime", 0) - t > 60 * 864e5 and m.get("uniqueBettorCount", 0) >= 20]
    if not l: return None
    m = max(l, key=lambda m: m["uniqueBettorCount"])
    avant = None
    try:
        b = json.loads(curl(f"{MF}/bets?contractId={U.quote(m['id'])}&beforeTime={int(t-30*864e5)}&limit=1", 2))
        avant = b[0]["probAfter"] if b else None
    except Exception: pass
    n, j = m["uniqueBettorCount"], int((m["closeTime"] - t) / 864e5)
    return {"nom": nom, "rubrique": rubrique, "forme": "date", "question": m["question"], "issues": [{"cle": m["id"], "nom": "Oui", "p": m["probability"], "avant": avant}],
            "jours": j, "source": "Manifold, monnaie fictive", "suivi": f"{n} participants", "solide": "moyenne" if n >= 200 else "faible",
            "lien": m["url"] if m["url"].startswith("https://manifold.markets/") else "https://manifold.markets", "presse": presse, "canal": canal}


def lire_flux(nom, brut, maintenant, jours=7):
    if b"<!ENTITY" in brut: raise ValueError("flux refusé")
    out = []
    for it in ET.fromstring(brut.strip()).iter("item"):
        txt = lambda k: html.unescape(re.sub(r"<[^>]+>", " ", it.findtext(k) or "")).strip()
        lien = txt("link")
        if not txt("title") or not re.match(r"https?://", lien): continue
        try:
            d = parsedate_to_datetime(txt("pubDate"))
            d = d if d.tzinfo else d.replace(tzinfo=timezone.utc)
        except (TypeError, ValueError): continue
        if d < maintenant - timedelta(days=jours): continue
        out.append({"source": nom, "titre": re.sub(r"[\U0001F000-\U0001FAFF\u2600-\u27BF\u2190-\u21FF\uFE0F]\s*", "", txt("title")).replace(" — ", " : ").strip(), "resume": txt("description")[:400], "lien": lien, "date": d.astimezone(timezone.utc).isoformat()})
    return out


def associer(q, articles):
    """Titres de presse liés à une question, du plus récent au plus ancien. Le titre seul compte : les résumés font trop de faux liens."""
    r = re.compile(q["presse"], re.I)
    a = sorted((x for x in articles if r.search(x["titre"])), key=lambda x: x["date"], reverse=True)
    return len(a), a[:3]


def consigner(questions, jour):
    """Garde une trace par jour : c'est ce qui permettra de noter la qualité de ces prévisions plus tard."""
    lignes = {}
    if JOURNAL.exists():
        with JOURNAL.open() as f: lignes = {(l["date"], l["cle"]): l for l in csv.DictReader(f)}
    for q in questions:
        for i in q["issues"]:
            lignes[(jour, i["cle"])] = {"date": jour, "cle": i["cle"], "question": q["question"], "issue": i["nom"], "p": round(i["p"], 4), "source": q["source"]}
    with JOURNAL.open("w", newline="") as f:
        w = csv.DictWriter(f, ["date", "cle", "question", "issue", "p", "source"]); w.writeheader(); w.writerows(lignes.values())


def lire(age_max_h=1):
    if CACHE.exists() and time.time() - CACHE.stat().st_mtime < age_max_h * 3600:
        return json.loads(CACHE.read_text())
    now, alertes = datetime.now(timezone.utc), []

    def essai(nom, f):
        try: return f()
        except Exception as e: alertes.append(f"{nom} : {e}")

    def tout_kalshi():
        out = []
        for s in KALSHI:
            q = essai(s[1], lambda: lire_kalshi(s, now)); time.sleep(.35)
            if q: out.append(q)
        return out

    with ThreadPoolExecutor(8) as ex:                 # un seul fil pour Kalshi, qui limite le rythme
        fk = ex.submit(tout_kalshi)
        fm = [ex.submit(essai, g[0], lambda g=g, r=r: lire_manifold(g, now, r)) for r, L in (("guerre", GUERRES), ("ia", IA)) for g in L]
        ff = [ex.submit(essai, n, lambda n=n, u=u: lire_flux(n, curl(u, 2), now)) for n, u in FLUX.items()]
        questions = [q for q in (f.result() for f in fm) if q] + fk.result()
        articles = [a for f in ff for a in (f.result() or [])]
    vus, uniques = set(), []
    for a in sorted(articles, key=lambda a: a["date"], reverse=True):
        if a["titre"].lower() not in vus: vus.add(a["titre"].lower()); uniques.append(a)
    for q in questions:
        q["n_articles"], q["titres"] = associer(q, uniques)
        q["un_an"] = sur_un_an(q["issues"][0]["p"], q["jours"]) if q["rubrique"] == "guerre" else None
    r = {"quand": now.astimezone().strftime("%d/%m/%Y à %H h %M"), "questions": questions, "n_articles": len(uniques), "alertes": alertes}
    if questions:
        CACHE.parent.mkdir(exist_ok=True); CACHE.write_text(json.dumps(r, ensure_ascii=False, indent=1))
        if os.environ.get("GITHUB_ACTIONS") == "true": consigner(questions, now.date().isoformat())
    return r


if __name__ == "__main__":
    r = lire(0)
    print(r["quand"], r["n_articles"], "articles", r["alertes"])
    for q in r["questions"]:
        print(f"[{q['rubrique']}] {q['nom']} | {q['question']} | {q['jours']} j | 12 mois {q['un_an'] and round(q['un_an'],3)} | {q['suivi']} {q['solide']}")
        print("    ", [(i["nom"], round(i["p"], 3), i["avant"] and round(i["avant"], 3)) for i in q["issues"]], q["n_articles"], [t["titre"][:70] for t in q["titres"]])
