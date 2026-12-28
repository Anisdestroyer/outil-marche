"""Entraînement sur les actions : risque et fourchettes, pas le sens.

Choix sur 2000-2015 avec une action sur deux ; examen unique sur 2016-2026 avec les autres et d'anciennes vedettes déchues."""
import os
os.environ.setdefault("OMP_NUM_THREADS", "1"); os.environ.setdefault("OPENBLAS_NUM_THREADS", "1")
import itertools, json, sys
import numpy as np, pandas as pd
from joblib import Parallel, delayed
import actions as A

PEN = (1, 100, 3000, 30000); PAS = 5; Q = np.r_[.002, .005, np.arange(.01, 1, .01), .995, .998]
REF = ["v252"]                                    # référence simple : l'agitation de l'année passée


def lignes(t, groupe, ctx, h, brut=False):
    try: d = A.lire(t)
    except Exception: return None
    X = A.mesures(d, *ctx); r = np.log(d.c).diff(); c = np.log(d.c)
    X["y"] = np.log((r.rolling(h).std() * 252 ** .5).clip(lower=.03)).shift(-h)
    X["r"] = c.shift(-h) - c; X["bas"] = c[::-1].rolling(h).min()[::-1].shift(-1) - c
    fin = pd.Series(d.index, d.index).shift(-h); X["fin"] = fin.dt.year; X["an"] = X.index.year; X["mois"] = X.index.year * 12 + X.index.month; X["g"], X["t"] = groupe, t
    X = X.iloc[252::PAS]; return X if brut else X.dropna()


def base(h, ctx, groupes):
    return pd.concat([x for t, g in groupes.items() if (x := lignes(t, g, ctx, h)) is not None], ignore_index=True)


def blocs(T, cle):
    """Sommes par année : la régression sur n'importe quel sous-ensemble devient instantanée."""
    Z = np.c_[np.ones(len(T)), T[A.INDICES].values]; y = T.y.values; k = T[cle].values
    return {int(a): (Z[m].T @ Z[m], Z[m].T @ y[m], y[m] @ y[m], m.sum()) for a in np.unique(k) for m in [k == a]}


def poids(S, ix, pen):
    P = pen * np.eye(len(ix)); P[0, 0] = 0
    return np.linalg.solve(S[0][np.ix_(ix, ix)] + P, S[1][ix])


def cumul(app, a):
    l = [v for k, v in app.items() if k < a]; return [sum(x[i] for x in l) for i in range(3)]


def essais(app, tst, ans):
    C = {a: cumul(app, a) for a in ans}; n = len(A.INDICES); out = []
    for k in range(1, n + 1):
        for c in itertools.combinations(range(1, n + 1), k):
            ix = np.r_[0, c]
            for pen in PEN:
                e = N = 0
                for a in ans:
                    w = poids(C[a], ix, pen); G, b, yy, m = tst[a]; e += yy - 2 * w @ b[ix] + w @ G[np.ix_(ix, ix)] @ w; N += m
                out.append((e / N, k, c, pen))
    return out


def predire(T, app, cols, pen, ans):
    ix = np.r_[0, [A.INDICES.index(c) + 1 for c in cols]]; Z = np.c_[np.ones(len(T)), T[A.INDICES].values][:, ix]; p = np.full(len(T), np.nan)
    for a in ans:
        m = T.an.values == a; p[m] = Z[m] @ poids(cumul(app, a), ix, pen)
    return p


def penalite(b, u, r): return (u - b) + 10 * np.clip(b - r, 0, None) + 10 * np.clip(r - u, 0, None)


def ecart_marche(h):
    """Les titres suivis aujourd'hui sont des gagnants : on remplace leur hausse moyenne par celle du marché mondial."""
    import donnees as D
    c = np.log(D.lire_yahoo("monde")); r = (c.shift(-h) - c).dropna(); return r + .02 * h / 252      # dividendes ≈ 2 % par an


def une_duree(h):
    ctx = A.contexte_marche(); L = [f["t"] for f in A.fiches()]
    T = base(h, ctx, {**{t: i % 2 for i, t in enumerate(L)}, **{t: 2 for t in A.DECHUES}})
    mu, sd = T.loc[T.an < 2000, A.INDICES].mean(), T.loc[T.an < 2000, A.INDICES].std(); brut = T[A.INDICES].copy(); T[A.INDICES] = (T[A.INDICES] - mu) / sd
    a0, dev, exa = T[T.g == 0], range(2000, 2016), range(2016, int(T.an.max()) + 1)
    # mise au point : on s'arrête à fin 2015, réponses comprises
    d = a0[a0.fin < 2016]; app, tst = blocs(d, "fin"), blocs(d, "an"); R = essais(app, tst, dev); mieux = min(R)
    simple = min(x for x in R if x[1] <= 4 and x[0] <= mieux[0] * 1.005) if any(x[1] <= 4 and x[0] <= mieux[0] * 1.005 for x in R) else min((x for x in R if x[0] <= mieux[0] * 1.005), key=lambda x: (x[1], x[0]))
    cols, pen = [A.INDICES[i - 1] for i in simple[2]], simple[3]
    app = blocs(a0, "fin"); T["p"] = predire(T, app, cols, pen, range(2000, exa[-1] + 1)); T["p0"] = predire(T, app, REF, 1, range(2000, exa[-1] + 1))
    ref_dev = min(x for x in R if x[2] == (A.INDICES.index("v252") + 1,))[0]
    # fourchettes : écarts passés des actions d'entraînement, rapportés au risque prévu, recentrés sur le marché
    M = ecart_marche(h); rac = (h / 252) ** .5; T = T[T.an >= 2000].reset_index(drop=True)
    for n in ("b", "u", "b0", "u0", "chute", "chute0", "perte", "perte0"): T[n] = np.nan
    s, s0 = np.exp(T.p) * rac, np.exp(T.p0) * rac; ap = (T.g == 0).values; lim = np.log(.8)
    for a in exa:
        tr = ap & (T.fin.values < a); te = T.an.values == a; m = M[M.index.year < a - 1].mean(); dr = T.r[tr].mean() - m
        for sig, suf, mod in ((s, "", True), (s0, "0", False)):
            z = ((T.r[tr] - dr) / sig[tr]).values; q = np.quantile(z, [.1, .9]); T.loc[te, "b" + suf] = q[0] * sig[te]; T.loc[te, "u" + suf] = q[1] * sig[te]
            zb = np.sort((T.bas[tr] / sig[tr]).values); zs = np.sort(z)
            T.loc[te, "chute" + suf] = np.searchsorted(zb, lim / sig[te]) / len(zb); T.loc[te, "perte" + suf] = np.searchsorted(zs, 0) / len(zs)
        T.loc[te, "chute_base"] = (T.bas[tr] <= lim).mean()
    E = T[(T.an >= 2016)]; res = {}
    for nom, m in (("Actions jamais vues", E.g == 1), ("Anciennes vedettes déchues", E.g == 2), ("Actions d'entraînement", E.g == 0)):
        e = E[m]; arr = (e.bas <= lim).astype(float); br = lambda p: (p - arr) ** 2
        g = pd.DataFrame({"m": br(e.chute), "b": br(e.chute_base), "a": br(e.chute0), "w": penalite(e.b, e.u, e.r), "w0": penalite(e.b0, e.u0, e.r), "v": (e.y - e.p) ** 2, "v0": (e.y - e.p0) ** 2}).groupby(e.mois).agg("sum")
        # tirage par blocs de 12 mois consécutifs : les actions bougent ensemble, les compter séparément serait tricher
        rng = np.random.default_rng(0); V = g.values; n = len(V); nb = -(-n // 12)
        B = np.array([V[(rng.integers(0, n, nb)[:, None] + np.arange(12)).ravel()[:n] % n].sum(0) for _ in range(1000)]); tot = V.sum(0)
        def gain(i, j): x = 1 - B[:, i] / B[:, j]; return {"gain": 1 - tot[i] / tot[j], "bas": float(np.quantile(x, .025)), "haut": float(np.quantile(x, .975))}
        cal = [{"n": int(k.sum()), "prevu": float(e.chute[k].mean()), "reel": float(arr[k].mean())} for lo, hi in ((0, .1), (.1, .2), (.2, .35), (.35, .5), (.5, 1.01)) for k in [(e.chute >= lo) & (e.chute < hi)] if k.sum() > 200]
        res[nom] = {"titres": int(e.t.nunique()), "cas": len(e), "couverture": float(((e.r >= e.b) & (e.r <= e.u)).mean()), "sous": float((e.r < e.b).mean()), "sur": float((e.r > e.u).mean()), "couverture_simple": float(((e.r >= e.b0) & (e.r <= e.u0)).mean()),
                    "chute_vs_base": gain(0, 1), "chute_vs_an": gain(0, 2), "fourchette_vs_an": gain(3, 4), "agitation_vs_an": gain(5, 6), "calib": cal}
    # réglage final : tous les titres, toutes les années ; le réglage appris n'est gardé que s'il a réussi l'examen
    valide = res["Actions jamais vues"]["agitation_vs_an"]["bas"] > 0; appris = cols
    if not valide: cols, pen = REF, 1
    F = blocs(T[T.y.notna()], "fin"); S = cumul(F, 9999); ix = np.r_[0, [A.INDICES.index(c) + 1 for c in cols]]; w = poids(S, ix, pen)
    sig = np.exp(np.c_[np.ones(len(T)), T[A.INDICES].values][:, ix] @ w) * rac; dr = T.r.mean() - M.mean()
    return {"h": h, "essais": len(R), "cols": cols, "pen": pen, "appris": appris, "valide": valide, "mise_au_point": 1 - simple[0] / ref_dev, "meilleur_brut": 1 - mieux[0] / ref_dev, "examen": res,
            "w0": float(w[0]), "w": w[1:].tolist(), "mu": mu[cols].tolist(), "sd": sd[cols].tolist(), "q": Q.round(3).tolist(), "z": np.quantile((T.r - dr) / sig, Q).round(4).tolist(), "zb": np.quantile(T.bas / sig, Q).round(4).tolist()}


if __name__ == "__main__":
    R = Parallel(3)(delayed(une_duree)(h) for h in A.HORIZONS)
    json.dump({"durees": R}, open(A.ICI / "actions.json", "w"), ensure_ascii=False, indent=1)
    for r in R:
        print("\n==", A.HORIZONS[r["h"]], r["essais"], "essais ->", r["cols"], r["pen"], f"mise au point {r['mise_au_point']:+.1%} (meilleur {r['meilleur_brut']:+.1%})")
        for n, e in r["examen"].items():
            f = lambda k: "{gain:+.1%} [{bas:+.1%};{haut:+.1%}]".format(**e[k])
            print(f"  {n:28} {e['titres']} titres {e['cas']} cas | dedans {e['couverture']:.0%} (sous {e['sous']:.0%}, sur {e['sur']:.0%}) | chute/base {f('chute_vs_base')} | chute/an {f('chute_vs_an')} | fourch/an {f('fourchette_vs_an')} | agit/an {f('agitation_vs_an')}")
            print("     ", [(c["n"], round(c["prevu"], 2), round(c["reel"], 2)) for c in e["calib"]])
