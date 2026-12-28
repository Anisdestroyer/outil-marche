"""Contrôles de l'outil. Lancer : .venv/bin/python test_outil.py"""
import json, unittest
from pathlib import Path
import numpy as np, pandas as pd
import donnees as D, modele as M, actualite as A, rapport as R, carnet as C, entrainement as E, ampleur as P, boucle as B


class Tests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        D.telecharger_tout()
        cls.c, cls.m = D.lire_yahoo("sp500"), D.charger_macro()
        cls.x = D.indicateurs(cls.c, cls.m)

    def test_aucune_fuite_du_futur(self):
        """On efface tout ce qui n'était pas publié à la date t : l'indicateur ne doit pas bouger."""
        for t in map(pd.Timestamp, ["2001-09-10", "2008-09-15", "2020-02-28", "2022-02-24"]):
            coupe = {k: s[s.index <= t - pd.Timedelta(days=D.FRED.get(k, D.RETARD_GPR))] for k, s in self.m.items()}
            x2 = D.indicateurs(self.c[:t], coupe)
            pd.testing.assert_series_equal(self.x.loc[t], x2.iloc[-1], check_names=False)

    def test_retards_realistes(self):
        # chômage de novembre : publié début décembre, donc inconnu fin novembre
        s = pd.Series([1., 2.], pd.to_datetime(["2020-10-01", "2020-11-01"]))
        v = D._connu(s, 45, pd.to_datetime(["2020-11-30", "2020-12-16"]))
        self.assertEqual(list(v), [1., 2.])

    def test_cibles(self):
        c = pd.Series([100, 95, 89, 120, 121.], pd.date_range("2020", periods=5))
        self.assertEqual(M.cible_hausse(c, 2).tolist()[:3], [0, 1, 1])
        self.assertTrue(M.cible_hausse(c, 2).isna().tolist()[3:] == [True, True])
        self.assertEqual(M.cible_chute(c, 2, .10).tolist()[:3], [1, 0, 0])
        self.assertTrue(M.cible_chute(c, 2, .10).isna().tolist()[3:] == [True, True])

    def test_passe_insensible_au_futur(self):
        """Les prévisions de 2000-2007 restent identiques si on invente les cours d'après 2007."""
        c2 = self.c.copy(); k = c2.index >= "2008"
        c2[k] = c2[k].values[::-1]
        a, b = (M.marche_avant(D.indicateurs(c, self.m).loc[:"2010"].dropna(), M.cible_hausse(c, 21), 21) for c in (self.c, c2))
        pd.testing.assert_frame_equal(a.loc[:"2007", ["base", *M.JEUX]], b.loc[:"2007", ["base", *M.JEUX]])

    def _artificiel(self, force, graine):
        r = np.random.default_rng(graine); n = 9000
        d = pd.bdate_range("1990", periods=n)
        x = pd.DataFrame(r.normal(size=(n, len(D.COLONNES))), d, D.COLONNES)
        y = pd.Series((r.random(n) < 1 / (1 + np.exp(-.2 - force * x["geo"]))).astype(float), d)
        return M.evaluer(M.marche_avant(x, y, 1), 1)[M.COMPLET]

    def test_trouve_un_vrai_signal(self):
        self.assertGreater(self._artificiel(.4, 1)["bas"], 0)

    def test_ne_trouve_rien_dans_le_hasard(self):
        faux = sum(self._artificiel(0, g)["bas"] > 0 for g in range(8))
        self.assertLessEqual(faux, 1)

    def test_simulation(self):
        p = pd.Series(np.linspace(100, 200, 600), pd.bdate_range("2020", periods=600))
        _, r = M.simuler(p, pd.Series(1., p.index))
        self.assertAlmostEqual(r["final"], 20000, places=4); self.assertEqual(r["ordres"], 0)
        _, r = M.simuler(p, pd.Series(0., p.index))
        self.assertAlmostEqual(r["final"], 10000)

    def test_simulation_sans_anticipation(self):
        """Un signal vu en fin de mois ne doit pas capter la séance suivante."""
        d = pd.bdate_range("2020-01-01", "2020-03-31"); p = pd.Series(100., d)
        i = d.get_loc(pd.Timestamp("2020-01-31")); p.iloc[i + 1:] = 150.
        e = pd.Series(0., d); e.iloc[i:] = 1.
        self.assertLessEqual(M.simuler(p, e)[1]["final"], 10000)


class TestsCarnet(unittest.TestCase):
    def setUp(self):
        d = pd.bdate_range("2026-01-01", periods=6); self.c = pd.Series([100, 101, 89, 95, 96, 97.], d)
        self.x = pd.DataFrame({"vix": [1, 1, 5, 4, 3, 2.], "geo": [1, 2, 1, 2, 1, 2.]}, d)

    def _l(self, i, h, seuil, p): return {"date": str(self.c.index[i].date()), "question": "q", "h": str(h), "seuil": seuil, "p_habituel": "0.5", "p_appris": str(p)}

    def test_correction(self):
        r = C.corriger([self._l(0, 1, "", .6), self._l(1, 1, "", .6), self._l(0, 3, "0.1", .3), self._l(4, 3, "", .6)], self.c, self.x)
        self.assertEqual([a["etat"] for a in r], ["corrigé"] * 3 + ["en attente"])
        self.assertEqual([a["bon"] for a in r[:3]], [True, False, False])     # la chute de 10 % a bien eu lieu en cours de route
        self.assertIn("VIX (peur du marché) en hausse", r[1]["change"]); self.assertEqual(r[3]["reste"], 2)
        b = C.bilan(r); self.assertEqual((b["corriges"], b["bons"]), (3, 1))

    def test_jamais_reecrit(self):
        import tempfile, pathlib
        vieux = C.FICHIER
        with tempfile.TemporaryDirectory() as t:
            C.FICHIER = pathlib.Path(t) / "c.csv"
            try:
                a = {"date": "2026-01-01", "question": "q", "h": 1, "seuil": "", "p_habituel": .5, "p_appris": .6}
                C.ajouter([a]); l = C.ajouter([dict(a, p_appris=.9)])
            finally: C.FICHIER = vieux
        self.assertEqual([x["p_appris"] for x in l], ["0.6"])

    def test_nouveaux_indicateurs_sans_futur(self):
        c, m = D.lire_yahoo("sp500"), D.charger_macro(); x = D.indicateurs_plus(c, m)
        t = pd.Timestamp("2020-02-28")
        x2 = D.indicateurs_plus(c[:t], {k: s[s.index <= t - pd.Timedelta(days=D.FRED.get(k, D.RETARD_GPR))] for k, s in m.items()})
        pd.testing.assert_series_equal(x.loc[t], x2.iloc[-1], check_names=False)

    def test_baisses(self):
        c = pd.Series([100, 95, 85, 90, 101, 99.], pd.bdate_range("2020", periods=6)); (s, t, p), = E.baisses(c)
        self.assertEqual((s, t), (c.index[0], c.index[2])); self.assertAlmostEqual(p, -.15)


class TestsBoucle(unittest.TestCase):
    def test_regression_retrouve_les_coefficients(self):
        r = np.random.default_rng(0); X = r.normal(size=(40000, 2)); y = (r.random(40000) < 1 / (1 + np.exp(-(.3 + .8 * X[:, 0] - .5 * X[:, 1])))).astype(float)
        np.testing.assert_allclose(B.reg_log(X, y, .1), [.3, .8, -.5], atol=.05)

    def test_boucle_ignore_les_reponses_futures(self):
        d = pd.bdate_range("1995", "2009", freq="5B"); r = np.random.default_rng(0)
        t = pd.DataFrame({"a": r.normal(size=len(d)), "_y": r.integers(0, 2, len(d)).astype(float), "_fin": d + pd.Timedelta(days=90)}, d)
        u = t.copy(); k = u["_fin"] >= "2004"; u.loc[k, "_y"] = 1 - u.loc[k, "_y"]
        p, q = (B.prevoir({"m": z}, {"m": z}, ["a"], 10, [(2004, 2007)]) for z in (t, u))
        pd.testing.assert_series_equal(p["p"], q["p"]); pd.testing.assert_series_equal(p["base"], q["base"])

    def test_fourchettes(self):
        r = np.random.default_rng(1); d = pd.bdate_range("1990", periods=8000)
        c = pd.Series(100 * np.exp(np.cumsum(r.normal(0, .01, 8000))), d); p = pd.Series(np.log(.01 * 252 ** .5), d)
        b, h, v = P.fourchettes(p, c, 21); k = b.notna() & v.notna()
        self.assertAlmostEqual(float(((v >= b) & (v <= h))[k].mean()), .8, delta=.05)
        c2 = c.copy(); c2["2010":] *= np.linspace(1, 3, len(c2["2010":]))    # changer le futur ne change pas le passé
        pd.testing.assert_series_equal(b[:"2009"], P.fourchettes(p, c2, 21)[0][:"2009"])


class TestsActualite(unittest.TestCase):
    T = __import__("datetime").datetime(2026, 12, 27, 12, tzinfo=__import__("datetime").timezone.utc)

    def test_conversion_12_mois(self):
        self.assertAlmostEqual(A.sur_un_an(.3, 365), .3)
        p = A.sur_un_an(.36, 730)                      # deux ans à 20 % = 1 - 0,8²
        self.assertAlmostEqual(p, .2)
        self.assertIsNone(A.sur_un_an(.3, 5))

    def test_cote(self):
        f = lambda a, v, d: A.cote({"yes_bid_dollars": a, "yes_ask_dollars": v, "last_price_dollars": d})
        self.assertAlmostEqual(f("0.4900", "0.5000", "0.1"), .495)
        self.assertAlmostEqual(f("0.10", "0.90", "0.3"), .3)     # fourchette trop large
        self.assertEqual(f(None, None, None), 0)

    def test_titres_pertinents(self):
        art = [{"titre": t, "resume": "", "date": str(i), "source": "", "lien": ""} for i, t in enumerate(
            ["Une économie qui avance", "Présidentielle en Serbie", "Marine Le Pen en tête", "J.D. Vance en visite"])]
        q = {s[0]: {"presse": s[4]} for s in A.KALSHI}
        self.assertEqual([a["titre"] for a in A.associer(q["KXFRENCHPRES"], art)[1]], ["Marine Le Pen en tête"])
        self.assertEqual([a["titre"] for a in A.associer(q["KXPRESPERSON"], art)[1]], ["J.D. Vance en visite"])

    def test_flux_piege(self):
        it = lambda t, l, d: f"<item><title>{t}</title><link>{l}</link><pubDate>{d}</pubDate></item>"
        ok = "Sun, 27 Dec 2026 10:00:00 +0000"
        x = "<rss>" + it("a", "javascript:alert(1)", ok) + it("b", "https://x.fr", ok) + it("c", "https://x.fr", "Sun, 01 Nov 2026 10:00:00 +0000") + "</rss>"
        self.assertEqual([a["titre"] for a in A.lire_flux("s", x.encode(), self.T)], ["b"])
        with self.assertRaises(ValueError): A.lire_flux("s", b'<!DOCTYPE a [<!ENTITY x "y">]><rss/>', self.T)

    def test_page_echappe_les_titres(self):
        q = {"nom": "N", "rubrique": "guerre", "forme": "date", "question": "<script>x</script>", "issues": [{"cle": "k", "nom": "Oui", "p": .2, "avant": .1}], "jours": 365,
             "source": "s", "suivi": "1", "solide": "moyenne", "lien": "https://a", "canal": "c", "n_articles": 1, "un_an": .2,
             "titres": [{"titre": "<img onerror=x>", "lien": 'https://a"onclick="x', "source": "s"}]}
        h = R.section_actu({"quand": "", "questions": [q], "n_articles": 1}, .3)
        for mal in ("<script>x", "<img", '"onclick="'): self.assertNotIn(mal, h)
        self.assertIn("Aucune probabilité", R.section_actu({"questions": []}, .3))


class TestsVeille(unittest.TestCase):
    T = TestsActualite.T

    def test_flux_de_toutes_les_formes(self):
        import veille as V
        d = "2026-12-27T10:00:00Z"
        atom = f'<feed xmlns="http://www.w3.org/2005/Atom"><entry><title>a</title><link rel="alternate" href="https://x.fr/1"/><published>{d}</published></entry><entry><title>b</title><link href="javascript:x"/><published>{d}</published></entry></feed>'
        rdf = f'<rdf:RDF xmlns:rdf="r" xmlns="http://purl.org/rss/1.0/" xmlns:dc="d"><item><title>c</title><link>https://x.fr/2</link><dc:date>{d}</dc:date></item><item><title>vieux</title><link>https://x.fr/3</link><dc:date>2026-10-01T10:00:00Z</dc:date></item></rdf:RDF>'
        self.assertEqual([a["titre"] for x in (atom, rdf) for a in V.lire_flux("BBC", x.encode(), self.T)], ["a", "c"])
        with self.assertRaises(ValueError): V.lire_flux("s", b'<!DOCTYPE a [<!ENTITY x "y">]><rss/>', self.T)

    def test_sujets_et_camps(self):
        import veille as V
        art = [{"source": s, "titre": t, "lien": "https://x.fr", "date": str(i)} for i, (s, t) in enumerate([("TASS", "Iran condemns strike on Cuba"), ("BBC", "Strike on Cuba"), ("BBC", "Havana port"), ("Le Monde", "Aujourd'hui, j'ai faim"), ("Le Monde", "L’IA en crise")])]
        r = V.croiser(art); c = {x["cle"]: x for x in r["cuba"]["camps"]}
        self.assertEqual((c["etat"]["n"], c["public"]["n"], len(c["public"]["titres"]), c["enquete"]["n"]), (1, 2, 1, 0)); self.assertEqual(r["ia"]["n"], 1)

    def test_nouvelles_utiles(self):
        import veille as V
        y = lambda t: {"source": "Yahoo Finance", "titre": t, "lien": "https://x.fr", "date": "1"}; f = {"nom": "TSMC", "t": "TSM"}
        n = V.nouvelles(f, [y("TSMC raises spending"), y("Should You Buy TSMC Now?"), y("Copper rallies")], [y("Taiwan Semiconductor sued")])
        self.assertEqual((n["n"], n["ecartes"]), (2, 1)); self.assertFalse(V.parle_de({"nom": "Visa", "t": "V"}, "Visa rules for students", True)); self.assertFalse(V.parle_de({"nom": "Michelin", "t": "ML.PA"}, "Michelin-honored restaurant"))

    def test_analyses_completes(self):
        import datetime, veille as V
        D = V.dessous(datetime.date(2027, 1, 20)); self.assertEqual(set(D), set(V.THEMES))
        for d in D.values():
            self.assertEqual(d["age"], 23)
            for k in ("raconte", "gagne", "manque", "change", "sources"): self.assertTrue(d[k])
            for _, u in d["sources"]: self.assertTrue(u.startswith("https://"))

    def test_page_echappe_la_presse(self):
        import veille as V
        v = {"n": 1, "sources": 2, "muettes": [], "themes": V.croiser([{"source": "BBC", "titre": "Cuba <img onerror=x>", "lien": 'https://a"onclick="x', "date": "1"}])}
        h = R.section_dessous(v); self.assertIn("Cuba &lt;img", h)
        for mal in ("<img", '"onclick="'): self.assertNotIn(mal, h)

    def test_liens_retrouves(self):
        import recherche as Q
        rng = np.random.default_rng(1); j = pd.date_range("2020", periods=200, freq="W-FRI"); m, x = (pd.Series(rng.normal(0, .02, 200), j) for _ in "ab")
        l = Q.liens(1.2 * m + .8 * x + rng.normal(0, .005, 200), pd.DataFrame({"marche": m, "SMH": m + x})); self.assertAlmostEqual(l["SMH"][0], .8, delta=.1); self.assertAlmostEqual(l["marche"][0], 1.2, delta=.15)


class TestsActions(unittest.TestCase):
    def test_mesures_sans_futur(self):
        import actions as T
        rng = np.random.default_rng(0); j = pd.bdate_range("2010", periods=1500); c = pd.Series(np.exp(np.cumsum(rng.normal(0, .01, 1500))), j)
        d = pd.DataFrame({"c": c, "amp": .01}); v = pd.Series(-1.5, j); a = T.mesures(d, v, v); d2 = d.copy(); d2.iloc[1200:] *= 3; v2 = v.copy(); v2.iloc[1200:] = 0
        pd.testing.assert_frame_equal(a.iloc[:1200], T.mesures(d2, v2, v2).iloc[:1200])

    def test_ratios(self):
        import actions as T
        c = {"OrdinarySharesNumber": (1e9, None, "2025"), "NetIncome": (5e9, "USD", "2025"), "TotalDebt": (4e10, "USD", "2025")}; usd = {"USD": 1., "GBP": 2.}
        r = T.ratios(c, 5000, "GBp", usd); self.assertEqual((r["per"], r["dette"], r["tresor"]), (20., .4, None))      # 50 livres = 100 $
        self.assertIsNone(T.ratios(c, 5, "XXX", usd)["per"]); self.assertEqual(T.tri_islamique({"activite": ""}, r)[0], "non")
        self.assertEqual(T.tri_islamique({"activite": "?x"}, {"dette": .1, "tresor": .1})[0], "verifier")

    def test_examen_actions(self):
        import actions as T, entrainement_actions as X
        for r in json.loads((T.ICI / "actions.json").read_text())["durees"]:
            self.assertEqual(r["valide"], r["examen"]["Actions jamais vues"]["agitation_vs_an"]["bas"] > 0)
            if not r["valide"]: self.assertEqual(r["cols"], X.REF)
            self.assertEqual(r["z"], sorted(r["z"])); self.assertEqual(r["zb"], sorted(r["zb"]))
        L = [f["t"] for f in T.fiches()]; self.assertEqual(len(L), len(set(L))); self.assertFalse(set(L) & set(T.DECHUES))

    def test_campagne(self):
        """20 000 situations tirées au hasard à chaque mise à jour (1 million à la main : node tests_masse.js 1000000)."""
        import shutil, subprocess
        d = Path(__file__).parent
        if not shutil.which("node") or not (d / "resultats.json").exists(): self.skipTest("node ou résultats absents")
        r = subprocess.run(["node", "tests_masse.js", "20000", "42"], cwd=d, capture_output=True, text=True); self.assertEqual(r.returncode, 0, r.stderr[-500:])
        self.assertEqual(json.loads(r.stdout)["KO"], {})

    def test_script_de_la_page(self):
        """Le script assemblé doit être lisible par un navigateur, sinon aucun onglet ne répond."""
        import re, shutil, subprocess, tempfile
        f = Path(__file__).parent / "rapport.html"
        if not shutil.which("node") or not f.exists(): self.skipTest("node ou rapport absent")
        js = re.findall(r"<script>(.*?)</script>", f.read_text(), re.S); self.assertEqual(len(js), 1)
        with tempfile.TemporaryDirectory() as d:
            p = Path(d) / "page.js"; p.write_text(js[0]); r = subprocess.run(["node", "--check", str(p)], capture_output=True, text=True)
        self.assertEqual(r.returncode, 0, r.stderr[-500:])

    def test_regles_avis(self):
        import shutil, subprocess
        if not shutil.which("node"): self.skipTest("node absent")
        js = """const{avis,lireQuestion}=require('./avis.js'),A=require('assert');
const x={nom:'TSMC',t:'TSM',b252:-.33,per:32,perte:false,annee:'2025',tri:'oui'},o={montant:100,deja:0,total:10000,duree:1260,coussin:true,tri:true,frais:1},v=(p,q)=>avis({...x,...q},{...o,...p});
A.equal(v().g,0);A.equal(v({coussin:false}).g,2);A.equal(v({duree:21}).g,2);A.equal(v({duree:252}).g,1);A.equal(v({total:null}).g,1);A.equal(v({total:0}).g,2);
A.equal(v({montant:900}).g,1);A.equal(v({montant:3000}).g,2);A.equal(v({montant:50}).g,1);A.equal(v({},{perte:true}).g,1);A.equal(v({},{per:null}).g,1);A.equal(v({},{per:80}).g,1);
A.equal(v({},{tri:'non'}).g,2);A.equal(v({tri:false},{tri:'non'}).g,0);A.equal(v({montant:0,deja:100}).titre,'Raisonnable à garder');
const m=v({montant:900}).place;A.ok(v({montant:m*.99}).g<=1&&v({montant:m*.9}).poids<v().max);
const T=[{nom:'TSMC',t:'TSM'},{nom:'BP',t:'BP.L'},{nom:"L'Oréal",t:'OR.PA'},{nom:'Alphabet (Google)',t:'GOOGL'},{nom:'Visa',t:'V'}],q=s=>lireQuestion(s,T);
A.deepEqual(q('Est-ce que je mets 1 500,50 € dans TSMC pendant 1 an ?'),{i:0,montant:1500.5,duree:252});A.equal(q("j'achète l’oreal").i,2);A.equal(q('google 20 euros 10 ans').i,3);A.equal(q('google 20 euros 10 ans').duree,1260);A.equal(q('visage 30€').i,null);"""
        r = subprocess.run(["node", "-e", js], cwd=Path(__file__).parent, capture_output=True, text=True); self.assertEqual(r.returncode, 0, r.stderr[-800:])


if __name__ == "__main__":
    unittest.main(verbosity=2)
