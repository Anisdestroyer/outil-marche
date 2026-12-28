"""Point d'entrée : met à jour les données, recalcule tout, écrit rapport.html et resultats.json."""
import os
os.environ.setdefault("OMP_NUM_THREADS", "1"); os.environ.setdefault("OPENBLAS_NUM_THREADS", "1")
import json
from pathlib import Path
import numpy as np, pandas as pd
import donnees as D, modele as M, actualite as A, carnet as C, ampleur as P, actions as T, veille as V

ICI = Path(__file__).parent
EN_LIGNE = os.environ.get("GITHUB_ACTIONS") == "true"      # le carnet n'est écrit que par la mise à jour en ligne
NOMS = {1: "1 jour", 21: "1 mois", 63: "3 mois", 252: "1 an"}


def calculer():
    alertes = D.telecharger_tout()
    macro = D.charger_macro()
    sp, mo = D.lire_yahoo("sp500"), D.lire_yahoo("monde")
    xs, xm = D.indicateurs(sp, macro), D.indicateurs(mo, macro)
    # 1 jour exclu pour le Monde : l'Asie ferme avant New York, le signal serait un faux signal d'horaires
    taches = [("S&P 500", NOMS[h], sp, xs, h) for h in NOMS] + [("Monde", NOMS[h], mo, xm, h) for h in (21, 63, 252)]
    for n, c, x in (("S&P 500", sp, xs), ("Monde", mo, xm)):
        taches += [(n, "Chute de 10 % dans les 3 mois", c, x, 63, .10),
                   (n, "Chute de 10 % dans l'année", c, x, 252, .10), (n, "Chute de 20 % dans l'année", c, x, 252, .20)]
    et = M.lancer(taches)
    vol, vs = M.volatilite(sp, xs)
    mois = next(e for e in et if e["marche"] == "S&P 500" and e["h"] == 21 and e["seuil"] is None)["_o"]

    tr, ew = D.lire_yahoo("sp500_div"), D.lire_yahoo("etf_monde")
    mm = (sp > sp.rolling(200).mean()).astype(float)
    expo = {"Acheter et garder": pd.Series(1., sp.index),
            "Suivre le modèle (1 mois)": (mois[M.COMPLET] >= mois["base"]).astype(float),
            "Suivre la tendance (200 jours)": mm,
            "Réduire quand ça secoue": (.15 / vs).clip(upper=1)}
    sims, courbes = {}, {}
    for per, deb in (("Depuis 2000", "2000-01-03"), ("Depuis 2012", "2012-01-12")):
        sims[per] = {}
        for n, e in expo.items():
            v, r = M.simuler(tr.loc[deb:], e); sims[per][n] = r
            if per == "Depuis 2000": courbes[n] = v
        if per == "Depuis 2012":
            sims[per]["ETF Monde, acheter et garder"] = M.simuler(ew.loc[deb:], pd.Series(1., ew.index))[1]
    cb = (pd.DataFrame(courbes) * 10000).groupby(lambda d: d.strftime("%Y-%m")).last().round(0)

    freq = []
    for n, s, dep in (("S&P 500", sp, "1950"), ("Indice Monde", mo, "1972"), ("ETF Monde (URTH)", ew, "2012"),
                      ("ETF Monde islamique (ISDW)", D.lire_yahoo("etf_islamique"), "2008")):
        s = s.loc[dep:]
        freq.append({"nom": n, "depuis": int(s.index[0].year), **{str(h): float(M.cible_hausse(s, h).mean()) for h in (*NOMS, 2520)}})
    ctx = []
    for f, cs in D.FAMILLES.items():
        for k, lib in cs.items():
            s = xs[k].dropna(); ctx.append({"famille": f, "nom": lib, "valeur": float(s.iloc[-1]), "cle": k, "rang": float((s <= s.iloc[-1]).mean())})
    src = {k: str(s.index[-1].date()) for k, s in macro.items()}
    for e in et: e.pop("_o")
    f = ICI / "entrainement.json"
    if not f.exists():
        import entrainement; entrainement.main()
    ent = json.loads(f.read_text())
    xp = D.indicateurs_plus(sp, macro)
    # 1 jour : pas de réglage appris, mais une réponse dès le lendemain
    un = {"nom": "Hausse sur 1 jour", "h": 1, "seuil": None, "choix": {"liste": "peur seule", "force": 1000, "dose": 1.}}
    car = C.bilan(C.corriger(C.ajouter(C.predire(sp, xp, [un] + ent["questions"]), ecrire=EN_LIGNE), sp, xp))
    return {"indices": {"S&P 500": T.serie(sp), "Monde": T.serie(mo)}, "ampleur": P.calculer(json.loads((ICI / "ampleur.json").read_text())), "boucle": json.loads((ICI / "boucle.json").read_text()), "entrainement": ent, "carnet": car, "date": str(xs.dropna().index[-1].date()), "alertes": alertes, "etudes": et, "vol": vol, "sims": sims,
            "courbes": {"mois": cb.index.tolist(), **{k: cb[k].tolist() for k in cb}}, "freq": freq,
            "evenements": M.evenements(sp, macro, xs), "contexte": ctx, "sources": src}


if __name__ == "__main__":
    from concurrent.futures import ThreadPoolExecutor
    with ThreadPoolExecutor(2) as ex:
        actu, vei = ex.submit(A.lire), ex.submit(V.lire, T.fiches())
        r = calculer()
        try: r["actu"] = actu.result()
        except Exception as e: r["actu"] = {"quand": "", "questions": [], "n_articles": 0, "alertes": [f"Actualité indisponible : {e}"]}
        try: r["veille"] = vei.result()
        except Exception as e: r["veille"] = {"quand": "", "n": 0, "sources": 0, "muettes": [], "themes": {}, "actions": {}, "alertes": [f"Presse indisponible : {e}"]}
    r["alertes"] += r["actu"]["alertes"] + r["veille"]["alertes"]
    try: r["actions"] = T.calculer()
    except Exception as e: r["actions"] = {"titres": [], "absents": [], "alertes": [f"Onglet « Une action » indisponible : {e}"]}
    r["alertes"] += r["actions"]["alertes"]
    (ICI / "resultats.json").write_text(json.dumps(r, ensure_ascii=False, indent=1))
    for a in r["alertes"]: print("ATTENTION", a)
    print("Données au", r["date"])
    for e in r["etudes"]:
        s = e["score"][M.COMPLET]
        print(f"{e['marche']:8} {e['nom']:30} habituel {e['base']:.0%}  modèle {e['modele']:.0%}  retenu {e['retenue']:.0%}  "
              f"gain {s['gain']:+.1%} [{s['bas']:+.1%} ; {s['haut']:+.1%}]")
    for q in r["actu"]["questions"]:
        print(f"{q['nom'][:58]:58} " + ", ".join(f"{i['nom']} {i['p']:.0%}" for i in q["issues"][:2]) + (f"  (≈ {q['un_an']:.0%} sur 12 mois)" if q["un_an"] else ""))
    if (ICI / "rapport.py").exists():
        import rapport; print("Rapport :", rapport.ecrire(r))
