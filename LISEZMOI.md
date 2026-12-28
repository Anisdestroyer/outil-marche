# Outil marché

Estime la probabilité que le S&P 500 et les actions mondiales montent ou chutent, et dit si cette estimation est fiable.

**Utiliser :** double-clic sur `lancer.command`. Les données se mettent à jour (cours : au plus toutes les 12 h, actualité : toutes les heures) et `rapport.html` s'ouvre.

| Fichier | Rôle |
|---|---|
| `donnees.py` | télécharge les sources et calcule 16 indicateurs : marché, économie, politique, géopolitique |
| `actualite.py` | lit les probabilités de guerre, d'élection et d'économie (Kalshi, Manifold) et les titres de presse ; les listes de questions sont en haut du fichier |
| `modele.py` | probabilités, test année par année depuis 2000, simulations |
| `outil.py` / `rapport.py` | calcul complet / page de résultats |
| `entrainement.py` | apprentissage par l'erreur : réglages choisis sur 2000-2015, examen sur 2016 et après. Résultat figé dans `entrainement.json` : ne pas relancer l'examen avec d'autres réglages |
| `ampleur.py` | fourchettes de prix à 1 mois, 3 mois et 1 an (seule partie validée) ; réglages figés dans `ampleur.json` |
| `boucle.py` | grande boucle : 6 437 essais sur 4 pays, examen sur 5 autres, aucun modèle validé ; résultat figé dans `boucle.json` |
| `carnet.py` | écrit les prédictions du jour (`donnees/carnet.csv`) et corrige les anciennes |
| `test_outil.py` | contrôles : `.venv/bin/python test_outil.py` |

**En ligne :** GitHub Actions (`.github/workflows/quotidien.yml`) recalcule tout chaque matin, lance les tests, enregistre le carnet et publie la page. Sur le Mac, `lancer.command` récupère le carnet en ligne sans l'écrire.

**Règle de confiance :** le modèle n'est affiché que s'il bat la fréquence historique sur des années jamais vues, avec 95 % de confiance. Sinon l'outil affiche la fréquence historique.

**À ne pas faire :** modifier les réglages jusqu'à ce que le test devienne bon. Le résultat serait beau et faux.

L'outil ne passe aucun ordre et ne parie pas. Les probabilités d'événements s'accumulent dans `donnees/probabilites.csv` pour être notées plus tard. Réinstaller : `python3 -m venv .venv && .venv/bin/pip install -r requirements.txt`.

## Onglet « Une action »
- `actions.py` : 116 actions, cours, comptes, premier tri islamique ; applique chaque jour les réglages figés de `actions.json`.
- `entrainement_actions.py` : entraînement du 27/12/2026 (49 140 essais sur 2000-2015, examen unique 2016-2026 sur 58 actions jamais vues et des vedettes déchues). Ne pas repasser l'examen avec d'autres réglages.
- `avis.js` : règles de l'avis (poids, durée, épargne de sécurité, frais, prix, tri islamique). `action.js` : le formulaire.
- L'avis juge la prudence d'un achat, jamais le sens du cours. Les montants saisis restent dans le navigateur.
- `tests_masse.js` : campagne de contrôles au hasard avec un juge indépendant (`node tests_masse.js 1000000`) ; 20 000 cas à chaque mise à jour.

## Interface (28/12/2026, style plateforme de bourse)
- `tokens.css` : couleurs et tailles, jour et nuit. `base.css` : règles communes. `style.css` : les écrans. Police du téléphone, aucun fichier de police.
- `graphe.js` : graphiques de cours (1 semaine à 5 ans, fourchette probable). `action.js` : le reste de l'interaction. `rapport.py` assemble le tout en une seule page.
- Vert et rouge sont réservés aux variations de cours. L'avis utilise le bleu, l'ambre et le rouge, avec un texte.

## Veille et dessous des cartes (28/12/2026)
- `veille.py` : chaque jour, 34 sources de camps différents (États, privé, enquête, chercheurs) et les nouvelles de chaque action. Les articles publicitaires sont écartés. Une source en panne ne bloque rien.
- `dessous.json` : analyses écrites et datées par sujet. Elles ne se mettent pas à jour seules : au-delà de 14 jours, la page le signale. Pour les rafraîchir, relire les sources, réécrire et changer la date.
- `donnees/veille.csv` : nombre de titres par jour, par sujet et par action, pour tester plus tard si l'actualité aide à prévoir l'agitation.
- `recherche.py` / `recherche.json` : méthodes issues d'études, examen unique sur 71 actions neuves. Ne pas le repasser. Seuls les liens avec l'IA, le pétrole et la Chine ont été retenus.
