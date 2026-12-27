"""Carnet de prédictions : chaque jour l'outil prédit, puis se corrige quand la réponse est connue.

Une prédiction écrite n'est jamais modifiée. En cas d'erreur, le carnet montre ce qui a le plus changé entre-temps."""
import csv
from pathlib import Path
import numpy as np, pandas as pd
import donnees as D, entrainement as E, modele as M

FICHIER = Path(__file__).parent / "donnees" / "carnet.csv"
CHAMPS = ["date", "question", "h", "seuil", "p_habituel", "p_appris"]
NOMS = {**{k: v for f in D.FAMILLES.values() for k, v in f.items()}, **D.NOUVEAUX}


def predire(c, x, questions):
    """Prévisions du jour avec les réglages figés à l'entraînement."""
    out, X = [], x.dropna()
    for e in questions:
        h, s, ch = e["h"], e["seuil"], e["choix"]
        y = (M.cible_hausse(c, h) if s is None else M.cible_chute(c, h, s)).reindex(X.index)
        ok = y.notna().values; cols = E.LISTES[ch["liste"]]
        b = float(y[ok].mean()); p = float(E.apprendre(X[cols].values[ok], y.values[ok], ch["force"])(X[cols].values[-1:])[0])
        out.append({"date": str(X.index[-1].date()), "question": e["nom"], "h": h, "seuil": s or "", "p_habituel": round(b, 4), "p_appris": round(b + ch["dose"] * (p - b), 4)})
    return out


def lire():
    if not FICHIER.exists(): return []
    with FICHIER.open() as f: return list(csv.DictReader(f))


def ajouter(nouvelles, ecrire=True):
    l = lire(); vus = {(a["date"], a["question"]) for a in l}
    l += [{k: str(n[k]) for k in CHAMPS} for n in nouvelles if (n["date"], n["question"]) not in vus]
    if not ecrire: return l
    FICHIER.parent.mkdir(exist_ok=True)
    with FICHIER.open("w", newline="") as f:
        w = csv.DictWriter(f, CHAMPS); w.writeheader(); w.writerows(l)
    return l


def corriger(lignes, c, x):
    ect, out = x.std(), []
    for l in lignes:
        i = int(c.index.searchsorted(pd.Timestamp(l["date"]))); h = int(l["h"]); r = dict(l, etat="en attente")
        fin = i + h
        if fin < len(c) and c.index[i] == pd.Timestamp(l["date"]):
            y = float(c.iloc[fin] > c.iloc[i]) if not l["seuil"] else float(c.iloc[i + 1:fin + 1].min() / c.iloc[i] - 1 <= -float(l["seuil"]))
            p, b = float(l["p_appris"]), float(l["p_habituel"])
            d = ((x.iloc[x.index.searchsorted(c.index[fin])] - x.loc[c.index[i]]) / ect).dropna()
            top = d.abs().sort_values(ascending=False).index[:3]
            r.update(etat="corrigé", fin=str(c.index[fin].date()), arrive=y, bon=(p >= .5) == (y == 1), variation=float(c.iloc[fin] / c.iloc[i] - 1),
                     err=(p - y) ** 2, err_hab=(b - y) ** 2, change=[f"{NOMS[k]} {'en hausse' if d[k] > 0 else 'en baisse'}" for k in top])
        elif i < len(c): r["reste"] = max(h - (len(c) - 1 - i), 1)
        out.append(r)
    return out


def bilan(corr):
    f = [r for r in corr if r["etat"] == "corrigé"]
    return {"total": len(corr), "corriges": len(f), "bons": sum(r["bon"] for r in f),
            "gain": 1 - sum(r["err"] for r in f) / max(sum(r["err_hab"] for r in f), 1e-12) if f else None,
            "derniers": sorted(f, key=lambda r: r["fin"], reverse=True)[:12],
            "attente": sorted((r for r in corr if r["etat"] != "corrigé" and r["date"] == max(a["date"] for a in corr)), key=lambda r: int(r["h"]))}
