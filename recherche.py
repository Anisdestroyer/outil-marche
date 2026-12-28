"""Méthodes issues de la recherche, choisies sur 2005-2015, jugées une seule fois sur 2016-2026 avec des actions neuves.

A. fourchettes qui se corrigent seules (Gibbs et Candès, 2021)   B. risque de chute avec signes de déclin (Campbell, Hilscher, Szilagyi, 2008)
C. durée d'apprentissage (Audrino et Chassot, 2024)               D. liens de chaque action avec l'IA, le pétrole, les taux…"""
import os
os.environ.setdefault("OMP_NUM_THREADS", "1"); os.environ.setdefault("OPENBLAS_NUM_THREADS", "1")
import json, sys
import numpy as np, pandas as pd
from joblib import Parallel, delayed
import donnees as D, actions as A, entrainement_actions as X

# grandes valeurs du début des années 2000, gagnantes ou perdantes, jamais utilisées avant cet examen
NEUVES = ("MMM AXP ABT AMGN BMY CL CVS DD DUK EMR EXC FDX GD GILD HIG WFC MS MET USB RTX SO TGT UNP UPS WY BIIB EBAY IP AES ALL AEP ETR WMB BK COF DVN FCX NOC LOW NSC MDT "
          "VOW3.DE BAYN.DE ALV.DE MUV2.DE DTE.DE HEI.DE RWE.DE EOAN.DE HEN3.DE PUB.PA AC.PA ACA.PA SW.PA ULVR.L HSBA.L RIO.L GSK.L DGE.L BATS.L TSCO.L PRU.L AAL.L PHIA.AS INGA.AS AGN.AS HEIA.AS "
          "BBVA.MC SAN.MC REP.MC UBSG.SW ROG.SW ENEL.MI ISP.MI").split()
FACTEURS = {"SMH": "les puces et l'IA", "CL=F": "le pétrole", "TLT": "les taux longs", "GC=F": "l'or", "FXI": "la Chine", "ITA": "la défense", "XLF": "les banques", "EURUSD=X": "l'euro face au dollar"}
JEUX = {"agitation": ["v252"], "agitation longue": ["v63", "v252", "v1000"], "+ peur": ["v63", "v252", "v1000", "vix"], "+ mauvaise année": ["v63", "v252", "v1000", "vix", "an1"], "+ creux": ["v63", "v252", "v1000", "vix", "creux", "creux5"],
        "+ déclin": ["v63", "v252", "v1000", "vix", "an1", "creux", "creux5", "an3"], "tout": ["v21", "v63", "v252", "v1000", "vix", "an1", "creux", "creux5", "an3", "marche"]}
LIM = np.log(.8)


def table(t, g, ctx, h, monde):
    T = X.lignes(t, g, ctx, h)
    if T is None: return None
    d = A.lire(t); c = np.log(d.c); m = monde.reindex(d.index, method="ffill")
    s = pd.DataFrame({"an1": (c - c.shift(252)) - (m - m.shift(252)), "an3": (c - c.shift(756)) - (m - m.shift(756)), "creux5": c - c.rolling(1260, min_periods=252).max(), "jour": d.index}, index=d.index)
    # X.lignes garde une séance sur 5 à partir de la 252e : mêmes dates ici
    T = X.lignes(t, g, ctx, h, brut=True).join(s).dropna(); return T.iloc[::2]


def logit(Z, y, pen):
    b = np.zeros(Z.shape[1]); b[0] = np.log(y.mean() / (1 - y.mean())); P = pen * np.eye(len(b)); P[0, 0] = 0
    for _ in range(12):
        p = 1 / (1 + np.exp(-Z @ b)); g = Z.T @ (y - p) - P @ b; H = (Z * (p * (1 - p))[:, None]).T @ Z + P; s = np.linalg.solve(H, g); b += s
        if np.abs(s).max() < 1e-6: break
    return b


def chute(T, app, cols, fen, ans):
    p = np.full(len(T), np.nan); Z = np.c_[np.ones(len(T)), T[cols].values]; y = (T.bas.values <= LIM).astype(float); an, fin = T.an.values, T.fin.values
    for a in ans:
        tr = app & (fin < a) & (an >= a - fen); te = an == a
        if tr.sum() > 500 and te.any(): p[te] = 1 / (1 + np.exp(-Z[te] @ logit(Z[tr], y[tr], 10.)))
    return p


def corriger(T, sig, app, ans, gamma, h):
    """Fourchette 80 % : quantiles des écarts passés, puis niveaux déplacés chaque mois selon les erreurs déjà connues."""
    z = T.r.values / sig; mois = T.mois.values; fin, an = T.fin.values, T.an.values; b = np.full(len(T), np.nan); u = b.copy(); lo, hi = .1, .1; ret = int(np.ceil(h / 21)) + 1; err = {}
    for a in ans:
        ref = np.sort(z[app & (fin < a)])
        for k in np.unique(mois[an == a]):
            if gamma and k - ret in err: lo, hi = np.clip(lo + gamma * (.1 - err[k - ret][0]), .005, .3), np.clip(hi + gamma * (.1 - err[k - ret][1]), .005, .3)
            te = mois == k; b[te], u[te] = np.quantile(ref, lo) * sig[te], np.quantile(ref, 1 - hi) * sig[te]
            j = te & app; err[k] = ((T.r.values[j] < b[j]).mean(), (T.r.values[j] > u[j]).mean()) if j.any() else (.1, .1)
    return b, u


def tirage(num, den, mois):
    g = pd.DataFrame({"a": num, "b": den, "m": mois}).groupby("m").sum().values; n = len(g); nb = -(-n // 12); rng = np.random.default_rng(0)
    x = [1 - s[0] / s[1] for s in (g[(rng.integers(0, n, nb)[:, None] + np.arange(12)).ravel()[:n] % n].sum(0) for _ in range(1000))]
    return {"gain": float(1 - g[:, 0].sum() / g[:, 1].sum()), "bas": float(np.quantile(x, .025)), "haut": float(np.quantile(x, .975))}


def une_duree(h):
    ctx = A.contexte_marche(); monde = np.log(D.lire_yahoo("monde")); m = next(r for r in json.loads((A.ICI / "actions.json").read_text())["durees"] if r["h"] == h)
    L = [(f["t"], 0) for f in A.fiches()] + [(t, 0) for t in A.DECHUES] + [(t, 1) for t in NEUVES]
    T = pd.concat([x for t, g in L if (x := table(t, g, ctx, h, monde)) is not None and len(x)], ignore_index=True); tous = sorted(set(sum(JEUX.values(), [])) | set(m["cols"]))
    ref = T[T.an < 2000]; T[tous] = (T[tous] - ref[tous].mean()) / ref[tous].std(); app = (T.g == 0).values; dev, exa = range(2005, 2016), range(2016, int(T.an.max()) + 1); D_, E_ = T.an.between(2005, 2015).values & app & (T.fin < 2016).values, (T.an >= 2016).values & ~app
    y = (T.bas <= LIM).astype(float).values; out = {"h": h, "neuves": int(T.t[E_].nunique()), "cas": int(E_.sum())}
    # B et C : risque de chute
    R = {(j, f): chute(T, app, c, f, dev) for j, c in JEUX.items() for f in (99, 10, 5)}; sc = {k: float(((p - y)[D_] ** 2).mean()) for k, p in R.items()}; k = min(sc, key=sc.get)
    sig = np.full(len(T), np.nan); ix = [A.INDICES.index(c) for c in m["cols"]]; Z = np.c_[np.ones(len(T)), T[m["cols"]].values]; F = T.fin.values
    for a in range(2005, exa[-1] + 1):
        tr = app & (F < a); P = m["pen"] * np.eye(Z.shape[1]); P[0, 0] = 0; te = T.an.values == a; sig[te] = np.exp(Z[te] @ np.linalg.solve(Z[tr].T @ Z[tr] + P, Z[tr].T @ T.y.values[tr])) * (h / 252) ** .5
    def actuel(ans):
        p = np.full(len(T), np.nan)
        for a in ans:
            tr = app & (F < a) & (T.an.values >= 2005); te = T.an.values == a
            if tr.sum() > 500: zb = np.sort(T.bas.values[tr] / sig[tr]); p[te] = np.searchsorted(zb, LIM / sig[te]) / len(zb)
        return p
    p1, p0 = chute(T, app, JEUX[k[0]], k[1], exa), actuel(exa); base = np.full(len(T), np.nan)
    for a in exa: base[T.an.values == a] = y[app & (F < a)].mean()
    b = lambda p: (p - y)[E_] ** 2; mo = T.mois.values[E_]; dec = E_ & (T.creux5.values < T.creux5[E_].quantile(.2))
    out["chute"] = {"choix": list(k), "essais": len(R), "vs_actuel": tirage(b(p1), b(p0), mo), "vs_base": tirage(b(p1), b(base), mo), "actuel_vs_base": tirage(b(p0), b(base), mo),
                    "declin": {"annonce_avant": float(p0[dec].mean()), "annonce": float(p1[dec].mean()), "arrive": float(y[dec].mean())}, "calib": [[float(p1[s].mean()), float(y[s].mean()), int(s.sum())] for lo, hi in ((0, .1), (.1, .2), (.2, .3), (.3, .45), (.45, 1)) for s in [E_ & (p1 >= lo) & (p1 < hi)] if s.sum() > 100]}
    # A : fourchettes qui se corrigent
    ok = T.an.values >= 2005; T2, s2, a2 = T[ok].reset_index(drop=True), sig[ok], app[ok]; W = lambda q, s: X.penalite(q[0][s], q[1][s], T2.r.values[s])
    d2 = T2.an.between(2008, 2015).values & a2 & (T2.fin < 2016).values; e2 = (T2.an >= 2016).values & ~a2; G = {g: corriger(T2, s2, a2, range(2008, exa[-1] + 1), g, h) for g in (0, .01, .03, .1, .2)}
    g = min(G, key=lambda g: W(G[g], d2).mean()); cv = lambda q: float(((T2.r.values >= q[0]) & (T2.r.values <= q[1]))[e2].mean()); pa = lambda q: float(np.std([((T2.r.values >= q[0]) & (T2.r.values <= q[1]))[e2 & (T2.an.values == a)].mean() for a in exa if (e2 & (T2.an.values == a)).any()]))
    out["fourchette"] = {"gamma": g, "dev": {str(q): float(W(G[q], d2).mean()) for q in G}, "couverture_avant": cv(G[0]), "couverture": cv(G[g]), "irregularite_avant": pa(G[0]), "irregularite": pa(G[g]), "vs_actuel": tirage(W(G[g], e2), W(G[0], e2), T2.mois.values[e2])}
    # réglages finaux du risque de chute
    c = JEUX[k[0]]; tr = (T.an >= T.an.max() - k[1]).values; w = logit(np.c_[np.ones(tr.sum()), T.loc[tr, c].values], y[tr], 10.)
    out["final"] = {"cols": c, "w0": float(w[0]), "w": w[1:].tolist(), "mu": ref[c].mean().tolist(), "sd": ref[c].std().tolist()}
    return out


def semaines(t):
    d = A.lire(t); s = np.log(d.c if t not in ("EURUSD=X",) else d.brut).groupby(pd.Grouper(freq="W-FRI")).last(); return s.diff()


def facteurs(L=FACTEURS):
    m = np.log(D.lire_yahoo("sp500")).groupby(pd.Grouper(freq="W-FRI")).last().diff(); F = pd.concat({"marche": m, **{f: semaines(f) for f in L}}, axis=1, sort=True); return F


def liens(y, F, fin=None, n=156):
    """Sensibilité au marché, puis à chaque facteur une fois le marché retiré. Ramenée vers 0 selon le bruit."""
    J = pd.concat([y.rename("y"), F], axis=1, sort=True).loc[:fin].dropna(subset=["y", "marche"]).tail(n)
    if len(J) < 100: return None
    v = J.marche.var(); bm = J.y.cov(J.marche) / v; e = J.y - bm * J.marche; out = {"marche": (bm, bm / (e.std() / J.marche.std() / len(J) ** .5))}
    for f in F.columns[1:]:
        x = J[f] - J[f].cov(J.marche) / v * J.marche; k = x.notna()
        if k.sum() < 100: continue
        b = e[k].cov(x[k]) / x[k].var(); se = (e[k] - b * x[k]).std() / x[k].std() / k.sum() ** .5; out[f] = (b * b * b / (b * b + se * se), b / se)
    return out


def verifier_liens():
    """Les liens mesurés avant un choc disent-ils qui souffre pendant le choc ? Semaines extrêmes de chaque facteur depuis 2010."""
    F = facteurs(); L = [f["t"] for f in A.fiches()] + NEUVES; Y = {}
    for t in L:
        try: Y[t] = semaines(t)
        except Exception: pass
    out = {}
    for f in ("SMH", "CL=F", "TLT", "FXI"):
        r = F[f] - F[f].rolling(156).cov(F.marche) / F.marche.rolling(156).var() * F.marche; s = r.loc["2010":].dropna(); S = s[s <= s.quantile(.02)].index; c = []
        for d in S:
            P = []
            for t, y in Y.items():
                if d not in y.index or np.isnan(y[d]): continue
                l = liens(y, F, d - pd.Timedelta(days=7))
                if l and f in l: P.append((l[f][0] * r[d], y[d] - l["marche"][0] * F.marche[d]))
            P = np.array(P)
            if len(P) > 50: c.append((np.corrcoef(P.T)[0, 1], P[P[:, 0] <= np.quantile(P[:, 0], .1), 1].mean(), P[:, 1].mean()))
        c = np.array(c); out[f] = {"semaines": len(c), "correlation": float(c[:, 0].mean()), "positives": float((c[:, 0] > 0).mean()), "exposees": float(c[:, 1].mean()), "toutes": float(c[:, 2].mean())}
    return out


if __name__ == "__main__":
    print("échecs", A.telecharger(NEUVES + list(FACTEURS)))
    R = Parallel(4)([delayed(verifier_liens)()] + [delayed(une_duree)(h) for h in A.HORIZONS])
    json.dump({"liens": R[0], "durees": R[1:]}, open(A.ICI / "recherche.json", "w"), ensure_ascii=False, indent=1)
    print(json.dumps(R[0], indent=0, ensure_ascii=False))
    for r in R[1:]:
        r = {k: v for k, v in r.items() if k != "final"}; print(json.dumps(r, ensure_ascii=False, default=float))
