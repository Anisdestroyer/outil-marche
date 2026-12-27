"""Prévoir l'AMPLEUR des mouvements et des fourchettes de prix. Choix sur 2000-2015, examen depuis 2016."""
import json, itertools
from pathlib import Path
import numpy as np, pandas as pd
import donnees as D

HORIZONS = {21: "1 mois", 63: "3 mois", 252: "1 an"}
MARGES = {"S&P 500": "sp500", "Monde": "monde"}
JEUX = {"dernier mois": ["v21"], "actuel (3 durées + VIX)": ["v5", "v21", "v252", "vix"], "+ baisses": ["v5", "v21", "v63", "v252", "vix", "neg21"],
        "+ crédit": ["v5", "v21", "v252", "vix", "neg21", "credit"], "+ tendance": ["v5", "v21", "v252", "vix", "neg21", "creux"],
        "tout": ["v5", "v21", "v63", "v252", "vix", "neg21", "credit", "creux", "chomage"], "simple": ["v21", "v252", "vix"]}


def table(c, x):
    r = np.log(c).diff(); rv = lambda n: np.log((r.rolling(n).std() * 252 ** .5).clip(lower=.01))   # cours figés les jours fériés
    t = pd.DataFrame({f"v{n}": rv(n) for n in (5, 21, 63, 252)})
    t["neg21"] = np.log((r.clip(upper=0) ** 2).rolling(21).mean() ** .5 * 252 ** .5 + .01)
    t["vix"], t["credit"], t["chomage"] = x["vix"], x["credit"], x["chomage_hebdo"]; t["creux"] = c / c.rolling(252).max() - 1
    return t.reindex(x.index).dropna()


def prevoir(t, c, h, cols, pen, debut=2000):
    """Log-volatilité des h prochaines séances, réapprise chaque année sur le passé connu."""
    r = np.log(c).diff(); y = np.log(r.rolling(h).std() * 252 ** .5).shift(-h).reindex(t.index)
    X, Y, an, p = t[cols].values, y.values, t.index.year.values, pd.Series(np.nan, t.index)
    for a in range(debut, an[-1] + 1):
        te = np.flatnonzero(an == a); tr = np.arange(max(te[0] - h, 0)); mu, sd = X[tr].mean(0), X[tr].std(0)
        Z = (X - mu) / sd; m = Y[tr].mean()
        w = np.linalg.solve(Z[tr].T @ Z[tr] + pen * np.eye(len(cols)), Z[tr].T @ (Y[tr] - m)); p.iloc[te] = m + Z[te] @ w
    return p, y


def fourchettes(p, c, h, debut=2000, fixe=False):
    """Bornes 10 %-90 % : écarts passés, ramenés à la volatilité prévue (ou au contraire volatilité constante)."""
    r = np.log(c.shift(-h) / c).reindex(p.index); s = np.exp(p) * (h / 252) ** .5
    if fixe: s = pd.Series(1., p.index)
    z, an = (r / s).values, p.index.year.values; bas, haut = (pd.Series(np.nan, p.index) for _ in range(2))
    for a in range(debut, an[-1] + 1):
        te = np.flatnonzero(an == a); tr = z[:max(te[0] - h, 0)]; tr = tr[~np.isnan(tr)]
        if len(tr) < 250: continue
        q = np.quantile(tr, [.1, .9]); bas.iloc[te], haut.iloc[te] = q[0] * s.iloc[te], q[1] * s.iloc[te]
    return bas, haut, r


def penalite(bas, haut, r):
    """Score d'une fourchette (Winkler) : largeur + amende quand le prix en sort. Plus petit = mieux."""
    return (haut - bas) + 10 * (bas - r).clip(lower=0) + 10 * (r - haut).clip(lower=0)


def calculer(choix=None):
    macro, out = D.charger_macro(), []
    for nom, f in MARGES.items():
        c = D.lire_yahoo(f); t = table(c, D.indicateurs_plus(c, macro))
        for h in HORIZONS:
            res = {(j, a): prevoir(t, c, h, JEUX[j], a) for j, a in (itertools.product(JEUX, (1, 100, 1000, 5000)) if choix is None else [tuple(choix[f"{nom}|{h}"])])}
            dev = lambda s: s.loc["2000":"2015"].iloc[:-h]
            if choix is None: k = min(res, key=lambda k: dev((res[k][1] - res[k][0]) ** 2).mean())
            else: k = tuple(choix[f"{nom}|{h}"])
            p, y = res[k]; act = prevoir(t, c, h, JEUX["actuel (3 durées + VIX)"], 1)[0]; der = t["v21"]
            ex = lambda q: float(((y - q) ** 2).loc["2016":].mean())
            moy = y.expanding().mean().shift(h)
            # la volatilité d'avant 2000 (réelle) sert à calibrer les premières fourchettes
            plein = p.fillna(der); b, u, r = fourchettes(plein, c, h, 2003); b0, u0, _ = fourchettes(plein, c, h, 2003, True)
            g = penalite(b, u, r).loc["2016":].dropna(); g0 = penalite(b0, u0, r).loc["2016":].reindex(g.index)
            ok = r.loc["2016":].dropna().index; dedans = ((r >= b) & (r <= u)).loc[ok]
            out.append({"marche": nom, "h": h, "nom": HORIZONS[h], "choix": list(k), "erreur_vs_moyenne": 1 - ex(p) / ex(moy), "erreur_vs_actuel": 1 - ex(p) / ex(act), "erreur_vs_dernier": 1 - ex(p) / ex(der),
                        "couverture": float(dedans.mean()), "fourchette_gain": float(1 - g.mean() / g0.mean()), "vol": float(np.exp(p.iloc[-1])), "cours": float(c.iloc[-1]),
                        "bas": float(np.exp(b.iloc[-1]) - 1), "haut": float(np.exp(u.iloc[-1]) - 1)})
    return out


if __name__ == "__main__":
    r = calculer(); (Path(__file__).parent / "ampleur.json").write_text(json.dumps({f"{e['marche']}|{e['h']}": e["choix"] for e in r}, ensure_ascii=False, indent=1))
    for e in r: print({k: (round(v, 3) if isinstance(v, float) else v) for k, v in e.items()})
