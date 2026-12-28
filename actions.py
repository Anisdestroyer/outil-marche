"""Analyse d'actions : risque appris sur des centaines de milliers de cas, prix, dettes. Aucune prévision du sens.

Réglages et coefficients figés dans actions.json (voir entrainement_actions.py) ; chaque jour on ne fait que les appliquer."""
import json
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import numpy as np, pandas as pd
import donnees as D

ICI = Path(__file__).parent
HORIZONS = {21: "1 mois", 63: "3 mois", 252: "1 an"}
# nom | cours | secteur | pays | activité à écarter ou à vérifier (critères islamiques) | thèmes | titre servant aux comptes (certificats américains)
LISTE = """Apple|AAPL|Technologie|États-Unis||taiwan
Microsoft|MSFT|Technologie|États-Unis||
Nvidia|NVDA|Puces|États-Unis||taiwan
Alphabet (Google)|GOOGL|Technologie|États-Unis|?publicité et médias|
Amazon|AMZN|Commerce|États-Unis|?vente de tout type de produits et vidéo|
Meta (Facebook)|META|Technologie|États-Unis|?publicité et médias|
Tesla|TSLA|Automobile|États-Unis||
Broadcom|AVGO|Puces|États-Unis||taiwan
TSMC|TSM|Puces|Taïwan||taiwan|2330.TW
AMD|AMD|Puces|États-Unis||taiwan
Intel|INTC|Puces|États-Unis||taiwan
Qualcomm|QCOM|Puces|États-Unis||taiwan
Micron|MU|Puces|États-Unis||taiwan
Texas Instruments|TXN|Puces|États-Unis||
Applied Materials|AMAT|Puces|États-Unis||taiwan
Oracle|ORCL|Technologie|États-Unis||
Salesforce|CRM|Technologie|États-Unis||
Adobe|ADBE|Technologie|États-Unis||
Cisco|CSCO|Technologie|États-Unis||
IBM|IBM|Technologie|États-Unis||
Palantir|PLTR|Technologie|États-Unis|?contrats militaires|
Netflix|NFLX|Médias|États-Unis|films et séries|
Disney|DIS|Médias|États-Unis|films et séries|
Uber|UBER|Transport|États-Unis|?livraison d'alcool possible|
Airbnb|ABNB|Voyage|États-Unis||
Booking|BKNG|Voyage|États-Unis||
Visa|V|Paiement|États-Unis|?lien avec le crédit bancaire|
Mastercard|MA|Paiement|États-Unis|?lien avec le crédit bancaire|
PayPal|PYPL|Paiement|États-Unis|crédit et paiement|
JPMorgan|JPM|Banque|États-Unis|banque à intérêt|
Bank of America|BAC|Banque|États-Unis|banque à intérêt|
Goldman Sachs|GS|Banque|États-Unis|banque à intérêt|
Coca-Cola|KO|Consommation|États-Unis||
PepsiCo|PEP|Consommation|États-Unis||
McDonald's|MCD|Restauration|États-Unis|?vente de porc|
Starbucks|SBUX|Restauration|États-Unis||
Nike|NKE|Consommation|États-Unis||
Procter & Gamble|PG|Consommation|États-Unis||
Walmart|WMT|Commerce|États-Unis|?vend aussi de l'alcool|
Costco|COST|Commerce|États-Unis|?vend aussi de l'alcool|
Home Depot|HD|Commerce|États-Unis||
Johnson & Johnson|JNJ|Santé|États-Unis||
Eli Lilly|LLY|Santé|États-Unis||
Pfizer|PFE|Santé|États-Unis||
Merck|MRK|Santé|États-Unis||
UnitedHealth|UNH|Santé|États-Unis|assurance|
Thermo Fisher|TMO|Santé|États-Unis||
ExxonMobil|XOM|Pétrole et gaz|États-Unis||petrole
Chevron|CVX|Pétrole et gaz|États-Unis||petrole
ConocoPhillips|COP|Pétrole et gaz|États-Unis||petrole
SLB (Schlumberger)|SLB|Pétrole et gaz|États-Unis||petrole
Halliburton|HAL|Pétrole et gaz|États-Unis||petrole
Baker Hughes|BKR|Pétrole et gaz|États-Unis||petrole
NextEra Energy|NEE|Énergie|États-Unis||
Caterpillar|CAT|Industrie|États-Unis||
Deere|DE|Industrie|États-Unis||
Honeywell|HON|Industrie|États-Unis|?activité de défense|
Boeing|BA|Aéronautique|États-Unis|?armement|
Lockheed Martin|LMT|Défense|États-Unis|armement|
GE Aerospace|GE|Aéronautique|États-Unis|?moteurs militaires|
Linde|LIN|Chimie|États-Unis||
LVMH|MC.PA|Luxe|France|vins et spiritueux|
Hermès|RMS.PA|Luxe|France||
Kering|KER.PA|Luxe|France||
L'Oréal|OR.PA|Consommation|France||
TotalEnergies|TTE.PA|Pétrole et gaz|France||petrole
Engie|ENGI.PA|Énergie|France||
Air Liquide|AI.PA|Chimie|France||
Schneider Electric|SU.PA|Industrie|France||
Legrand|LR.PA|Industrie|France||
Saint-Gobain|SGO.PA|Matériaux|France||
Vinci|DG.PA|Construction|France||
Bouygues|EN.PA|Construction|France|?détient une chaîne de télévision|
Airbus|AIR.PA|Aéronautique|France|?activité de défense|
Safran|SAF.PA|Aéronautique|France|?activité de défense|
Thales|HO.PA|Défense|France|armement|
Dassault Systèmes|DSY.PA|Technologie|France||
Capgemini|CAP.PA|Technologie|France||
STMicroelectronics|STMPA.PA|Puces|France||taiwan
Sanofi|SAN.PA|Santé|France||
EssilorLuxottica|EL.PA|Santé|France||
Danone|BN.PA|Consommation|France||
Carrefour|CA.PA|Commerce|France|?vend aussi de l'alcool|
Pernod Ricard|RI.PA|Consommation|France|alcool|
Renault|RNO.PA|Automobile|France|?crédit automobile|
Michelin|ML.PA|Automobile|France||
Stellantis|STLAM.MI|Automobile|Italie|?crédit automobile|
Orange|ORA.PA|Télécoms|France||
Veolia|VIE.PA|Énergie|France||
Technip Energies|TE.PA|Pétrole et gaz|France||petrole
Vallourec|VK.PA|Pétrole et gaz|France||petrole
BNP Paribas|BNP.PA|Banque|France|banque à intérêt|
Société Générale|GLE.PA|Banque|France|banque à intérêt|
AXA|CS.PA|Assurance|France|assurance|
ASML|ASML.AS|Puces|Pays-Bas||taiwan
SAP|SAP.DE|Technologie|Allemagne||
Siemens|SIE.DE|Industrie|Allemagne||
Siemens Energy|ENR.DE|Énergie|Allemagne||
BMW|BMW.DE|Automobile|Allemagne|?crédit automobile|
Adidas|ADS.DE|Consommation|Allemagne||
BASF|BAS.DE|Chimie|Allemagne||
Rheinmetall|RHM.DE|Défense|Allemagne|armement|
Shell|SHEL.L|Pétrole et gaz|Royaume-Uni||petrole
BP|BP.L|Pétrole et gaz|Royaume-Uni||petrole
AstraZeneca|AZN.L|Santé|Royaume-Uni||
Equinor|EQNR.OL|Pétrole et gaz|Norvège||petrole
Aker BP|AKRBP.OL|Pétrole et gaz|Norvège||petrole
Eni|ENI.MI|Pétrole et gaz|Italie||petrole
Iberdrola|IBE.MC|Énergie|Espagne||
Inditex (Zara)|ITX.MC|Commerce|Espagne||
Nestlé|NESN.SW|Consommation|Suisse||
Novartis|NOVN.SW|Santé|Suisse||
ABB|ABBN.SW|Industrie|Suisse||
Novo Nordisk|NOVO-B.CO|Santé|Danemark||
Toyota|TM|Automobile|Japon|?crédit automobile||7203.T
Alibaba|BABA|Commerce|Chine|?crédit et médias|taiwan|9988.HK"""
# grandes valeurs d'environ 2000 qui ont ensuite beaucoup déçu : jamais montrées à l'entraînement, seulement à l'examen
DECHUES = "NOK ERIC C AIG F T VZ VOD XRX HPQ MO KHC DOW DBK.DE CBK.DE TKA.DE LHA.DE TIT.MI ALO.PA AF.PA SESG.PA UBI.PA BT-A.L LLOY.L BARC.L RIG M GAP BB NEM BAX VFC LUMN".split()
DEVISES = ["EUR", "GBP", "CHF", "JPY", "DKK", "NOK", "SEK", "TWD", "HKD", "CNY"]
COMPTES = ["annualTotalDebt", "annualCashAndCashEquivalents", "annualCashCashEquivalentsAndShortTermInvestments", "annualNetIncome", "annualOrdinarySharesNumber"]
fichier = lambda t: "act_" + t.replace(".", "_")


def fiches():
    out = []
    for l in LISTE.splitlines():
        p = l.split("|") + [""] * 7
        out.append({"nom": p[0], "t": p[1], "secteur": p[2], "pays": p[3], "activite": p[4], "themes": p[5].split(), "comptes": p[6] or p[1]})
    return out


def telecharger(titres, comptes=()):
    """Cours (depuis 1990) et comptes annuels. Rend la liste des titres en échec, sans jamais tout bloquer."""
    import time
    fin, y = int(time.time()), "https://query1.finance.yahoo.com/"
    L = [(t, f"{fichier(t)}.json", f"{y}v8/finance/chart/{t}?period1=631152000&period2={fin}&interval=1d", 12) for t in titres]
    L += [(t, f"{fichier(t)}_c.json", f"{y}ws/fundamentals-timeseries/v1/finance/timeseries/{t}?symbol={t}&type={','.join(COMPTES)}&period1={fin-3*31557600}&period2={fin}", 120) for t in comptes]
    def un(a):
        for essai in range(2):
            try: return D._telecharger(a[1], a[2], a[3]) and a[0]
            except Exception: time.sleep(1 + essai)
        return a[0]
    D.DOSSIER.mkdir(exist_ok=True)
    with ThreadPoolExecutor(6) as ex: return sorted({t for t in ex.map(un, L) if t})


def lire(t):
    """Clôture dividendes compris, et amplitude haut-bas de chaque séance."""
    r = json.loads((D.DOSSIER / f"{fichier(t)}.json").read_text())["chart"]["result"][0]; q = r["indicators"]["quote"][0]
    d = pd.DataFrame({"c": r["indicators"]["adjclose"][0]["adjclose"], "h": q["high"], "b": q["low"], "brut": q["close"]}, index=pd.to_datetime(r["timestamp"], unit="s").normalize(), dtype=float)
    d = d[(d.index.day_of_week < 5) & ~d.index.duplicated(keep="last") & (d.index < pd.Timestamp.now(tz="America/New_York").tz_localize(None).normalize())]
    d = d[(d.c > 0) & (d.brut > 0)]
    x = np.log(d.c).diff(); d = d[~((x.abs() > .4) & ((x + x.shift(-1)).abs() < .1))]    # cours aberrant corrigé dès le lendemain
    x = np.log(d.c).diff(); g = x.index[x > .9]                    # hausse de 150 % en un jour : division d'actions mal corrigée, on repart après
    if len(g): d = d.loc[g[-1]:]
    d["amp"] = np.log(d.h / d.b).where((d.b > 0) & (d.h >= d.b)).clip(upper=.5)
    d.attrs["devise"] = r["meta"].get("currency", ""); return d


INDICES = ["v5", "v21", "v63", "v252", "v1000", "neg21", "amp5", "amp21", "saut", "creux", "vix", "marche"]


def mesures(d, vix, vm):
    """Ce qu'on sait du titre à chaque date, rien de plus."""
    r = np.log(d.c).diff(); L = lambda s: np.log(s.clip(lower=.03)); an = 252 ** .5
    t = pd.DataFrame({f"v{n}": L(r.rolling(n).std() * an) for n in (5, 21, 63, 252)})
    t["v1000"] = L(r.rolling(1000, min_periods=252).std() * an)
    t["neg21"] = L((r.clip(upper=0) ** 2).rolling(21).mean() ** .5 * an)
    for n in (5, 21): t[f"amp{n}"] = L((d.amp ** 2).rolling(n, min_periods=n // 2).mean() ** .5 * an / 1.665)
    t["saut"] = L(r.abs().rolling(21).max() * an); t["creux"] = d.c / d.c.rolling(252).max() - 1
    t["vix"], t["marche"] = (s.reindex(t.index, method="ffill") for s in (vix, vm))
    return t[INDICES]


def contexte_marche():
    v = D.lire_fred("VIXCLS"); v.index = v.index + pd.Timedelta(days=1)
    s = np.log(D.lire_yahoo("sp500")).diff().rolling(21).std() * 252 ** .5; s.index = s.index + pd.Timedelta(days=1)   # connu le lendemain, l'Europe ferme avant New York
    return np.log(v[~v.index.duplicated()] / 100), np.log(s.dropna())


def comptes(t):
    """Derniers comptes annuels publiés : {nom: (valeur, devise, année)}."""
    out = {}
    for r in json.loads((D.DOSSIER / f"{fichier(t)}_c.json").read_text())["timeseries"]["result"]:
        n = r["meta"]["type"][0]; v = [x for x in r.get(n) or [] if x and x.get("reportedValue")]
        if v: out[n[6:]] = (float(v[-1]["reportedValue"]["raw"]), v[-1].get("currencyCode"), v[-1]["asOfDate"][:4])
    return out


def ratios(c, cours, devise, usd):
    """Prix rapporté aux bénéfices, dette et trésorerie rapportées à la valeur en bourse. None si une donnée manque."""
    vide = {"per": None, "perte": None, "dette": None, "tresor": None, "annee": None}
    if "OrdinarySharesNumber" not in c or "NetIncome" not in c: return vide
    cours, devise = (cours / 100, "GBP") if devise == "GBp" else (cours, devise)
    val = lambda k: c[k][0] * usd[c[k][1]] if k in c and c[k][1] in usd else None
    if devise not in usd: return vide
    cap, ben = cours * c["OrdinarySharesNumber"][0] * usd[devise], val("NetIncome")
    if ben is None or cap < 1e9: return vide
    per = cap / ben if ben > 0 else None
    if per is not None and per < 2: return vide                      # nombre d'actions ou devise incohérents
    part = lambda k: None if val(k) is None else round(val(k) / cap, 3)
    return {"per": per and round(per, 1), "perte": ben <= 0, "dette": part("TotalDebt"), "tresor": part("CashCashEquivalentsAndShortTermInvestments") if "CashCashEquivalentsAndShortTermInvestments" in c else part("CashAndCashEquivalents"), "annee": c["NetIncome"][2]}


def tri_islamique(f, r):
    """Premier tri seulement : activité, puis dette et trésorerie sous 30 % de la valeur en bourse."""
    a = f["activite"]
    if a and a[0] != "?": return "non", f"activité : {a}"
    for k, n in (("dette", "dette"), ("tresor", "trésorerie placée")):
        if r[k] is not None and r[k] > .30: return "non", f"{n} à {r[k]:.0%} de la valeur en bourse, au-dessus de 30 %".replace("%", " %").replace("  ", " ")
    if a: return "verifier", a[1:]
    if r["dette"] is None or r["tresor"] is None: return "verifier", "comptes incomplets"
    return "oui", "activité et dettes sous les seuils courants"


LIENS = {"SMH": "ia", "CL=F": "petrole", "FXI": "chine"}      # seuls liens confirmés lors des chocs passés (recherche.json)


def sujets(f, liens):
    """Sujets d'actualité à suivre pour cette action : liens mesurés d'abord, activité ensuite, taux d'intérêt pour toutes."""
    l = liens or {}; S = (["ia", "puces"] if "ia" in l else []) + (["petrole"] if "petrole" in l or "petrole" in f["themes"] else []) + (["taiwan"] if "taiwan" in f["themes"] else [])
    if f["secteur"] == "Puces": S.append("puces")
    if f["secteur"] in ("Technologie", "Logiciels", "Internet"): S.append("ia")
    return list(dict.fromkeys(S))[:3] or ["taux"]


def sensibilites(t, F):
    """De combien l'action bouge avec le marché, puis avec l'IA, le pétrole et la Chine une fois le marché retiré. Liens nets seulement."""
    import recherche as R
    l = R.liens(R.semaines(t), F)
    if l is None: return None
    return {n: round(float(l[k][0]), 2) for k, n in (("marche", "marche"), *LIENS.items()) if k in l and l[k][1] >= 3 and l[k][0] >= .15}


def serie(c):
    """Cours pour le graphique : un an par séance, cinq ans par semaine. Dates en jours depuis 1970."""
    w = c.groupby(pd.Grouper(freq="W-FRI")).last().dropna().tail(262); a, sw = c.tail(253), [min(d, c.index[-1]) for d in w.index]
    n = lambda S: [float(f"{v:.5g}") for v in S]; j = lambda I: [int((d - pd.Timestamp(0)).days) for d in I]
    return {"j": n(a), "jd": j(a.index), "s": n(w), "sd": j(sw)}


def calculer():
    F = fiches(); M = json.loads((ICI / "actions.json").read_text())["durees"]
    rate = telecharger([f["t"] for f in F] + [f["comptes"] for f in F if f["comptes"] != f["t"]] + [f"{d}USD=X" for d in DEVISES] + list(LIENS), sorted({f["comptes"] for f in F}))
    usd = {"USD": 1.}
    for d in DEVISES:
        try: usd[d] = float(lire(f"{d}USD=X").brut.iloc[-1])
        except Exception: pass
    ctx, out, absents = contexte_marche(), [], []
    try:
        import recherche as R; X = R.facteurs(LIENS)
    except Exception: X = None
    for f in F:
        try:
            d = lire(f["t"]); x = mesures(d, *ctx).iloc[-1]; e = {k: f[k] for k in ("nom", "t", "secteur", "pays", "themes")}
            if (pd.Timestamp.now() - d.index[-1]).days > 12: raise ValueError("cours trop anciens")
            for m in M:
                h = m["h"]; s = float(np.exp(m["w0"] + sum(w * (x[c] - a) / b for w, c, a, b in zip(m["w"], m["cols"], m["mu"], m["sd"]))) * (h / 252) ** .5)
                if not np.isfinite(s): raise ValueError("mesures incomplètes")
                z = lambda q: float(np.interp(q, m["q"], m["z"]))
                e[f"b{h}"], e[f"u{h}"] = (round(float(np.exp(z(q) * s) - 1), 3) for q in (.1, .9))
            e["pire"] = round(float((d.c / d.c.cummax() - 1).min()), 3); e["depuis"] = int(d.index[0].year); e["date"] = str(d.index[-1].date())
            e["cours"], e["devise"] = round(float(d.brut.iloc[-1]), 2), d.attrs["devise"]
            try:
                k = f["comptes"]; p = d if k == f["t"] else lire(k); r = ratios(comptes(k), float(p.brut.iloc[-1]), p.attrs["devise"], usd)
            except Exception: r = ratios({}, 0, "", usd)
            e.update(serie(d.brut))
            try: e["liens"] = sensibilites(f["t"], X) if X is not None else None
            except Exception: e["liens"] = None
            e["sujets"] = sujets(f, e["liens"]); e.update(r); e["tri"], e["tri_pourquoi"] = tri_islamique(f, r); out.append(e)
        except Exception: absents.append(f["nom"])
    return {"titres": out, "absents": absents, "alertes": [f"Actions : {len(absents)} titres sans données aujourd'hui"] if len(absents) > len(F) * .1 else []}
