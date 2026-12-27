"""Probabilités, validation « comme en vrai » (walk-forward) et simulations."""
import numpy as np, pandas as pd
from joblib import Parallel, delayed
from sklearn.linear_model import LogisticRegression
from donnees import FAMILLES, COLONNES

DEBUT_TEST = 2000
# Fixé avant de voir les résultats, et jamais réglé dessus.
FORCE = 100
F = {k: list(v) for k, v in FAMILLES.items()}
JEUX = {"Marché seul": F["Marché"], "+ économie": F["Marché"] + F["Économie"],
        "+ politique et géopolitique": COLONNES}
COMPLET = "+ politique et géopolitique"


def cible_hausse(c, h):
    y = (c.shift(-h) / c > 1).astype(float)
    return y.where(c.shift(-h).notna())


def cible_chute(c, h, seuil):
    """1 si le cours passe au moins une fois sous -seuil dans les h séances suivantes."""
    bas = c[::-1].rolling(h).min()[::-1].shift(-1)
    return (bas / c - 1 <= -seuil).astype(float).where(bas.notna())


def ajuster(X, y):
    m, s = X.mean(0), X.std(0) + 1e-12
    z = np.clip((X - m) / s, -4, 4)
    return LogisticRegression(alpha=FORCE, max_iter=500).fit(z, y), m, s


def predire(mod, X):
    clf, m, s = mod
    return clf.predict_proba(np.clip((X - m) / s, -4, 4))[:, 1]


def marche_avant(x, y, h, debut=DEBUT_TEST):
    """Réentraîne chaque année sur le passé seulement, avec des issues déjà connues."""
    n, an = len(x), x.index.year.values
    Y = y.reindex(x.index).values
    out = pd.DataFrame(index=x.index, columns=["y", "base", *JEUX], dtype=float)
    out["y"] = Y
    for a in range(debut, an[-1] + 1):
        test = np.flatnonzero(an == a)
        train = np.arange(0, max(test[0] - h, 0))     # purge : issue connue avant le 1er jour de test
        train = train[~np.isnan(Y[train])]
        out.iloc[test, 1] = Y[train].mean()
        if min(Y[train].sum(), (1 - Y[train]).sum()) < 50:   # trop peu de cas pour apprendre
            out.iloc[test, 2:] = Y[train].mean()
            continue
        for j, cols in enumerate(JEUX.values()):
            X = x[cols].values
            out.iloc[test, 2 + j] = predire(ajuster(X[train], Y[train]), X[test])
    return out[an >= debut]


def intervalle(d, h, tirages=2000, graine=0):
    """Intervalle à 95 % par blocs : les horizons se chevauchent, les jours ne sont pas indépendants."""
    n, L = len(d), min(max(21, 2 * h), len(d) // 4)
    cs = np.r_[0, np.cumsum(np.r_[d, d[:L]])]
    k = int(np.ceil(n / L))
    dep = np.random.default_rng(graine).integers(0, n, (tirages, k))
    return np.percentile((cs[dep + L] - cs[dep]).sum(1) / (k * L), [2.5, 97.5])


def evaluer(o, h):
    v = o.dropna()
    e0 = (v["base"] - v["y"]) ** 2
    res = {}
    for j in JEUX:
        d = (e0 - (v[j] - v["y"]) ** 2).values
        b, t = intervalle(d, h)
        res[j] = {"gain": d.mean() / e0.mean(), "bas": b / e0.mean(), "haut": t / e0.mean()}
    return res


def etude(marche, nom, cours, x, h, seuil=None):
    y = cible_hausse(cours, h) if seuil is None else cible_chute(cours, h, seuil)
    x = x.dropna()
    o = marche_avant(x, y, h)
    score = evaluer(o, h)
    ok = y.reindex(x.index).notna().values
    X, Y = x.values, y.reindex(x.index).values
    mod = ajuster(X[ok], Y[ok])
    p, base = float(predire(mod, X[-1:])[0]), float(Y[ok].mean())
    z = np.clip((X[-1] - mod[1]) / mod[2], -4, 4) * mod[0].coef_[0] * p * (1 - p)
    effet = {f: float(sum(z[COLONNES.index(c)] for c in cs)) for f, cs in F.items()}
    v = o.dropna()
    q = pd.qcut(v[COMPLET].rank(method="first"), 5, labels=False)
    calib = [{"prevu": float(g[COMPLET].mean()), "reel": float(g["y"].mean()), "n": len(g)} for _, g in v.groupby(q)]
    fiable = score[COMPLET]["bas"] > 0
    return {"marche": marche, "nom": nom, "h": h, "seuil": seuil, "base": base, "modele": p,
            "retenue": p if fiable else base, "fiable": bool(fiable), "score": score,
            "effet": effet, "calib": calib, "_o": o}


def volatilite(c, x):
    r = np.log(c).diff()
    rv = lambda n: np.log(r.rolling(n).std() * 252 ** .5)
    X = pd.DataFrame({"a": rv(5), "b": rv(21), "c": rv(252), "v": x["vix"], "un": 1.0}).loc[x.index].dropna()
    y = rv(21).shift(-21).reindex(X.index)
    an, p, naif = X.index.year.values, pd.Series(np.nan, X.index), pd.Series(np.nan, X.index)
    for a in range(DEBUT_TEST, an[-1] + 1):
        te = np.flatnonzero(an == a); tr = np.arange(te[0] - 21)
        w = np.linalg.lstsq(X.values[tr], y.values[tr], rcond=None)[0]
        p.iloc[te], naif.iloc[te] = X.values[te] @ w, y.iloc[tr].mean()
    k = p.notna() & y.notna()
    e = lambda q: float(((y[k] - q[k]) ** 2).mean())
    return {"r2_moyenne": 1 - e(p) / e(naif), "r2_dernier_mois": 1 - e(p) / e(X["b"]),
            "prevue": float(np.exp(p.iloc[-1])), "moyenne": float(r.loc["1990":].std() * 252 ** .5)}, np.exp(p)


def simuler(perf, expo, frais=0.002):
    """Décision en fin de mois, exécutée à la clôture suivante. Liquidités à 0 %, sans levier."""
    e = expo.reindex(perf.index).ffill()
    fin = pd.Series(perf.index, perf.index).groupby(perf.index.to_period("M")).last()
    fin = fin[fin < perf.index[-1]]
    pos = e.where(e.index.isin(fin)).ffill().shift(2).fillna(e.iloc[0])
    r = pos * perf.pct_change().fillna(0) - pos.diff().abs().fillna(0) * frais
    v = (1 + r).cumprod()
    ans = (v.index[-1] - v.index[0]).days / 365.25
    return v, {"annuel": float(v.iloc[-1] ** (1 / ans) - 1), "pire": float((v / v.cummax() - 1).min()),
               "final": float(10000 * v.iloc[-1]), "investi": float(pos.mean()),
               "ordres": int((pos.diff().abs() > 0.01).sum())}


def evenements(c, macro, x):
    """Que s'est-il passé après les chocs ? Description du passé, pas une prévision."""
    d = c.loc["1986":].index
    from donnees import _connu
    q = lambda s, j: _connu(s, j, d)
    choc = lambda s: s.rolling(7).mean() / s.rolling(365).mean()
    g = q(choc(macro["GPR"].asfreq("D").ffill()), 1)
    i = q(choc(macro["USEPUINDXD"].asfreq("D").ffill()), 1)
    f = macro["DFF"].asfreq("D").ffill(); f = q(f.rolling(7).mean() - f.rolling(7).mean().shift(91), 1)
    u = macro["UNRATE"].asfreq("MS").ffill(); u = q(u - u.shift(12), 40)
    regles = {"Choc géopolitique (2 % des jours les plus tendus)": g > g.quantile(.98),
              "Choc d'incertitude politique (2 % des jours)": i > i.quantile(.98),
              "La Fed baisse ses taux (-0,25 pt ou plus en 3 mois)": f <= -.25,
              "La Fed monte ses taux (+0,25 pt ou plus en 3 mois)": f >= .25,
              "Courbe des taux inversée": q(macro["T10Y3M"], 1) < 0,
              "Chômage en hausse de 0,5 pt sur un an": u >= .5}
    fut = {h: (c.shift(-h) / c - 1).reindex(d) for h in (21, 63, 252)}
    lig = [{"nom": "Tous les jours (référence)", "n": None, "dates": "",
            **{f"m{h}": float(s.median()) for h, s in fut.items()}, **{f"p{h}": float((s.dropna() > 0).mean()) for h, s in fut.items()}}]
    for nom, on in regles.items():
        t = np.flatnonzero((on & ~on.shift(1, fill_value=False)).values)
        gard = []
        for j in t:                                    # un même épisode ne compte qu'une fois
            if not gard or j - gard[-1] >= 126: gard.append(j)
        l = {"nom": nom, "n": len(gard), "dates": ", ".join(d[j].strftime("%m/%Y") for j in gard)}
        for h, s in fut.items():
            w = s.iloc[gard].dropna()
            l[f"m{h}"], l[f"p{h}"] = float(w.median()), float((w > 0).mean())
        lig.append(l)
    return lig


def lancer(taches):
    return Parallel(n_jobs=4)(delayed(etude)(*t) for t in taches)
