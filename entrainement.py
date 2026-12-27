"""Entraînement par l'erreur : prédire, vérifier, comprendre, corriger.

Réglages choisis UNIQUEMENT sur 2000-2015. L'examen 2016 → aujourd'hui est passé une fois, avec le réglage déjà choisi."""
import os
os.environ.setdefault("OMP_NUM_THREADS", "1"); os.environ.setdefault("OPENBLAS_NUM_THREADS", "1")
import json
from pathlib import Path
import numpy as np, pandas as pd
from joblib import Parallel, delayed
from sklearn.ensemble import HistGradientBoostingClassifier
from sklearn.linear_model import LogisticRegression
import donnees as D, modele as M

FIN_DEV = 2015
V, N = D.COLONNES, list(D.NOUVEAUX)
CORRIGE = [c for c in V if c not in ("incertitude", "geo")] + ["incertitude_rel", "geo_rel"]
LISTES = {
    "de départ": V,
    "indices politiques corrigés": CORRIGE,
    "avec les 9 nouveaux": CORRIGE + N[2:],
    "peur seule": ["vix", "vol_1m", "peur_exces", "vix_1m"],
    "peur et tendance": ["vix", "vol_1m", "mom_12m", "ecart_mm200"],
    "santé de l'économie": ["courbe", "credit", "chomage_hebdo", "permis", "moral"],
    "l'essentiel": ["vix", "ecart_mm200", "credit", "courbe", "chomage_hebdo", "cherete", "petrole", "incertitude_rel"],
}
TOURS = [("1. Modèle de départ", ["de départ"], [100], [1.]),
         ("2. Moins sûr de lui", ["de départ"], [100, 1000, 10000], [.25, .5, 1.]),
         ("3. Indices politiques corrigés", ["indices politiques corrigés"], [100, 1000, 10000], [.25, .5, 1.]),
         ("4. Nouveaux indicateurs", ["avec les 9 nouveaux"], [100, 1000, 10000], [.25, .5, 1.]),
         ("5. Moins d'indicateurs, mieux choisis", ["peur seule", "peur et tendance", "santé de l'économie", "l'essentiel"], [100, 1000, 10000], [.25, .5, 1.]),
         ("6. Arbres de décision", ["l'essentiel", "avec les 9 nouveaux"], ["arbres"], [.25, .5, 1.])]
QUESTIONS = [("Hausse sur 1 mois", 21, None), ("Hausse sur 3 mois", 63, None), ("Hausse sur 1 an", 252, None),
             ("Chute de 10 % dans les 3 mois", 63, .10), ("Chute de 10 % dans l'année", 252, .10)]


def apprendre(X, y, force):
    m, s = X.mean(0), X.std(0) + 1e-12
    f = lambda A: np.clip((A - m) / s, -4, 4)
    c = (HistGradientBoostingClassifier(max_iter=60, learning_rate=.05, max_leaf_nodes=4, min_samples_leaf=100, l2_regularization=50, early_stopping=False, random_state=0)
         if force == "arbres" else LogisticRegression(alpha=force, max_iter=500))
    c.fit(f(X), y)
    return lambda A: c.predict_proba(f(A))[:, 1]


def prevoir(x, y, h, cols, force, debut, fin):
    """Année par année, sur le passé dont l'issue est déjà connue."""
    an, Y, X, sorties = x.index.year.values, y.reindex(x.index).values, x[cols].values, []
    for a in range(debut, fin + 1):
        te = np.flatnonzero(an == a); tr = np.arange(0, max(te[0] - h, 0)); tr = tr[~np.isnan(Y[tr])]
        b = Y[tr].mean()
        p = np.full(len(te), b) if min(Y[tr].sum(), (1 - Y[tr]).sum()) < 50 else apprendre(X[tr], Y[tr], force)(X[te])
        sorties.append(pd.DataFrame({"y": Y[te], "base": b, "p": p}, x.index[te]))
    return pd.concat(sorties)


def note(o, h, k, coupe=None):
    v = o.dropna()
    if coupe is not None: v = v[:-h] if len(v) > h else v   # l'issue doit tomber avant la période d'examen
    e = (v["base"] - v["y"]) ** 2
    d = (e - (v["base"] + k * (v["p"] - v["base"]) - v["y"]) ** 2).values
    b, t = M.intervalle(d, h)
    return {"gain": float(d.mean() / e.mean()), "bas": float(b / e.mean()), "haut": float(t / e.mean())}


def essai(x, y, h, liste, force):
    return prevoir(x, y, h, LISTES[liste], force, 2000, FIN_DEV)


def entrainer(c, macro):
    x = D.indicateurs_plus(c, macro).dropna()
    cible = {n: M.cible_hausse(c, h) if s is None else M.cible_chute(c, h, s) for n, h, s in QUESTIONS}
    paires = sorted({(l, str(f)) for _, ls, fs, _ in TOURS for l in ls for f in fs})
    conv = lambda f: f if f == "arbres" else int(f)
    tout = [(n, h, l, conv(f)) for n, h, _ in QUESTIONS for l, f in paires]
    res = dict(zip(tout, Parallel(n_jobs=4)(delayed(essai)(x, cible[n], h, l, f) for n, h, l, f in tout)))
    sortie = []
    for n, h, s in QUESTIONS:
        tours, meilleur = [], None
        for nom, ls, fs, ks in TOURS:
            c_ = [(note(res[(n, h, l, f)], h, k, 1), l, f, k) for l in ls for f in fs for k in ks]
            b = max(c_, key=lambda z: z[0]["gain"])
            tours.append({"tour": nom, **b[0], "liste": b[1], "force": b[2], "dose": b[3], "essais": len(c_)})
            if meilleur is None or b[0]["gain"] > meilleur[0]["gain"]: meilleur = b
        sortie.append({"nom": n, "h": h, "seuil": s, "tours": tours, "choix": {"liste": meilleur[1], "force": meilleur[2], "dose": meilleur[3], **meilleur[0]}})
    return x, cible, sortie


def examen(x, cible, e):
    ch = e["choix"]; o = prevoir(x, cible[e["nom"]], e["h"], LISTES[ch["liste"]], ch["force"], FIN_DEV + 1, x.index[-1].year)
    e["examen"] = note(o, e["h"], ch["dose"])
    dep = prevoir(x, cible[e["nom"]], e["h"], LISTES["de départ"], 100, FIN_DEV + 1, x.index[-1].year)
    e["examen_depart"] = note(dep, e["h"], 1.)
    o["final"] = o["base"] + ch["dose"] * (o["p"] - o["base"])
    return e, o


# Causes connues des grandes baisses (faits d'histoire, écrits à la main ; mois du sommet)
CAUSES = {"2000-03": ("Éclatement de la bulle internet", "La cherté des actions"), "2002-01": ("Suite de la bulle internet, scandales comptables", "La confiance dans les comptes des entreprises"),
          "2007-10": ("Crise des subprimes puis faillite de Lehman", "La dette cachée dans les banques"), "2010-04": ("Crise de la dette grecque", "La dette des États européens"),
          "2011-04": ("Dette européenne et perte du triple A américain", "Le bras de fer politique sur la dette américaine"), "2015-05": ("Ralentissement chinois et dévaluation du yuan", "L'économie chinoise"),
          "2015-11": ("Chute du pétrole et craintes sur la Chine", "L'économie chinoise"), "2018-01": ("Débouclage brutal de paris sur le calme du marché", "Le trop grand calme : tout le monde pariait du même côté"),
          "2018-09": ("Hausse des taux de la Fed et guerre commerciale", "Les droits de douane"), "2020-02": ("Pandémie de Covid-19", "Rien : aucun indicateur économique ne voit un virus"),
          "2022-01": ("Inflation, hausses de taux, guerre en Ukraine", "La vitesse des hausses de taux à venir"), "2023-07": ("Remontée des taux longs", "Le retour de taux élevés pour longtemps"),
          "2002-08": ("Suite de la bulle internet", "Déjà en alerte : la baisse était en cours"), "2002-11": ("Suite de la bulle internet, guerre d'Irak en vue", "Déjà en alerte : la baisse était en cours"),
          "2009-01": ("Suite de la crise financière", "Déjà en alerte : la baisse était en cours"),
          "2026-10": ("Chute des valeurs de l'IA, doutes sur Nvidia et craintes sur les taux", "Le poids énorme de quelques valeurs d'IA dans l'indice"), "2025-02": ("Annonce de droits de douane massifs", "Une décision politique, prise en quelques jours")}


def baisses(c, seuil=.10):
    """Grandes baisses : du sommet au creux, tant que l'ancien sommet (ou +20 % depuis le creux) n'est pas repris."""
    out, som, creux, en = [], c.index[0], None, False
    for d, v in c.items():
        if not en:
            if v >= c[som]: som = d
            elif v / c[som] - 1 <= -seuil: en, creux = True, d
        else:
            if v < c[creux]: creux = d
            if v >= c[som] or v / c[creux] - 1 >= .20:
                out.append((som, creux, float(c[creux] / c[som] - 1))); som, en = d, False
    if en: out.append((som, creux, float(c[creux] / c[som] - 1)))
    return out


def lecon(c, x, cible, e):
    """Le modèle retenu avait-il vu venir chaque grande baisse ? Et combien de fausses alertes ?"""
    ch = e["choix"]
    o = prevoir(x, cible[e["nom"]], e["h"], LISTES[ch["liste"]], ch["force"], 2000, x.index[-1].year)
    p = o["base"] + ch["dose"] * (o["p"] - o["base"])
    alerte = p >= 1.5 * o["base"]
    l = []
    for s, t, prof in baisses(c.loc["2000":]):
        i = p.index.searchsorted(s); apres = alerte.iloc[i:p.index.searchsorted(t) + 1]
        j = apres[apres].index
        perdu = float(c[j[0]] / c[s] - 1) if len(j) else None
        cause, oubli = CAUSES.get(s.strftime("%Y-%m"), ("À analyser", "À analyser"))
        l.append({"sommet": s.strftime("%m/%Y"), "creux": t.strftime("%m/%Y"), "baisse": prof, "p": float(p.iloc[i]), "base": float(o["base"].iloc[i]),
                  "vu": bool(alerte.iloc[i]), "perdu": perdu, "cause": cause, "oubli": oubli})
    v = o.loc["2016":].dropna().index; a, y = alerte[v], o["y"][v]      # sur l'examen seulement
    return {"episodes": l, "part_alerte": float(a.mean()), "juste": float(y[a].mean()), "hors_alerte": float(y[~a].mean())}


def main():
    c = D.lire_yahoo("sp500")
    x, cible, res = entrainer(c, D.charger_macro())
    for e in res: examen(x, cible, e)
    r = {"date": str(x.index[-1].date()), "essais": sum(t["essais"] for t in res[0]["tours"]) * len(res), "questions": res,
         "lecon": lecon(c, x, cible, next(e for e in res if e["seuil"] and e["h"] == 63))}
    (Path(__file__).parent / "entrainement.json").write_text(json.dumps(r, ensure_ascii=False, indent=1))
    return r


if __name__ == "__main__":
    D.telecharger_tout(); r = main()
    f = lambda t: f"{t['gain']:+.1%} [{t['bas']:+.1%} ; {t['haut']:+.1%}]"
    print(r["essais"], "réglages essayés")
    for e in r["questions"]:
        print("##", e["nom"], "|", e["choix"]["liste"], e["choix"]["force"], e["choix"]["dose"])
        print("   entraînement", f(e["choix"]), "| EXAMEN", f(e["examen"]), "| modèle de départ à l'examen", f(e["examen_depart"]))
    L = r["lecon"]; print({k: v for k, v in L.items() if k != "episodes"})
    for l in L["episodes"]: print(l)
