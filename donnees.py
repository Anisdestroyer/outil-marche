"""Téléchargement des sources gratuites et construction des indicateurs.

Règle d'or : à la date t, on n'utilise que ce qui était DÉJÀ PUBLIÉ à la date t.
Chaque source a donc un retard de publication, volontairement prudent."""
import json, subprocess, time, warnings
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import numpy as np, pandas as pd

DOSSIER = Path(__file__).parent / "donnees"
YAHOO = {"sp500": "%5EGSPC", "sp500_div": "%5ESP500TR", "monde": "%5E990100-USD-STRD",
         "petites": "%5ERUT", "etf_monde": "URTH", "etf_islamique": "ISDW.L"}
# série FRED -> retard de publication en jours calendaires
FRED = {"VIXCLS": 1, "T10Y3M": 1, "BAA10Y": 2, "DGS10": 1, "DFF": 2, "USEPUINDXD": 2,
        "UNRATE": 45, "CPIAUCSL": 50, "INDPRO": 50,
        "ICSA": 6, "PERMIT": 50, "UMCSENT": 32, "DCOILWTICO": 8, "T10Y2Y": 1}
GPR = "https://www.matteoiacoviello.com/gpr_files/data_gpr_daily_recent.xls"
RETARD_GPR = 8

FAMILLES = {
    "Marché": {"mom_1m": "Performance sur 1 mois", "mom_12m": "Performance sur 12 mois",
               "ecart_mm200": "Écart à la moyenne 200 jours", "vol_1m": "Volatilité sur 1 mois",
               "vix": "VIX (peur du marché)"},
    "Économie": {"courbe": "Écart taux 10 ans - 3 mois", "credit": "Prime de risque du crédit",
                 "taux10_6m": "Variation du taux 10 ans sur 6 mois",
                 "chomage_12m": "Variation du chômage sur 12 mois",
                 "inflation": "Inflation sur 12 mois", "production": "Production industrielle sur 12 mois"},
    "Politique": {"incertitude": "Incertitude politique, 30 jours",
                  "incertitude_choc": "Poussée d'incertitude (7 j / 1 an)",
                  "fed_6m": "Variation du taux de la Fed sur 6 mois"},
    "Géopolitique": {"geo": "Risque géopolitique, 30 jours",
                     "geo_choc": "Poussée géopolitique (7 j / 1 an)"},
}
COLONNES = [c for f in FAMILLES.values() for c in f]


def _telecharger(nom, url, age_max_h=12):
    f = DOSSIER / nom
    if f.exists() and time.time() - f.stat().st_mtime < age_max_h * 3600:
        return None
    try:
        # curl (fourni avec macOS) : FRED ne répond pas à la bibliothèque réseau de Python
        cmd = ["/usr/bin/curl", "-sSfL", "--max-time", "25", "--retry", "1"]
        if "yahoo" in url:
            cmd += ["-A", "Mozilla/5.0"]
        brut = subprocess.run(cmd + [url], capture_output=True, check=True).stdout
        if len(brut) < 1000:
            raise ValueError("réponse trop courte")
        f.write_bytes(brut)
    except Exception as e:
        if not f.exists():
            raise RuntimeError(f"{nom} : téléchargement impossible ({e})")
        return f"{nom} : téléchargement raté, ancienne copie utilisée ({e})"


def telecharger_tout():
    DOSSIER.mkdir(exist_ok=True)
    fin = int(time.time())
    y = "https://query1.finance.yahoo.com/v8/finance/chart/{}?period1=-1325583000&period2={}&interval=1d"
    liste = [(f"{n}.json", y.format(t, fin)) for n, t in YAHOO.items()]
    liste += [(f"{s}.csv", f"https://fred.stlouisfed.org/graph/fredgraph.csv?id={s}") for s in FRED]
    liste += [("gpr.xls", GPR)]
    with ThreadPoolExecutor(5) as ex:
        return [m for m in ex.map(lambda a: _telecharger(*a), liste) if m]


def lire_yahoo(nom):
    r = json.loads((DOSSIER / f"{nom}.json").read_text())["chart"]["result"][0]
    ind = r["indicators"]
    val = ind["adjclose"][0]["adjclose"] if nom.startswith("etf") else ind["quote"][0]["close"]
    d = pd.to_datetime(r["timestamp"], unit="s").normalize()
    s = pd.Series(val, index=d, dtype=float, name=nom).dropna()
    s = s[(s.index.day_of_week < 5) & ~s.index.duplicated(keep="last")]
    # la séance du jour peut être incomplète : on l'écarte
    return s[s.index < pd.Timestamp.now(tz="America/New_York").tz_localize(None).normalize()]


def lire_fred(s):
    d = pd.read_csv(DOSSIER / f"{s}.csv", index_col=0, parse_dates=True, na_values=".")
    return d.iloc[:, 0].dropna()


def lire_gpr():
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        d = pd.read_excel(DOSSIER / "gpr.xls", usecols=["date", "GPRD"])
    return d.dropna().set_index("date")["GPRD"].sort_index()


def charger_macro():
    m = {s: lire_fred(s) for s in FRED}
    m["GPR"] = lire_gpr()
    return m


def _connu(serie, jours, dates):
    """Dernière valeur publiée à chaque date, compte tenu du retard."""
    s = serie.copy()
    s.index = s.index + pd.Timedelta(days=jours)
    return s.reindex(s.index.union(dates)).ffill(limit_area=None).reindex(dates)


def indicateurs(cours, macro):
    d, r, x = cours.index, np.log(cours).diff(), pd.DataFrame(index=cours.index)
    k = lambda s, nom: _connu(s, FRED.get(nom, RETARD_GPR), d)
    x["mom_1m"] = cours.pct_change(21)
    x["mom_12m"] = cours.pct_change(252)
    x["ecart_mm200"] = cours / cours.rolling(200).mean() - 1
    x["vol_1m"] = np.log(r.rolling(21).std() * 252 ** .5)
    x["vix"] = np.log(k(macro["VIXCLS"], "VIXCLS"))
    x["courbe"] = k(macro["T10Y3M"], "T10Y3M")
    x["credit"] = k(macro["BAA10Y"], "BAA10Y")
    t = macro["DGS10"]; x["taux10_6m"] = k(t - t.shift(126), "DGS10")
    u = macro["UNRATE"].asfreq("MS").ffill(); x["chomage_12m"] = k(u - u.shift(12), "UNRATE")
    for nom, s in (("inflation", "CPIAUCSL"), ("production", "INDPRO")):
        v = macro[s].asfreq("MS").ffill()
        x[nom] = k(v / v.shift(12) - 1, s)
    for nom, s in (("incertitude", "USEPUINDXD"), ("geo", "GPR")):
        v = macro[s].asfreq("D").ffill()
        x[nom] = k(np.log(v.rolling(30).mean()), s)
        x[nom + "_choc"] = k(np.log(v.rolling(7).mean() / v.rolling(365).mean()), s)
    f = macro["DFF"].asfreq("D").ffill(); x["fed_6m"] = k(f - f.shift(182), "DFF")
    return x[COLONNES].loc["1990-01-01":]


# Indicateurs ajoutés après l'analyse des erreurs de l'entraînement (voir entrainement.py)
NOUVEAUX = {
    "incertitude_rel": "Incertitude politique, comparée à ses 5 dernières années",
    "geo_rel": "Risque géopolitique, comparé à ses 5 dernières années",
    "chomage_hebdo": "Inscriptions hebdomadaires au chômage (13 semaines / 1 an)",
    "permis": "Permis de construire sur 12 mois", "moral": "Moral des ménages sur 12 mois",
    "petrole": "Pétrole sur 6 mois", "courbe2": "Écart taux 10 ans - 2 ans",
    "cherete": "Cherté : prix réel comparé à sa moyenne de 10 ans",
    "petites_ent": "Petites entreprises comparées aux grandes, 3 mois",
    "peur_exces": "Peur en excès : VIX moins volatilité réelle", "vix_1m": "Variation du VIX sur 1 mois",
}


def indicateurs_plus(cours, macro):
    x, d = indicateurs(cours, macro), cours.index
    k = lambda s, nom: _connu(s.dropna(), FRED.get(nom, RETARD_GPR), d)
    for nom, s in (("incertitude_rel", "USEPUINDXD"), ("geo_rel", "GPR")):
        v = np.log(macro[s].asfreq("D").ffill().rolling(30).mean())
        x[nom] = k(v - v.rolling(1826, min_periods=1000).mean(), s)
    i = macro["ICSA"]; x["chomage_hebdo"] = k(np.log(i.rolling(13).mean() / i.rolling(52).mean()), "ICSA")
    for nom, s in (("permis", "PERMIT"), ("moral", "UMCSENT")):
        v = macro[s].asfreq("MS").ffill(); x[nom] = k(np.log(v / v.shift(12)), s)
    o = macro["DCOILWTICO"].clip(lower=5); x["petrole"] = k(np.log(o / o.shift(126)), "DCOILWTICO")
    x["courbe2"] = k(macro["T10Y2Y"], "T10Y2Y")
    reel = np.log(cours / k(macro["CPIAUCSL"], "CPIAUCSL")); x["cherete"] = reel - reel.rolling(2520).mean()
    p = lire_yahoo("petites").reindex(d).ffill(); ratio = np.log(p / cours); x["petites_ent"] = ratio - ratio.shift(63)
    x["peur_exces"] = x["vix"] - np.log(100) - x["vol_1m"]
    x["vix_1m"] = x["vix"] - x["vix"].shift(21)
    return x
