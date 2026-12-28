"""Écrit rapport.html, une page autonome lisible hors ligne."""
from datetime import date, timedelta
import json, math, re
from html import escape
from pathlib import Path
from modele import COMPLET, JEUX

pc = lambda v, d=0: f"{v*100:.{d}f}".replace(".", ",") + " %"
sg = lambda v, d=1: ("+" if v >= 0 else "−") + f"{abs(v)*100:.{d}f}".replace(".", ",") + " %"
eu = lambda v: f"{v:,.0f}".replace(",", " ") + " $"
table = lambda t, l: ('<div class="defile"><table><thead><tr>' + "".join(f"<th>{x}</th>" for x in t) + "</tr></thead><tbody>"
                      + "".join("<tr>" + "".join(f'<td data-l="{e}">{x}</td>' for e, x in zip(t, r)) + "</tr>" for r in l) + "</tbody></table></div>")
detail = lambda t: f"<details><summary>Voir les chiffres</summary>{t}</details>"
legende = lambda noms: '<div class="legende">' + "".join(f'<span><i style="background:var(--s{i+1})"></i>{n}</span>' for i, n in enumerate(noms)) + "</div>"

def foret(et):
    X = lambda v: 270 + (max(-.55, min(.25, v)) + .55) / .8 * 590
    H = len(et) * 66 + 40
    o = [f'<svg viewBox="0 0 880 {H}" role="img" aria-label="Apport de chaque famille par rapport à la fréquence historique">']
    for g in (-.4, -.2, 0, .2):
        o.append(f'<line class="{"ref" if g == 0 else "gr"}" x1="{X(g):.0f}" x2="{X(g):.0f}" y1="6" y2="{H-30}"/>'
                 f'<text x="{X(g):.0f}" y="{H-10}" text-anchor="middle">{"0 = historique" if g == 0 else sg(g,0)}</text>')
    for i, e in enumerate(et):
        y = 34 + i * 66
        o.append(f'<text class="n" x="0" y="{y+4}">{escape(("Hausse sur " if e["seuil"] is None else "") + e["nom"])}</text>')
        for j, (n, s) in enumerate(e["score"].items()):
            Y = y + (j - 1) * 17
            t = f"{n}\n{sg(s['gain'])} (entre {sg(s['bas'])} et {sg(s['haut'])})"
            o.append(f'<g data-t="{escape(t)}"><rect x="270" y="{Y-8}" width="590" height="16" fill="transparent"/>'
                     f'<line x1="{X(s["bas"]):.1f}" x2="{X(s["haut"]):.1f}" y1="{Y}" y2="{Y}" stroke="var(--s{j+1})" stroke-width="2" stroke-linecap="round"/>'
                     f'<circle cx="{X(s["gain"]):.1f}" cy="{Y}" r="5" fill="var(--s{j+1})" stroke="var(--f)" stroke-width="2"/></g>')
    return "".join(o) + "</svg>"


def calibration(e):
    P = lambda v: (60 + v * 400, 420 - v * 400)
    o = ['<svg viewBox="0 0 640 470" style="max-width:640px" role="img" aria-label="Probabilité annoncée contre fréquence observée">']
    for g in (0, .25, .5, .75, 1):
        x, y = P(g)
        o.append(f'<line class="gr" x1="60" x2="460" y1="{y}" y2="{y}"/><text x="52" y="{y+4}" text-anchor="end">{pc(g)}</text><text x="{x}" y="440" text-anchor="middle">{pc(g)}</text>')
    o.append('<line class="ref" x1="60" y1="420" x2="460" y2="20"/><text x="470" y="26">Outil parfait</text>'
             '<text x="260" y="462" text-anchor="middle">Probabilité annoncée</text><text x="60" y="12">Hausses réellement observées</text>')
    for c in e["calib"]:
        x, y = P(c["prevu"])[0], P(c["reel"])[1]
        o.append(f'<circle data-t="Annoncé : {pc(c["prevu"])}&#10;Observé : {pc(c["reel"])}" cx="{x:.0f}" cy="{y:.0f}" r="7" fill="var(--s1)" stroke="var(--f)" stroke-width="2"/>')
    return "".join(o) + "</svg>"


def lignes(c):
    noms = [k for k in c if k != "mois"]; n = len(c["mois"])
    haut = math.log(max(max(c[k]) for k in noms) * 1.1); bas = math.log(min(min(c[k]) for k in noms) * .95)
    Y = lambda v: 330 - (math.log(v) - bas) / (haut - bas) * 315
    o = ['<svg id="courbes" viewBox="0 0 880 365" role="img" aria-label="Valeur de 10 000 dollars placés en 2000">']
    for g in (5000, 10000, 20000, 40000, 80000):
        if bas < math.log(g) < haut:
            o.append(f'<line class="gr" x1="60" x2="860" y1="{Y(g):.0f}" y2="{Y(g):.0f}"/><text x="52" y="{Y(g)+4:.0f}" text-anchor="end">{g:,}</text>'.replace(",", " "))
    for i, m in enumerate(c["mois"]):
        if m.endswith("-01") and int(m[:4]) % 5 == 0:
            o.append(f'<text x="{60+800*i/(n-1):.0f}" y="355" text-anchor="middle">{m[:4]}</text>')
    for j, k in enumerate(noms):
        pts = " ".join(f"{60+800*i/(n-1):.1f},{Y(v):.1f}" for i, v in enumerate(c[k]))
        o.append(f'<polyline points="{pts}" fill="none" stroke="var(--s{j+1})" stroke-width="2" stroke-linejoin="round"/>')
    return "".join(o) + '<line id="curseur" class="gr" style="display:none;stroke:var(--t2)" y1="10" y2="330"/></svg>'


HOR = {1: "1 jour", 21: "1 mois", 63: "3 mois", 252: "1 an"}


def segments(nom, choix, coche, titre):
    return f'<fieldset class="groupe"><legend>{titre}</legend><div class="segments">' + "".join(f'<label><input type="radio" name="{nom}" value="{escape(str(v))}"{" checked" if v == coche else ""}><span>{escape(t)}</span></label>' for v, t in choix) + "</div></fieldset>"


def section_marche(r, calme, mois, verdict, det):
    d = {}
    for e in r["etudes"]:
        if e["seuil"] is None: d.setdefault(e["marche"], {})[e["h"]] = {"nom": HOR[e["h"]], "p": round(e["retenue"], 4), "fiable": bool(e["fiable"])}
    for a in r["ampleur"]: d[a["marche"]][a["h"]].update(b=round(a["bas"], 4), u=round(a["haut"], 4), c=a["cours"], couv=round(a["couverture"], 3))
    ag = "".join(f'<span{" class=ici" if k == calme else ""}>{t}</span>' for k, t in (("plus calme que", "Calme"), ("proche de", "Normal"), ("plus agité que", "Agité")))
    fam = {}
    for c in r["contexte"]: fam.setdefault(c["famille"], []).append(c)
    ctx = "".join(f'<h4>{escape(f)}</h4><dl class="contexte">' + "".join(f'<div><dt>{escape(c["nom"])}</dt><dd>{c["rang"]*100:.0f} / 100</dd><dd class="jauge" aria-hidden="true"><i style="--v:{c["rang"]:.3f}"></i></dd></div>' for c in l) + "</dl>" for f, l in fam.items())
    return f"""<h2>Marché</h2><div class="tete"><div><div id="mg"></div></div><div class="reglages encart">{segments("mm", [("S&P 500", "S&P 500"), ("Monde", "Monde")], "S&P 500", "Marché")}{segments("mh", list(HOR.items()), 21, "Dans")}
<div aria-live="polite"><p class="gros"><span id="mp"></span><small> %</small></p><p id="mt"></p><div class="partage" id="mb" aria-hidden="true"><i></i><i></i></div><p><span id="mh"></span><span id="ml"></span></p></div><p id="ms" class="d"></p></div>
<div><div><h3>Jusqu'où ça peut aller</h3><p class="d">Environ 8 chances sur 10 de finir dans la barre. Le trait marque le niveau d'aujourd'hui.</p></div><div id="mf" class="bloc"></div><p id="mn" class="bloc"></p>
<div class="bloc"><h3>Le mois qui vient</h3><div class="agite">{ag}</div><p>Mouvement typique d'environ ±{pc(mois, 1)}. Cette prévision a fait ses preuves : elle réduit l'erreur de {pc(r["vol"]["r2_moyenne"])}. Elle ne dit pas dans quel sens ça bougera.</p></div></div></div>
<div class="bloc"><details class="chapitre"><summary><h3>Où en est le monde aujourd'hui</h3></summary><div><p>50 veut dire « comme d'habitude » depuis 1990, 99 veut dire « presque jamais aussi haut ». Un niveau élevé n'est ni bon ni mauvais en soi.</p>{ctx}</div></details>
<details class="chapitre"><summary><h3>Toutes les probabilités</h3></summary><div>{verdict}<p class="d">Une « chute » compte dès que le cours passe une fois sous le seuil pendant la période, même s'il remonte ensuite.</p>{det}</div></details></div><script type="application/json" id="dm">{json.dumps({"p": d, "i": r["indices"]}, ensure_ascii=False).replace("<", chr(92) + "u003c")}</script>"""


def section_boucle(b):
    q = b["questions"]; n = sum(e["essais"] for e in q); val = [e for e in q if e["valide"]]
    t = table(["Question", "Entraînement, 4 pays", "Mêmes pays depuis 2016", "5 pays jamais vus", "Verdict"],
              [[escape(e["nom"]), sg(e["entrainement"]["gain"]), sg(e["examen_a"]["gain"]), f'<b>{sg(e["examen_b"]["gain"])}</b>', "validé" if e["valide"] else "refusé"] for e in q])
    return f"""<h2>La grande boucle : {f"{n:,}".replace(",", " ")} essais</h2><p>L'outil a gardé ses meilleurs réglages, les a modifiés et a recommencé, sur les États-Unis, l'Allemagne, le Japon et le Royaume-Uni avant 2016. Il a ensuite été jugé sur Hong Kong, l'Australie, le Canada, la Suisse et la Corée.</p>
<p>{f"<b>{len(val)} question(s) validée(s).</b>" if val else "<b>Aucune question validée.</b> Plus il s'améliorait à l'entraînement, plus il se trompait sur les pays inconnus : il apprenait le passé par cœur. Continuer la boucle le rendrait pire."}</p>{t}"""


def section_entrainement(t, c):
    q = lambda v: sg(v["gain"])
    ch3 = next(e for e in t["questions"] if e["seuil"] and e["h"] == 63)
    L = t["lecon"]; ep = L["episodes"][::-1]; rec = [l for l in ep if int(l["sommet"][3:]) > 2009]
    vus = sum(l["vu"] for l in rec); val = [e for e in t["questions"] if e["examen"]["bas"] > 0]
    perdu = sorted(-l["perdu"] for l in rec if l["perdu"]); med = perdu[len(perdu) // 2]
    tours = table(["Tour", "Résultat à l'entraînement"], [[escape(x["tour"]), q(x)] for x in ch3["tours"]])
    ex = table(["Question", "Entraînement 2000-2015", "Examen 2016-2026", "Verdict"],
               [[escape(e["nom"]), q(e["choix"]), f'<b>{q(e["examen"])}</b>', "validé" if e["examen"]["bas"] > 0 else "refusé"] for e in t["questions"]])
    cartes = "".join(f"""<li><b>{l["sommet"]} : {sg(l["baisse"], 0)}</b> <span class="d">{"en alerte" if l["vu"] else "raté"}, risque annoncé {pc(l["p"])}, habituel {pc(l["base"])}</span><br>{escape(l["cause"])}.
<br><span class="d">Ce qui manquait : {escape(l["oubli"])}.</span></li>""" for l in ep)
    att = table(["Prédiction du jour", "Outil entraîné", "Habituel", "Réponse dans"], [[escape(r["question"]), f'<b>{pc(float(r["p_appris"]))}</b>', pc(float(r["p_habituel"])), f'{r["reste"]} séance{"s" if r["reste"] > 1 else ""}'] for r in c["attente"]])
    fait = ("<p>Aucune réponse connue pour l'instant. La première arrive à la prochaine séance de bourse.</p>" if not c["corriges"] else
            f'<p><b>{c["bons"]} bonnes réponses sur {c["corriges"]}</b>. Précision par rapport à la fréquence habituelle : {sg(c["gain"])}. En dessous d\'une centaine de réponses, ce score ne prouve rien.</p>'
            + table(["Prédit le", "Question", "Annoncé", "Arrivé", "Résultat", "Ce qui a changé entre-temps"],
                    [["/".join(r["date"].split("-")[::-1]), escape(r["question"]), pc(float(r["p_appris"])), f'{"oui" if r["arrive"] else "non"} ({sg(r["variation"])})', "bon" if r["bon"] else "<b>faux</b>", escape(", ".join(r["change"])) if not r["bon"] else ""] for r in c["derniers"]]))
    return f"""<h2>Ce que l'outil a appris de ses erreurs</h2>
<p>{"<b>Aucun réglage n'a réussi l'examen.</b>" if not val else f"<b>{len(val)} question(s) sur {len(t['questions'])} validée(s).</b>"} L'outil a essayé {t["essais"]} réglages sur 2000-2015, avec 9 nouveaux types d'indicateurs, puis a passé un examen unique sur 2016-2026, des années gardées à part.</p>
<p>Le score dit de combien il fait mieux (+) ou moins bien (−) que la simple fréquence historique.</p>{ex}
<h3>Comment il a progressé</h3><p>Exemple sur la question « chute de 10 % dans les 3 mois ».</p>{tours}
<ul><li><b>Première erreur : trop sûr de lui.</b> Il annonçait 99 % là où 80 % suffisait.</li><li><b>Deuxième erreur : trop d'indicateurs.</b> Quatre bien choisis font mieux que seize.</li>
<li><b>Troisième erreur : apprendre par cœur.</b> Ce qui marchait avant 2016 n'a plus marché après.</li></ul>
<h3>Les grandes baisses : vues ou ratées ?</h3><p>Depuis 2010, il était en alerte au sommet dans <b>{vus} cas sur {len(rec)}</b>. Quand l'alerte arrive, le marché a déjà perdu environ {pc(med)}. Il mesure la peur, il ne la devance pas.</p><ul class="ep">{cartes}</ul>
<p class="d">Causes rédigées à la main d'après l'histoire et la presse. « En alerte » = risque annoncé d'au moins 1,5 fois le risque habituel.</p>
<h2>Carnet de prédictions</h2><p>À chaque mise à jour, l'outil écrit ses prédictions, puis les corrige quand la réponse est connue. Une prédiction écrite n'est jamais modifiée.</p>{fait}{att}
<p class="d">L'outil entraîné reste « à l'essai » : le chiffre à retenir est l'habituel.</p>"""


def prob(v):
    return "moins de 1 %" if v < .01 else pc(v)


def section_dessous(v):
    """Pour chaque sujet : l'analyse écrite et datée, puis les titres du jour rangés par camp."""
    import veille as V
    def carte(k, d):
        t = (v or {}).get("themes", {}).get(k); nom = V.THEMES[k][0]; q = lambda titre, L: f"<h4>{titre}</h4><ul class=\"faits\">" + "".join(f"<li>{escape(x)}</li>" for x in L) + "</ul>"
        jours = f'Analyse du {"/".join(reversed(d["date"].split("-")))}'; vieux = f'<p class="alerte">Cette analyse a {d["age"]} jours. Les titres plus bas sont à jour, elle non.</p>' if d["age"] > 14 else ""
        camps = ""
        if t and t["n"]:
            for c in t["camps"]:
                if c["titres"]: camps += f'<li><b>{escape(c["nom"])}</b> <span class="d">{c["n"]} titre{"s" if c["n"] > 1 else ""}</span><ul>' + "".join(f'<li><a href="{escape(a["lien"])}" rel="noopener noreferrer" target="_blank" lang="{V.SOURCES[a["source"]][2]}">{escape(a["titre"])}</a> <span class="d">{escape(a["source"])} ({escape(V.SOURCES[a["source"]][1])})</span></li>' for a in c["titres"]) + "</ul></li>"
            muets = [c["nom"].lower() for c in t["camps"] if not c["n"]]
            camps = f'<h4>Qui raconte quoi cette semaine</h4><ul class="camps">{camps}</ul>' + (f'<p>Aucun titre trouvé du côté de : {escape(", ".join(muets))}.</p>' if muets else "")
        else: camps = "<p class='d'>Aucun titre récent dans les sources suivies.</p>"
        src = ", ".join(f'<a href="{escape(u)}" rel="noopener noreferrer" target="_blank">{escape(n)}</a>' for n, u in d["sources"])
        return f"""<li><details class="info" id="sujet-{k}"><summary><strong>{escape(nom)}</strong><small class="tout">{escape(d["accroche"])}</small></summary><div class="corps">{vieux}{q("Ce qu'on raconte", d["raconte"])}{q("À qui ça profite", d["gagne"])}{q("Ce qui manque", d["manque"])}{q("Ce qui ferait changer d'avis", d["change"])}<p class="d">{jours}. Sources : {src}.</p>{camps}</div></details></li>"""
    lu = f'{v["n"]} titres lus cette semaine dans {v["sources"] - len(v["muettes"])} sources, de TASS à Mediapart.' if v and v.get("n") else "Les titres du jour ne sont pas arrivés."
    return f"""<div class="bloc"><h3>Le dessous des cartes</h3><p>{lu} Aucune n'est neutre : l'application indique qui est derrière chacune.</p><ul class="infos">{"".join(carte(k, d) for k, d in V.dessous().items() if k in V.THEMES)}</ul>
<p class="d">Les titres changent chaque jour. Les analyses sont écrites par une IA (Claude) à partir des sources citées, puis datées : « raisonnement » signale une déduction, pas un fait. Garde ton esprit critique, avec elle aussi.</p></div>"""


def section_actu(a, base, v=None):
    if not a["questions"]: return (section_dessous(v) if v else "") + "<h2>Et si ça arrivait ?</h2><p class='alerte'>Aucune probabilité reçue. Vérifie ta connexion, puis relance l'outil.</p>"
    qs = a["questions"]; RUB = {"guerre": "guerre", "conflit": "guerre", "election": "politique", "politique": "politique", "eco": "eco", "ia": "ia"}
    def presse(q):
        if not q["titres"]: return '<p class="d">Aucun titre récent dans la presse suivie.</p>'
        return "<ul>" + "".join(f'<li><a href="{escape(t["lien"])}" rel="noopener noreferrer" target="_blank">{escape(t["titre"])}</a> <span class="d">({escape(t["source"])})</span></li>' for t in q["titres"]) + "</ul>"
    def mouvement(i):
        if i["avant"] is None: return ""
        d = round(i["p"] * 100) - round(i["avant"] * 100)
        return "stable sur 30 jours" if d == 0 else f"{'+' if d > 0 else '−'}{abs(d)} points en 30 jours"
    def carte(q):
        i = q["issues"][0]; an = q["un_an"] is not None and q["rubrique"] == "guerre"; p = q["un_an"] if an else i["p"]
        quoi = "sur 12 mois" if an else escape(i["nom"]) if q["forme"] == "liste" else f"d'ici {(date.today() + timedelta(days=q['jours'])).strftime('%m/%Y')}"
        ech = f'<p>Avant l\'échéance, dans {q["jours"]/365:.1f} ans : <b>{prob(i["p"])}</b>.</p>'.replace(".", ",", 1) if an and q["jours"] > 400 else ""
        reste = "<ul>" + "".join(f'<li>{escape(x["nom"])} : <b>{prob(x["p"])}</b> <span class="d">{mouvement(x)}</span></li>' for x in q["issues"]) + "</ul>" if q["forme"] == "liste" else ""
        return f"""<li data-rub="{RUB[q["rubrique"]]}"><details class="info"><summary><strong>{escape(q["nom"])}</strong><span class="p">{prob(p).replace("moins de", "&lt;")}</span><small>{", ".join(x for x in (quoi, mouvement(i)) if x)}</small><span class="jauge" aria-hidden="true"><i style="--v:{p:.3f}"></i></span></summary>
<div class="corps">{ech}{reste}<p>{escape(q["canal"])}</p><p>Fiabilité {escape(q["solide"])} : <span class="d">{escape(q["source"])}, {escape(q["suivi"])}.</span></p>{presse(q)}<p><a href="{escape(q["lien"])}" rel="noopener noreferrer" target="_blank">Voir la question d'origine</a> <span class="d" lang="en">{escape(q["question"])}</span></p></div></details></li>"""
    ordre = sorted(qs, key=lambda q: (list(dict.fromkeys(RUB.values())).index(RUB[q["rubrique"]]), -((q["un_an"] if q["rubrique"] == "guerre" else None) or q["issues"][0]["p"])))
    mv = sorted(((abs(i["p"] - i["avant"]), q, i) for q in qs if q["solide"] != "faible" for i in q["issues"][:1] if i["avant"] is not None), key=lambda x: -x[0])[:3]
    bouge = "".join(f'<li><span>{escape(q["nom"])}{"" if i["nom"] == "Oui" else ", " + escape(i["nom"])}</span><b>{prob(i["avant"])} à {prob(i["p"])}</b></li>' for d, q, i in mv if d >= .03)
    opt = "".join(f'<option value="{q["un_an"]:.4f}"{" selected" if "Taïwan" in q["nom"] else ""}>{escape(q["nom"])} ({prob(q["un_an"])})</option>' for q in qs if q["rubrique"] == "guerre" and q["un_an"])
    sim = "" if not opt else f"""<div class="bloc"><h3>Et si ça arrivait ?</h3><p>En temps normal, le S&amp;P 500 perd au moins 10 % à un moment de l'année dans {pc(base)} des cas. Imagine un choc.</p>
<div class="bloc" id="sim" data-base="{base:.4f}"><label class="champ"><span>Événement, probabilité sur 12 mois</span><select id="sp">{opt}</select></label>
<label class="champ bloc"><span>S'il arrive, chance que le marché perde 10 % ou plus : <b id="sqv"></b></span><input id="sq" type="range" min="0" max="100" step="5" value="80"></label>
<div class="encart" aria-live="polite"><p>Risque de chute dans l'année</p><p class="gros"><span id="sr"></span><small> %</small></p><p>au lieu de {pc(base)}</p></div></div>
<p class="d">Le 80 % de départ est une hypothèse, pas une mesure. Le risque habituel contient déjà une part de chocs de ce type : le résultat est plutôt un maximum.</p></div>"""
    puces = "".join(f'<button type="button" class="puce" data-filtre="{k}" aria-pressed="{"true" if k == "tout" else "false"}">{t}</button>' for k, t in (("tout", "Tout"), ("guerre", "Conflits"), ("politique", "Élections"), ("eco", "Économie"), ("ia", "IA")))
    return f"""<h2>Actualité</h2><p class="d">Lu le {a["quand"]}, avec {a["n_articles"]} titres de presse des 7 derniers jours.</p>
{f'<div class="bouge"><h3>Ça a bougé ce mois-ci</h3><ul>{bouge}</ul></div>' if bouge else ""}{section_dessous(v) if v else ""}<div class="bloc"><h3>Les probabilités</h3></div><div class="puces rang" role="group" aria-label="Filtrer">{puces}</div><ul class="infos">{"".join(carte(q) for q in ordre)}</ul>
<div class="bloc"><p>Ces probabilités viennent de marchés de prévision, où beaucoup de gens misent sur la réponse et la corrigent à chaque nouvelle. L'outil les lit, il ne parie pas. Pour les conflits, le chiffre est ramené à 12 mois, en supposant un risque constant. Fiabilité faible : peu de participants, prends-la comme un ordre de grandeur.</p></div>{sim}"""


def section_action(a, actu, v=None):
    if not a["titres"]: return "<h2>Une action : est-ce raisonnable pour toi ?</h2><p class='alerte'>Aucune donnée reçue aujourd'hui. Réessaie demain.</p>"
    import veille as V
    ch = json.loads((Path(__file__).parent / "recherche.json").read_text())["chute20_un_an"]
    nv = {t: {"e": n["ecartes"], "l": [[x["titre"], x["lien"], x["source"], V.SOURCES.get(x["source"], ("", "", "en"))[2]] for x in n["titres"]]} for t, n in (v or {}).get("actions", {}).items() if n["n"] or n["ecartes"]}
    liste = "".join(f'<option value="{i}">{escape(n)}</option>' for n, i in sorted((t["nom"], i) for i, t in enumerate(a["titres"])))
    ev = {}
    for cle, mot in (("taiwan", "Invasion de Taïwan"), ("petrole", "Ormuz")):
        q = next((q for q in actu["questions"] if mot in q["nom"]), None)
        if q: ev[cle] = f'{q["nom"]} : {prob(q["un_an"])} sur 12 mois' if q["un_an"] else f'{q["nom"]} : {prob(q["issues"][0]["p"])}'
    pop = [t for t in ("TSM", "AAPL", "NVDA", "TTE.PA", "AI.PA", "MC.PA") if any(x["t"] == t for x in a["titres"])]
    cal, T = [], []                                                    # les places partagent leurs calendriers : une seule copie de chaque
    for t in a["titres"]:
        t = dict(t)
        for k in ("jd", "sd"):
            if t[k] not in cal: cal.append(t[k])
            t[k] = cal.index(t[k])
        T.append(t)
    data = json.dumps({"T": T, "cal": cal, "ev": ev, "pop": pop, "nv": nv, "su": {k: t[0] for k, t in V.THEMES.items()}, "ch": [ch["toutes"], ch["dechues"]]}, ensure_ascii=False).replace("<", chr(92) + "u003c")
    champ = lambda i, t, v="": f'<label class="champ"><span>{t}</span><input id="{i}" name="{i}" type="number" min="0" step="any" inputmode="decimal" autocomplete="off" value="{v}"></label>'
    regles = a_regles()
    return f"""<h2 class="visually-hidden">Actions</h2><div class="cherche"><svg viewBox="0 0 24 24" aria-hidden="true"><path d="M11 4a7 7 0 1 0 0 14 7 7 0 0 0 0-14zM16 16l5 5"/></svg><input id="aq" form="fa" aria-label="Une action, ou une question entière" name="q" type="text" enterkeyhint="search" autocapitalize="off" autocorrect="off" spellcheck="false" placeholder="Une action, ou « 100 € dans TSMC pendant 5 ans »"><p id="am" class="alerte" role="status" hidden></p><ul id="as"></ul></div>
<div class="atelier liste"><div id="fiche"></div><form id="fa" class="reglages" autocomplete="off" novalidate><button type="submit" class="visually-hidden" tabindex="-1">Donner l'avis</button><h3>Mon projet d'achat</h3>
<div><label class="etiquette" for="ao">Somme à placer, en euros</label><div class="ligne-prix"><button type="button" data-pas="-1" aria-label="Moins">−</button><input id="ao" name="ao" type="number" min="0" step="any" inputmode="decimal" autocomplete="off" value="100"><button type="button" data-pas="1" aria-label="Plus">+</button></div>
<div class="puces" role="group" aria-label="Sommes rapides">{"".join(f'<button type="button" class="puce" data-somme="{v}" aria-pressed="false">{v} €</button>' for v in (50, 100, 200, 500))}</div></div>
{segments("ad", [(21, "1 mois"), (63, "Quelques mois"), (252, "1 à 2 ans"), (1260, "3 ans et plus")], 1260, "Je peux laisser l'argent")}
<details class="situation" id="situ"><summary><span>Ma situation<small id="sitr"></small></span><u>Modifier</u></summary><div><label class="coche"><input id="ac" type="checkbox">J'ai environ 3 mois de dépenses de côté</label><label class="coche"><input id="ar" type="checkbox">Tenir compte des critères islamiques</label>
<div class="duo">{champ("at", "Total de tes placements (€)")}{champ("aj", "Déjà dans cette action (€)")}{champ("af", "Frais par ordre (€)", 1)}<label class="champ"><span>Les {len(a["titres"])} actions</span><select id="ai"><option value="">Ouvrir la liste</option>{liste}</select></label></div><p class="d">Tes montants restent sur ton téléphone. Ils ne sont envoyés nulle part.</p></div></details></form>
<div id="av" tabindex="-1" aria-live="polite"></div></div>
<div class="bloc"><p class="d">L'avis dit si un achat est prudent pour toi. Il ne dit pas si l'action va monter : personne ne le sait, cet outil non plus.</p><details><summary>Comment l'avis est calculé</summary>{regles}</details></div>
<button type="button" id="rappel" hidden></button><script type="application/json" id="da">{data}</script>"""


def a_regles():
    return """<ul class="faits"><li><b>Poids conseillé</b> : une mauvaise année (1 cas sur 10) sur cette action ne doit pas coûter plus de 2 % de tes placements. Jamais plus de 10 % sur une seule action. Ce sont des repères de prudence choisis à l'avance, pas une loi.</li>
<li><b>Durée</b> : à éviter sous 1 an, à limiter sous 3 ans.</li><li><b>Prix</b> : signalé au-dessus de 50 fois les bénéfices, ou si l'entreprise perd de l'argent.</li>
<li><b>Critères islamiques</b> : activité, puis dette et trésorerie sous 30 % de la valeur en bourse. Les revenus d'intérêts ne sont pas vérifiés. C'est un premier tri, à confirmer auprès d'une personne qualifiée.</li>
<li><b>La raison la plus grave décide de l'avis.</b></li></ul>"""


def section_entr_actions():
    R = json.loads((Path(__file__).parent / "actions.json").read_text())["durees"]; noms = {21: "1 mois", 63: "3 mois", 252: "1 an"}; J, V = "Actions jamais vues", "Anciennes vedettes déchues"
    t = table(["Durée", "Agitation mieux prévue de", "Marge d'erreur", "Resté dans la fourchette", "Entreprises en déclin", "Verdict"],
              [[noms[r["h"]], f'<b>{sg(r["examen"][J]["agitation_vs_an"]["gain"], 0)}</b>', f'{sg(r["examen"][J]["agitation_vs_an"]["bas"], 0)} à {sg(r["examen"][J]["agitation_vs_an"]["haut"], 0)}',
                *[pc(r["examen"][k]["couverture" if r["valide"] else "couverture_simple"]) for k in (J, V)], "validé" if r["valide"] else "refusé, mesure simple gardée"] for r in R])
    c = next(c for c in R[2]["examen"][V]["calib"] if c["prevu"] > .25)
    return f"""<h2>Entraînement sur les actions : {f"{sum(r['essais'] for r in R):,}".replace(",", " ")} essais</h2><p>L'outil a appris sur {R[0]["examen"]["Actions d'entraînement"]["titres"]} actions avant 2016. Il a ensuite été jugé sur 2016-2026 avec {R[0]["examen"][J]["titres"]} actions qu'il n'avait jamais vues et {R[0]["examen"][V]["titres"]} anciennes vedettes qui ont beaucoup déçu (Nokia, Citigroup, Deutsche Bank…).</p>
<p><b>Il prévoit mieux de combien une action va bouger</b>, par rapport à une mesure simple : son agitation de l'année passée. Il ne prévoit toujours pas dans quel sens.</p>{t}
<p><b>Son point faible : les entreprises en déclin.</b> Pour elles, il annonçait {pc(c["prevu"])} de risque de chute de 20 % dans l'année, et c'est arrivé dans {pc(c["reel"])} des cas. Les entreprises disparues de la bourse manquent aussi : le vrai risque est donc un peu plus élevé qu'affiché.</p><p>Ce risque calculé action par action a donc été retiré le 28/12/2026 : l'application affiche la fréquence habituelle.</p>"""


def section_recherche():
    R = json.loads((Path(__file__).parent / "recherche.json").read_text())["liens"]; L = lambda n, u: f'<a href="{u}" rel="noopener noreferrer" target="_blank">{n}</a>'
    t = table(["Idée testée", "Résultat", "Décision"], [
        ["Prévoir l'agitation avec plusieurs durées", "Fourchettes tenues dans 80 %, 81 % et 84 % des cas (1 mois, 3 mois, 1 an), pour 80 % visés", "gardé"],
        ["Relier chaque action à l'IA, au pétrole et à la Chine", f'Lors des {R["SMH"]["semaines"]} pires semaines des puces, les actions les plus liées ont perdu {pc(-R["SMH"]["exposees"], 1)} de plus que le marché', "ajouté"],
        ["Fourchettes qui se corrigent seules", "Moins bien dès les essais", "refusé"],
        ["Risque de chute avec signes de déclin", "Pas mieux, et moins bien à 1 an", "refusé"],
        ["Risque de chute propre à chaque action", "Pas mieux que la fréquence habituelle", "retiré"],
        ["Lien avec les taux d'intérêt longs", "Trop faible", "refusé"]])
    return f"""<h2>Ce que dit la recherche</h2><p>Six idées tirées d'études, réglées avant 2016, puis jugées une seule fois sur 2016-2026 avec 71 grandes entreprises jamais utilisées. Les liens avec l'IA, le pétrole et la Chine ont été vérifiés à part, sur les pires semaines depuis 2010.</p>{t}
<h3>Les études</h3><ul><li>{L("1 445 actions comparées", "https://arxiv.org/html/2406.08041v1")} : pour prévoir l'agitation, une méthode simple bien réglée fait mieux que des modèles d'IA complexes.</li>
<li>{L("McLean et Pontiff", "https://gwern.net/doc/economics/2016-mclean.pdf")} : une fois publiées, les recettes pour battre le marché perdent plus de la moitié de leur gain.</li>
<li>{L("Bessembinder", "https://wpcarey.asu.edu/department-finance/faculty-research/do-stocks-outperform-treasury-bills")} : sur toute leur vie, 58 % des actions américaines ont rapporté moins qu'un placement sans risque. 4 % d'entre elles expliquent tout le gain du marché.</li>
<li>{L("Campbell, Hilscher et Szilagyi", "https://www.nber.org/papers/w12362")} : les signes d'une entreprise en détresse. {L("Gibbs et Candès", "https://arxiv.org/abs/2106.00170v3")} : les fourchettes qui se corrigent seules.</li></ul>
<p>L'actualité n'entre pas dans les calculs : sans archive gratuite, impossible de vérifier qu'elle aide. L'application compte désormais les titres chaque jour, pour pouvoir le tester plus tard.</p>"""


ONGLETS = [("action", "Actions", "M7 4v3M7 15v5M5 7h4v8H5zM17 3v5M17 14v4M15 8h4v6h-4z"), ("marche", "Marché", "M3 17l6-6 4 4 8-9"), ("actualite", "Actualité", "M4 5h16v14H4zM8 9h8M8 13h8"), ("entrainement", "Fiabilité", "M4 13l5 5L20 6"), ("details", "Détails", "M4 7h16M4 12h16M4 17h10")]


def chapitres(h, ouvert=False):
    """Un chapitre par question, replié : on lit les titres d'un coup d'œil et on ouvre ce qui intéresse."""
    out = ""
    for n, b in enumerate(h.split("<h2>")[1:]):
        t, c = b.split("</h2>", 1); c = c.replace("<h3>", "<h4>").replace("</h3>", "</h4>")
        out += f'<details class="chapitre"{" open" if ouvert and n == 0 else ""}><summary><h3>{t}</h3></summary><div>{c}</div></details>'
    return out


def typographie(h):
    """Apostrophes courbes et tirets, dans le texte affiché seulement (ni scripts, ni styles, ni attributs)."""
    bouts = re.split(r"(<script.*?</script>|<style.*?</style>|<[^>]+>)", h, flags=re.S)
    return "".join(b if b.startswith("<") else re.sub(r" (?=[:;?!%€»])", "\u00a0", re.sub(r"(?<=[^\W\d_])(?:'|&#x27;)(?=[^\W\d_])", "’", b)).replace(" – ", " / ") for b in bouts)


def style():
    d = Path(__file__).parent
    return "".join((d / f).read_text() for f in ("tokens.css", "base.css", "style.css"))


def ecrire(r):
    E = r["etudes"]; sp = [e for e in E if e["marche"] == "S&P 500"]; mo = [e for e in E if e["marche"] == "Monde"]
    ha = [e for e in sp if e["seuil"] is None]
    fiables = [e for e in E if e["fiable"]]
    jour = "/".join(reversed(r["date"].split("-")))
    mois = r["vol"]["prevue"] / 12 ** .5
    calme = "plus calme que" if r["vol"]["prevue"] < r["vol"]["moyenne"] * .9 else "plus agité que" if r["vol"]["prevue"] > r["vol"]["moyenne"] * 1.1 else "proche de"
    verdict = (f"<p><b>Aujourd'hui, le modèle ne mérite pas d'être suivi.</b> Testé sur {int(r['date'][:4])-2000+1} années qu'il n'avait jamais vues, il fait moins bien ou pas mieux que la fréquence historique. "
               "Les probabilités affichées sont donc les fréquences historiques.</p>" if not fiables else
               f"<p><b>Le modèle bat l'historique sur {len(fiables)} question(s) sur {len(E)}.</b> Seules celles-ci utilisent le modèle. Avec autant de questions testées, une réussite peut venir du hasard.</p>")
    det = table(["Marché", "Question", "Retenue", "Historique depuis 1990", "Modèle brut", "Modèle fiable ?"],
                [[escape(e["marche"]), ("Hausse sur " if e["seuil"] is None else "") + e["nom"], f"<b>{pc(e['retenue'])}</b>", pc(e["base"]), pc(e["modele"]), "oui" if e["fiable"] else "non"] for e in E])
    choisis = [e for e in sp if e["h"] > 1 and (e["seuil"] is None or e["h"] == 63)]
    ap = table(["Question", *JEUX], [[("Hausse sur " if e["seuil"] is None else "") + e["nom"], *[f"{sg(s['gain'])} ({sg(s['bas'])} à {sg(s['haut'])})" for s in e["score"].values()]] for e in choisis])
    m1 = next(e for e in ha if e["h"] == 21)
    eff = table(["Horizon", *m1["effet"]], [[e["nom"], *[("0 pt" if abs(v) < .005 else f"{'+' if v > 0 else '−'}{abs(v)*100:.0f} pts") for v in e["effet"].values()]] for e in ha])
    ev = table(["Événement", "Épisodes", "Hausse à 1 mois", "Hausse à 3 mois", "Hausse à 1 an", "Évolution médiane à 1 an"],
               [[l["nom"] + (f'<details><summary>dates</summary>{l["dates"]}</details>' if l["n"] else ""), l["n"] or "", *[pc(l[f"p{h}"]) for h in (21, 63, 252)], sg(l["m252"], 0)] for l in r["evenements"]])
    si = "".join(f"<h3>{p}</h3>" + table(["Stratégie", "Gain par an", "Pire chute", "10 000 $ deviennent", "Temps investi", "Ordres"],
                 [[n, sg(v["annuel"]), sg(v["pire"], 0), eu(v["final"]), pc(v["investi"]), v["ordres"]] for n, v in s.items()]) for p, s in r["sims"].items())
    fr = table(["Placement", "Depuis", "1 jour", "1 mois", "3 mois", "1 an", "10 ans"], [[escape(f["nom"]), f["depuis"], *[pc(f[k]) for k in ("1", "21", "63", "252", "2520")]] for f in r["freq"]])
    al = "".join(f'<p class="alerte">Attention : {escape(a)}</p>' for a in r["alertes"])
    noms = [k for k in r["courbes"] if k != "mois"]
    actu = section_actu(r["actu"], next(e["base"] for e in sp if e["h"] == 252 and e["seuil"] == .10), r.get("veille"))
    marche = section_marche(r, calme, mois, verdict, det)
    details = f"""<h2>La politique et l'économie aident-elles à prévoir ?</h2><p>À droite de 0, le modèle fait mieux que la fréquence historique ; à gauche, moins bien. Le trait montre la marge d'incertitude : s'il touche 0, on ne peut pas conclure.</p>
{legende(JEUX)}<div class="defile" tabindex="0" role="region" aria-label="Graphique, à faire défiler">{foret(choisis)}</div>{detail(ap)}
<p>Effet de chaque famille sur la prévision brute du jour, en points de probabilité. Il explique ce que pense le modèle, pas ce qui va arriver.</p>{eff}
<h2>Quand le modèle annonce 80 %, est-ce que ça monte 8 fois sur 10 ?</h2><p>Hausse du S&amp;P 500 sur 1 mois, tests depuis 2000. Un bon outil suivrait la ligne pointillée.</p>{calibration(m1)}{detail(table(["Annoncé", "Observé", "Jours testés"], [[pc(c["prevu"]), pc(c["reel"]), c["n"]] for c in m1["calib"]]))}
<h2>Que s'est-il passé après les grands chocs ?</h2><p>S&amp;P 500 depuis 1986. Avec 7 à 30 épisodes par ligne, un écart de 10 ou 15 points peut venir du hasard. Les seuils sont calculés après coup : c'est une description, pas une règle à suivre.</p>{ev}
<h2>Et si on avait suivi ces règles ?</h2><p>10 000 $ placés sur le S&amp;P 500 dividendes compris, décision une fois par mois, 0,2 % de frais par mouvement, sans levier, sans vente à découvert, argent en attente à 0 %. Impôts et change non comptés. Sur le graphique, chaque ligne horizontale double la précédente.</p>
{legende(noms)}<div class="defile" tabindex="0" role="region" aria-label="Graphique, à faire défiler">{lignes(r['courbes'])}</div>{si}<p>Une stratégie qui gagne sur une période et perd sur l'autre n'est pas un avantage prouvé.</p>
<h2>Fréquence de hausse sur tout l'historique</h2>{fr}<p class="d">Hors dividendes pour les indices. Les ETF ont une histoire courte et surtout haussière : un 100 % à 10 ans n'est pas une garantie.</p>
<h2>Limites à garder en tête</h2><ul><li>Une guerre, une élection ou une décision de la Fed n'entre dans le modèle que par ses effets mesurés (indices de presse, taux).</li>
<li>Les probabilités de guerre et d'élection n'entrent pas dans le modèle : leur historique est trop court pour vérifier qu'elles aident à prévoir le marché. L'outil les enregistre à chaque lancement pour pouvoir les noter plus tard.</li>
<li>Les indices politique et géopolitique viennent surtout de la presse américaine et anglophone.</li><li>Chaque donnée est utilisée avec son retard de publication, mais le chômage, l'inflation et la production sont pris dans leur version corrigée après coup.</li>
<li>À 1 an, il n'y a qu'environ 26 périodes indépendantes depuis 2000 : c'est peu.</li></ul>
"""
    fiab = section_entrainement(r["entrainement"], r["carnet"]).replace("<h2>Carnet", section_entr_actions() + section_recherche() + section_boucle(r["boucle"]) + "<h2>Carnet", 1)
    sec = {"action": section_action(r["actions"], r["actu"], r.get("veille")), "marche": marche, "actualite": actu,
           "entrainement": '<h2>Peut-on lui faire confiance ?</h2><p>Sur l\'ampleur des mouvements, oui. Sur leur sens, non : voici ses examens, erreurs comprises.</p><div class="bloc">' + chapitres(fiab) + "</div>",
           "details": '<h2>Sous le capot</h2><p>Les tests complets, pour vérifier par toi-même.</p><div class="bloc">' + chapitres(details) + "</div>" + """<p class="d bloc">Sources : Yahoo Finance (cours), FRED (taux, crédit, VIX, chômage, inflation, incertitude politique de Baker, Bloom et Davis), Caldara et Iacoviello (risque géopolitique), Kalshi et Manifold (probabilités d'événements), Fed et 34 médias de tous bords (titres), listés avec leur propriétaire dans « Le dessous des cartes ».</p>
"""}
    nav = '<nav role="tablist" aria-label="Rubriques">' + "".join(f'<button type="button" role="tab" data-v="{k}" aria-selected="{"true" if k == "action" else "false"}"><span><svg viewBox="0 0 24 24" aria-hidden="true"><path d="{p}"/></svg></span>{n}</button>' for k, n, p in ONGLETS) + "</nav>"
    d = Path(__file__).parent
    h = f"""<!DOCTYPE html><html lang="fr"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1,viewport-fit=cover"><title>Outil marché</title><meta name="description" content="Un avis de prudence sur 116 actions, les probabilités du marché et de l'actualité."><meta name="robots" content="noindex"><meta name="theme-color" media="(prefers-color-scheme: light)" content="#ffffff"><meta name="theme-color" media="(prefers-color-scheme: dark)" content="#0e1013"><meta name="mobile-web-app-capable" content="yes"><meta name="apple-mobile-web-app-title" content="Marché"><link rel="apple-touch-icon" href="icone.png"><link rel="icon" href="icone.png"><link rel="manifest" href="manifest.json"><style>{style()}</style></head><body><div class="haut"><div>{nav}
<header class="container entete"><h1 class="marque">Outil marché</h1><span class="d">Données du {jour}</span></header></div></div><main class="container">{al}{"".join(f'<section data-s="{k}">{sec[k]}</section>' for k, *_ in ONGLETS)}</main><div id="b"></div>
<script type="application/json" id="dc">{json.dumps(r["courbes"], ensure_ascii=False)}</script><script>{(d / "avis.js").read_text()}{(d / "action.js").read_text().replace("//GRAPHE", (d / "graphe.js").read_text(), 1)}</script></body></html>"""
    f = d / "rapport.html"; f.write_text(typographie(h))
    return f
