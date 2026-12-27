"""Grande boucle d'amélioration : des milliers d'essais, un seul examen.

Entraînement : 4 marchés, prévisions 2000-2015. Examen A : les mêmes marchés depuis 2016.
Examen B : 5 marchés jamais vus, depuis 2016. Règle fixée avant l'examen : validé si A > 0 et si la borne basse de B > 0."""
import os
os.environ.setdefault("OMP_NUM_THREADS", "1"); os.environ.setdefault("OPENBLAS_NUM_THREADS", "1")
import json, sys, time
from pathlib import Path
import numpy as np, pandas as pd
from joblib import Parallel, delayed
from scipy.special import expit, logit
from scipy.stats import norm
import donnees as D, modele as M

ICI = Path(__file__).parent
ENTR = {"États-Unis": "sp500", "Allemagne": "dax", "Japon": "nikkei", "Royaume-Uni": "ftse"}
NEUFS = {"Hong Kong": "hsi", "Australie": "asx", "Canada": "tsx", "Suisse": "smi", "Corée": "kospi"}
SYMB = {"dax": "%5EGDAXI", "nikkei": "%5EN225", "ftse": "%5EFTSE", "hsi": "%5EHSI", "asx": "%5EAORD", "tsx": "%5EGSPTSE", "smi": "%5ESSMI", "kospi": "%5EKS11"}
QUESTIONS = [("Hausse sur 1 mois", 21, None), ("Hausse sur 3 mois", 63, None), ("Hausse sur 1 an", 252, None),
             ("Chute de 10 % dans les 3 mois", 63, .10), ("Chute de 10 % dans l'année", 252, .10)]
BLOCS = [(2000, 2003), (2004, 2007), (2008, 2011), (2012, 2015)]
VARS = [v for v in D.COLONNES + list(D.NOUVEAUX) if v != "petites_ent"] + ["creux_1an", "vol_1an", "mom_6m", "theorie", "courbe_x_credit", "calme"]
TOURS, PAR_TOUR = 40, 48


def telecharger():
    fin = int(time.time())
    from concurrent.futures import ThreadPoolExecutor
    with ThreadPoolExecutor(4) as ex:
        return [m for m in ex.map(lambda k: D._telecharger(f"{k}.json", f"https://query1.finance.yahoo.com/v8/finance/chart/{SYMB[k]}?period1=0&period2={fin}&interval=1d", 240), SYMB) if m]


def tableau(nom, macro, h, s):
    c = D.lire_yahoo(nom); r = np.log(c).diff(); x = D.indicateurs_plus(c, macro).drop(columns="petites_ent")
    x["creux_1an"] = c / c.rolling(252).max() - 1
    x["vol_1an"] = np.log(r.rolling(252).std() * 252 ** .5); x["mom_6m"] = c.pct_change(126)
    sig = np.exp(.4 * x["vol_1m"] + .3 * (x["vix"] - np.log(100)) + .3 * x["vol_1an"]) * (h / 252) ** .5
    # ce que dirait la théorie (marche au hasard) avec la volatilité du moment
    x["theorie"] = logit(np.clip(norm.cdf(.06 * h / 252 / sig) if s is None else 2 * norm.cdf(np.log(1 - s) / sig), .01, .99))
    x["courbe_x_credit"] = x["courbe"] * x["credit"]; x["calme"] = x["vol_1m"] - x["vol_1an"]
    y = M.cible_hausse(c, h) if s is None else M.cible_chute(c, h, s)
    d = x[VARS].dropna(); d = d.iloc[::5]                         # un jour sur cinq : les autres n'apportent presque rien
    pos = pd.Series(range(len(c)), c.index)
    fin = pd.Series(c.index, c.index).shift(-h).reindex(d.index)  # date où la réponse est connue
    return d.assign(_y=y.reindex(d.index), _fin=fin)


def reg_log(X, y, pen):
    """Régression logistique pénalisée (Newton), rapide."""
    A = np.c_[np.ones(len(X)), X]; w = np.zeros(A.shape[1]); w[0] = logit(np.clip(y.mean(), .01, .99))
    P = np.full(len(w), float(pen)); P[0] = 1e-6
    for _ in range(8):
        p = expit(A @ w); g = A.T @ (p - y) + P * w
        pas = np.linalg.solve((A * (p * (1 - p) + 1e-6)[:, None]).T @ A + np.diag(P), g); w -= pas
        if abs(pas).max() < 1e-5: break
    return w


def prevoir(T, cible, cols, pen, blocs, app=None):
    """Apprend sur les marchés `app` (issues connues avant le bloc), prévoit les marchés `cible`."""
    app, out = app or list(T), []
    for a, b in blocs:
        deb = pd.Timestamp(a, 1, 1)
        E = [T[m][(T[m]["_fin"] < deb) & T[m]["_y"].notna()] for m in app]
        X = np.vstack([e[cols].values for e in E]); y = np.concatenate([e["_y"].values for e in E])
        mu, sd = X.mean(0), X.std(0) + 1e-12
        w = reg_log(np.clip((X - mu) / sd, -4, 4), y, pen)
        for m in cible:
            t = cible[m]; pas = t[(t["_fin"] < deb) & t["_y"].notna()]["_y"]; te = t[(t.index.year >= a) & (t.index.year <= b)]
            if len(te) == 0 or len(pas) < 100: continue
            p = expit(w[0] + np.clip((te[cols].values - mu) / sd, -4, 4) @ w[1:])
            out.append(pd.DataFrame({"m": m, "bloc": a, "y": te["_y"].values, "base": pas.mean(), "p": p, "fin": te["_fin"].values}, te.index))
    return pd.concat(out)


def gains(o, k, lim=None):
    o = o[o["y"].notna()]
    if lim is not None: o = o[o["fin"] < lim]
    e = (o["base"] - o["y"]) ** 2; return o, e, e - (o["base"] + k * (o["p"] - o["base"]) - o["y"]) ** 2


def note(o, h, k):
    v, e, d = gains(o, k); q = d.groupby(v.index.to_period("W")).mean().values
    n, L = len(q), min(max(8, 2 * h // 5), len(q) // 4); cs = np.r_[0, np.cumsum(np.r_[q, q[:L]])]
    nb = int(np.ceil(n / L)); dep = np.random.default_rng(0).integers(0, n, (3000, nb))
    b, t = np.percentile((cs[dep + L] - cs[dep]).sum(1) / (nb * L), [2.5, 97.5])
    return {"gain": float(d.mean() / e.mean()), "bas": float(b / e.mean()), "haut": float(t / e.mean())}


def noter_candidat(T, c):
    o = prevoir(T, T, list(c[0]), c[1], BLOCS); r = []
    for k in (.25, .5, .75, 1.):
        v, e, d = gains(o, k, pd.Timestamp("2016-01-01"))
        g = (d.groupby(v["bloc"]).mean() / e.groupby(v["bloc"]).mean()).values
        r.append((float(g.mean() - .5 * g.std()), float(d.mean() / e.mean()), k))   # punit les réglages irréguliers
    return max(r)


def evoluer(T, graine):
    """Sélection façon évolution : garder les meilleurs, les modifier, recommencer."""
    r = np.random.default_rng(graine); pens = [3, 10, 30, 100, 300, 1000, 3000]; vus, hist = {}, []
    def neuf(): return (tuple(sorted(r.choice(VARS, r.integers(1, 7), replace=False))), int(r.choice(pens)))
    def muter(c, d):
        v = set(c[0]) if r.random() < .7 else set(r.permutation(sorted(set(c[0]) | set(d[0])))[:max(1, len(c[0]))])
        u = r.random()
        if u < .4 and len(v) < 8: v.add(str(r.choice(VARS)))
        elif u < .75 and len(v) > 1: v.discard(str(r.choice(sorted(v))))
        return (tuple(sorted(map(str, v))), int(r.choice(pens)) if r.random() < .3 else c[1])
    pop = [neuf() for _ in range(PAR_TOUR)]
    for _ in range(TOURS):
        for c in pop:
            if c not in vus: vus[c] = noter_candidat(T, c)
        top = sorted(vus, key=lambda c: vus[c][0], reverse=True)[:12]
        hist.append(vus[top[0]][1])
        pop = [muter(top[r.integers(12)], top[r.integers(12)]) for _ in range(PAR_TOUR - 8)] + [neuf() for _ in range(8)]
    return vus, hist


def une_question(q, macro):
    n, h, s = q; T = {m: tableau(f, macro, h, s) for m, f in ENTR.items()}; N = {m: tableau(f, macro, h, s) for m, f in NEUFS.items()}
    tous, hist = {}, None
    vus, hist = evoluer(T, 1); tous.update(vus)
    ordre = sorted(tous, key=lambda c: tous[c][0], reverse=True)[:10]
    fin = T["États-Unis"].index[-1].year; ex = [(a, min(a + 1, fin)) for a in range(2016, fin + 1, 2)]
    # moyenne des 10 meilleurs : plus stable qu'un seul gagnant
    def moy(cible, blocs):
        l = [prevoir(T, cible, list(c[0]), c[1], blocs) for c in ordre]; o = l[0].copy()
        o["p"] = np.mean([x["base"] + tous[c][2] * (x["p"] - x["base"]) for x, c in zip(l, ordre)], 0); return o
    A, B = moy(T, ex), moy(N, ex)
    freq = pd.Series([v for c in ordre for v in c[0]]).value_counts()
    return {"nom": n, "h": h, "seuil": s, "essais": len(tous), "histoire": hist, "entrainement": note(moy(T, BLOCS), h, 1.),
            "examen_a": note(A, h, 1.), "examen_b": note(B, h, 1.), "pays": {m: float(gains(g, 1.)[2].mean() / gains(g, 1.)[1].mean()) for m, g in pd.concat([A, B]).groupby("m")},
            "equipe": [{"cols": list(c[0]), "pen": c[1], "dose": tous[c][2]} for c in ordre], "favoris": [str(v) for v in freq.index[:5]]}


def main():
    print("alertes", telecharger()); macro = D.charger_macro(); t = time.time()
    r = Parallel(n_jobs=5)(delayed(une_question)(q, macro) for q in QUESTIONS)
    for q in r: q["valide"] = q["examen_a"]["gain"] > 0 and q["examen_b"]["bas"] > 0
    (ICI / "boucle.json").write_text(json.dumps({"date": time.strftime("%Y-%m-%d"), "questions": r}, ensure_ascii=False, indent=1))
    f = lambda g: f"{g['gain']:+.1%} [{g['bas']:+.1%} ; {g['haut']:+.1%}]"
    for q in r:
        print(f"## {q['nom']} | {q['essais']} essais | entraînement {f(q['entrainement'])} | A {f(q['examen_a'])} | B {f(q['examen_b'])} | validé {q['valide']}")
        print("   favoris", q["favoris"], "| progrès", [round(v, 3) for v in q["histoire"][::10]], "|", {k: round(v, 3) for k, v in q["pays"].items()})
    print(round(time.time() - t), "s")


if __name__ == "__main__":
    import boucle          # relu comme module, pour que les processus parallèles le retrouvent
    boucle.main()
