"""Contrôles de l'outil. Lancer : .venv/bin/python test_outil.py"""
import unittest, numpy as np, pandas as pd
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


if __name__ == "__main__":
    unittest.main(verbosity=2)
