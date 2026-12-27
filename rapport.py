"""Écrit rapport.html, une page autonome lisible hors ligne."""
import json, math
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

CSS = """
:root,:root[data-theme=light]{color-scheme:light;--f:#fff;--g:#f5f5f4;--t:#191919;--t2:#666;--l:#e3e3e1;--s1:#257de0;--s2:#f47230;--s3:#00b894;--s4:#f2a600}
@media(prefers-color-scheme:dark){:root:not([data-theme=light]){color-scheme:dark;--f:#191919;--g:#242424;--t:#efefef;--t2:#9c9c9c;--l:#383838;--s1:#338ced;--s2:#e76624;--s3:#00a888;--s4:#d28e05}}
:root[data-theme=dark]{color-scheme:dark;--f:#191919;--g:#242424;--t:#efefef;--t2:#9c9c9c;--l:#383838;--s1:#338ced;--s2:#e76624;--s3:#00a888;--s4:#d28e05}
*{box-sizing:border-box}body{margin:0;background:var(--f);color:var(--t);font:16px/1.55 -apple-system,system-ui,sans-serif}
main{max-width:920px;margin:auto;padding:40px 20px 80px}h1{font-size:30px;line-height:1.2;margin:0 0 8px}h2{font-size:21px;margin:52px 0 6px}
p{max-width:70ch;margin:8px 0}.d{color:var(--t2)}.tuiles{display:grid;grid-template-columns:repeat(4,1fr);gap:12px;margin:18px 0}
.tuile{background:var(--g);border-radius:10px;padding:16px}.tuile b{display:block;font-size:34px;line-height:1.15;margin:4px 0}.tuile small{color:var(--t2);display:block}
@media(max-width:640px){.tuiles{grid-template-columns:1fr 1fr}}
.defile{overflow-x:auto}table{border-collapse:collapse;width:100%;font-size:14.5px;margin:12px 0;font-variant-numeric:tabular-nums}
th{text-align:left;color:var(--t2);font-weight:500}th,td{padding:8px 12px 8px 0;border-bottom:1px solid var(--l);vertical-align:top}
.legende{display:flex;flex-wrap:wrap;gap:6px 18px;font-size:14px;margin:12px 0 4px}.legende i{display:inline-block;width:10px;height:10px;border-radius:5px;margin-right:6px}
svg{width:100%;height:auto;display:block}svg text{fill:var(--t2);font-size:13px}svg .n{fill:var(--t)}.gr{stroke:var(--l)}.ref{stroke:var(--t2);stroke-width:1.5;stroke-dasharray:6 4}
.jauge{height:8px;min-width:110px;background:var(--l);border-radius:4px}.jauge i{display:block;height:8px;border-radius:4px;background:var(--s1)}
a{color:inherit}a.d{color:var(--t2)}h3{margin:30px 0 4px;font-size:17px}ul.t{padding-left:18px;margin:6px 0}select,input[type=range]{font:inherit;max-width:100%;width:420px;margin-top:6px;accent-color:var(--s1)}select{padding:8px;border-radius:8px;border:1px solid var(--l);background:var(--f);color:var(--t)}td{min-width:84px}td:first-child{min-width:110px}details{margin:8px 0}summary{cursor:pointer;color:var(--t2);font-size:14px}.alerte{background:var(--g);padding:12px 16px;border-radius:10px}
nav{position:sticky;top:0;z-index:5;background:var(--f);border-bottom:1px solid var(--l);display:flex;justify-content:center}
nav button{font:inherit;font-size:15px;color:var(--t2);background:none;border:0;border-bottom:2px solid transparent;padding:0 16px;min-height:48px;cursor:pointer}
nav button[aria-selected=true]{color:var(--t);border-color:var(--s1);font-weight:600}nav button:focus-visible{outline:2px solid var(--s1);outline-offset:-3px}
section[hidden]{display:none}section>h2:first-child{margin-top:8px}ul.ep{list-style:none;padding:0}ul.ep li{padding:12px 0;border-bottom:1px solid var(--l)}
@media(max-width:640px){main{padding:24px 16px 100px}h1{font-size:26px}nav{position:fixed;top:auto;bottom:0;left:0;right:0;border-bottom:0;border-top:1px solid var(--l);padding-bottom:env(safe-area-inset-bottom,0)}
nav button{flex:1;padding:0 2px;font-size:13px;min-height:56px;border-bottom:0;border-top:2px solid transparent}select{font-size:16px;width:100%}input[type=range]{width:100%;height:44px}
thead{display:none}table,tbody{display:block}tr{display:block;padding:12px 0;border-bottom:1px solid var(--l)}td{display:flow-root;border:0;padding:3px 0 3px 45%}td::before{content:attr(data-l);float:left;width:78%;margin-left:-82%;color:var(--t2)}
td:first-child{padding-left:0;font-weight:600}td:first-child::before{display:none}td:empty{display:none}summary{min-height:32px}.defile svg{min-width:640px}}
#b{position:fixed;pointer-events:none;background:var(--t);color:var(--f);padding:7px 10px;border-radius:6px;font-size:13px;white-space:pre-line;display:none;z-index:9;max-width:290px}
"""
JS = """
const O=[...document.querySelectorAll('nav button')],V=n=>{if(!O.some(x=>x.dataset.v==n))n='marche';O.forEach(x=>x.setAttribute('aria-selected',x.dataset.v==n));
document.querySelectorAll('section').forEach(x=>x.hidden=x.dataset.s!=n)};O.forEach(x=>x.onclick=()=>{V(x.dataset.v);try{history.replaceState(null,'','#'+x.dataset.v)}catch(e){}scrollTo(0,0)});
V(location.hash.slice(1));addEventListener('hashchange',()=>V(location.hash.slice(1)));
const b=document.getElementById('b');function m(e,t){b.textContent=t;b.style.display='block';const r=b.getBoundingClientRect();
b.style.left=Math.max(4,Math.min(e.clientX+14,innerWidth-r.width-8))+'px';b.style.top=Math.max(4,e.clientY-r.height-12)+'px'}
document.querySelectorAll('[data-t]').forEach(x=>{x.onpointermove=e=>m(e,x.dataset.t);x.onpointerleave=()=>b.style.display='none'});
const s=document.getElementById('courbes'),D=JSON.parse(document.getElementById('dc').textContent),c=document.getElementById('curseur');
s.onpointermove=e=>{const r=s.getBoundingClientRect(),x=(e.clientX-r.left)*880/r.width,n=D.mois.length,i=Math.max(0,Math.min(n-1,Math.round((x-60)/800*(n-1))));
const X=60+800*i/(n-1);c.setAttribute('x1',X);c.setAttribute('x2',X);c.style.display='';
m(e,D.mois[i]+'\\n'+Object.keys(D).filter(k=>k!='mois').map(k=>k+' : '+D[k][i].toLocaleString('fr-FR')+' $').join('\\n'))};
s.onpointerleave=()=>{b.style.display='none';c.style.display='none'};
const S=document.getElementById('sim');if(S){const g=i=>document.getElementById(i),f=()=>{const p=+g('sp').value,q=g('sq').value/100,B=+S.dataset.base;
g('sqv').textContent=Math.round(q*100)+' %';g('sr').textContent=((p*q+(1-p)*B)*100).toFixed(1).replace('.',',')+' %'};try{const k=JSON.parse(sessionStorage.sim||'0');if(k){g('sp').selectedIndex=k[0];g('sq').value=k[1]}}catch(e){}
g('sp').onchange=g('sq').oninput=()=>{f();try{sessionStorage.sim=JSON.stringify([g('sp').selectedIndex,g('sq').value])}catch(e){}};f()}
"""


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


def section_fourchettes(l):
    lig = [[f'{escape(e["marche"])}, {e["nom"]}', f'<b>{sg(e["bas"], 0)} à {sg(e["haut"], 0)}</b>', f'{e["cours"]*(1+e["bas"]):,.0f} à {e["cours"]*(1+e["haut"]):,.0f} points'.replace(",", " "),
            f'{pc(e["couverture"])} du temps' + (" (un peu trop large)" if e["couverture"] > .88 else "")] for e in l]
    return f"""<h2>Fourchettes : jusqu'où ça peut aller</h2><p>Environ 8 chances sur 10 que le marché finisse dans la fourchette. C'est la partie de l'outil qui a réussi son examen : la dernière colonne dit combien de fois c'était juste depuis 2016.</p>
{table(["Marché et durée", "Variation", "Niveau de l'indice", "Resté dedans depuis 2016"], lig)}<p class="d">Il reste 2 chances sur 10 d'en sortir, parfois de beaucoup. Hors dividendes.</p>"""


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


def evolution(i):
    if i["avant"] is None: return '<span class="d">inconnue</span>'
    d = round(i["p"] * 100) - round(i["avant"] * 100)
    return "stable" if d == 0 else f"{'▲ +' if d > 0 else '▼ −'}{abs(d)} pts"


def prob(v):
    return "moins de 1 %" if v < .01 else pc(v)


def section_actu(a, base):
    if not a["questions"]:
        return "<h2>Guerres, élections et économie : ce que dit l'actualité</h2><p class='alerte'>Aucune probabilité reçue. Vérifie ta connexion, puis relance l'outil.</p>"
    def presse(q):
        if not q["titres"]: return '<span class="d">aucun titre récent</span>'
        l = "".join(f'<li><a href="{escape(t["lien"])}" rel="noopener noreferrer" target="_blank">{escape(t["titre"])}</a> <span class="d">({escape(t["source"])})</span></li>' for t in q["titres"])
        return f'<details><summary>{q["n_articles"]} titre{"s" if q["n_articles"] > 1 else ""}</summary><ul class="t">{l}</ul></details>'
    def ident(q):
        return (f'<b>{escape(q["nom"])}</b><br><a class="d" href="{escape(q["lien"])}" rel="noopener noreferrer" target="_blank">{escape(q["question"])}</a>'
                f'<br><span class="d">{escape(q["canal"])}</span>')
    fiab = lambda q: f'{q["solide"]}<br><span class="d">{escape(q["source"])}, {escape(q["suivi"])}</span>'
    qs = a["questions"]; gu = sorted((q for q in qs if q["rubrique"] == "guerre"), key=lambda q: -(q["un_an"] or 0))
    # mouvements des 30 derniers jours, sur les questions les plus suivies seulement
    mv = sorted(((abs(i["p"] - i["avant"]), q, i) for q in qs if q["solide"] != "faible" for i in q["issues"][:1] if i["avant"] is not None), key=lambda x: -x[0])[:4]
    bouge = "".join(f'<li><b>{escape(q["nom"])}</b>{"" if i["nom"] == "Oui" else ", " + escape(i["nom"])} : {prob(i["avant"])} → <b>{prob(i["p"])}</b></li>' for d, q, i in mv if d >= .03)
    tg = table(["Risque", "Probabilité avant l'échéance", "Ramenée à 12 mois", "Sur 30 jours", "Fiabilité", "Presse (7 jours)"],
               [[ident(q), f'{prob(q["issues"][0]["p"])}<br><span class="d">échéance dans {q["jours"]/365:.1f} ans</span>'.replace(".", ",", 1) if q["jours"] > 400 else prob(q["issues"][0]["p"]),
                 f'<b>{prob(q["un_an"])}</b>' if q["un_an"] is not None else "", evolution(q["issues"][0]), fiab(q), presse(q)] for q in gu])
    def bloc(rub, titre):
        l = [q for q in qs if q["rubrique"] in rub]
        return "" if not l else f"<h3>{titre}</h3>" + table(["Question", "Probabilités", "Sur 30 jours", "Fiabilité", "Presse (7 jours)"],
            [[ident(q), "<br>".join(f'<b>{prob(i["p"])}</b> {escape(i["nom"])}' if q["forme"] == "liste" else f'<b>{prob(i["p"])}</b>' for i in q["issues"]),
              "<br>".join(evolution(i) for i in q["issues"][:2]), fiab(q), presse(q)] for q in l])
    opt = "".join(f'<option value="{q["un_an"]:.4f}"{" selected" if "Taïwan" in q["nom"] else ""}>{escape(q["nom"])} ({prob(q["un_an"])} sur 12 mois)</option>' for q in gu if q["un_an"])
    sim = "" if not opt else f"""<h3>Et si ça arrivait ? Simulateur</h3><p>En temps normal, le S&amp;P 500 perd au moins 10 % à un moment de l'année dans {pc(base)} des cas. Choisis un événement et ta propre hypothèse de choc.</p>
<div class="alerte" id="sim" data-base="{base:.4f}"><p><label>Événement<br><select id="sp">{opt}</select></label></p>
<p><label>S'il arrive, chance que le marché perde 10 % ou plus : <b id="sqv"></b><br><input id="sq" type="range" min="0" max="100" step="5" value="80"></label></p>
<p aria-live="polite">Risque de chute de 10 % dans l'année : {pc(base)} → <b id="sr"></b></p></div>
<p class="d">Le 80 % de départ est une hypothèse, pas une mesure. Le risque habituel contient déjà une part de chocs de ce type : le résultat est donc plutôt un maximum.</p>"""
    return f"""<h2>Guerres, élections et économie : ce que dit l'actualité</h2><p class="d">Lu le {a["quand"]}, avec {a["n_articles"]} titres de presse des 7 derniers jours.</p>
<p>Ces probabilités viennent de marchés de prévision, où beaucoup de gens misent sur la réponse et la corrigent à chaque nouvelle. L'outil les lit, il ne parie pas. Les titres de presse aident à comprendre, ils n'entrent pas dans le calcul.</p>
{f"<p><b>Ce qui a le plus bougé en 30 jours</b></p><ul>{bouge}</ul>" if bouge else ""}
<h3>Risques de guerre</h3>{tg}<p class="d">La colonne « 12 mois » suppose un risque constant dans le temps, pour comparer des échéances différentes. Fiabilité faible = peu de participants : prends-la comme un ordre de grandeur.</p>
{bloc(("conflit",), "Conflits en cours")}{bloc(("election", "politique"), "Élections et politique")}{bloc(("eco",), "Économie")}{sim}"""


ONGLETS = [("marche", "Marché"), ("actualite", "Actualité"), ("entrainement", "Entraînement"), ("details", "Détails")]


def onglets(h):
    """Range chaque chapitre dans un onglet."""
    avant, reste = h.split("<main>", 1); corps, apres = reste.split("</main>", 1)
    bouts = corps.split("<h2>"); sec = {k: "" for k, _ in ONGLETS}; sec["marche"] = bouts[0]
    for b in bouts[1:]:
        k = ("actualite" if b.startswith("Guerres") else "marche" if b.startswith(("Toutes les prob", "Où en est", "Fourchettes"))
             else "entrainement" if b.startswith(("Ce que l'outil a appris", "Carnet", "La grande boucle")) else "details")
        sec[k] += "<h2>" + b
    nav = '<nav role="tablist" aria-label="Rubriques">' + "".join(f'<button role="tab" data-v="{k}" aria-selected="false">{n}</button>' for k, n in ONGLETS) + "</nav>"
    return avant + nav + "<main>" + "".join(f'<section data-s="{k}"{"" if k == "marche" else " hidden"}>{v}</section>' for k, v in sec.items()) + "</main>" + apres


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
    tuiles = "".join(f'<div class="tuile">Hausse sur {e["nom"]}<b>{pc(e["retenue"])}</b><small>{"modèle validé" if e["fiable"] else "fréquence historique"}</small></div>' for e in ha)
    det = table(["Marché", "Question", "Retenue", "Historique depuis 1990", "Modèle brut", "Modèle fiable ?"],
                [[escape(e["marche"]), ("Hausse sur " if e["seuil"] is None else "") + e["nom"], f"<b>{pc(e['retenue'])}</b>", pc(e["base"]), pc(e["modele"]), "oui" if e["fiable"] else "non"] for e in E])
    ctx = table(["Famille", "Indicateur", "Niveau par rapport au passé (depuis 1990)", ""],
                [[c["famille"], c["nom"], f'<div class="jauge"><i style="width:{c["rang"]*100:.0f}%"></i></div>', f'plus haut que {pc(c["rang"])} des jours'] for c in r["contexte"]])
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
    actu = section_actu(r["actu"], next(e["base"] for e in sp if e["h"] == 252 and e["seuil"] == .10))
    h = f"""<!DOCTYPE html><html lang="fr"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>Outil marché</title><meta name="robots" content="noindex"><meta name="theme-color" content="#191919"><meta name="apple-mobile-web-app-capable" content="yes"><meta name="apple-mobile-web-app-title" content="Marché"><link rel="apple-touch-icon" href="icone.png"><link rel="icon" href="icone.png"><link rel="manifest" href="manifest.json"><meta name="claude:search" content="Application de suivi des marchés en français : probabilités de hausse et de chute du S&amp;P 500, probabilités de guerres et d'élections, carnet de prédictions corrigées et simulateur de choc. Quatre onglets, pensée pour le téléphone."><style>{CSS}</style></head><body><main>
<h1>Le marché va-t-il monter ou baisser ?</h1><p class="d">S&amp;P 500, données au {jour}. Outil d'étude, pas un conseil d'achat ou de vente.</p>{al}
<div class="tuiles">{tuiles}</div>{verdict}
<p><b>Secousses attendues :</b> le mois à venir s'annonce {calme} la moyenne, avec un mouvement typique d'environ ±{pc(mois,1)} sur le mois. Cette prévision-là a fait ses preuves : elle réduit l'erreur de {pc(r['vol']['r2_moyenne'])} par rapport à la moyenne historique. Elle ne dit pas dans quel sens ça bougera.</p>
{section_fourchettes(r["ampleur"])}
{actu}
{{ENTRAINEMENT}}
<h2>Toutes les probabilités du marché</h2><p class="d">Une « chute » compte dès que le cours passe une fois sous le seuil pendant la période, même s'il remonte ensuite.</p>{det}
<h2>Où en est le monde aujourd'hui</h2><p>Chaque indicateur est comparé à tous les jours depuis 1990. Un niveau élevé n'est ni bon ni mauvais en soi.</p>{ctx}
<h2>La politique et l'économie aident-elles à prévoir ?</h2><p>À droite de 0, le modèle fait mieux que la fréquence historique ; à gauche, moins bien. Le trait montre la marge d'incertitude : s'il touche 0, on ne peut pas conclure.</p>
{legende(JEUX)}<div class="defile">{foret(choisis)}</div>{detail(ap)}
<p>Effet de chaque famille sur la prévision brute du jour, en points de probabilité. Il explique ce que pense le modèle, pas ce qui va arriver.</p>{eff}
<h2>Quand le modèle annonce 80 %, est-ce que ça monte 8 fois sur 10 ?</h2><p>Hausse du S&amp;P 500 sur 1 mois, tests depuis 2000. Un bon outil suivrait la ligne pointillée.</p>{calibration(m1)}{detail(table(["Annoncé", "Observé", "Jours testés"], [[pc(c["prevu"]), pc(c["reel"]), c["n"]] for c in m1["calib"]]))}
<h2>Que s'est-il passé après les grands chocs ?</h2><p>S&amp;P 500 depuis 1986. Avec 7 à 30 épisodes par ligne, un écart de 10 ou 15 points peut venir du hasard. Les seuils sont calculés après coup : c'est une description, pas une règle à suivre.</p>{ev}
<h2>Et si on avait suivi ces règles ?</h2><p>10 000 $ placés sur le S&amp;P 500 dividendes compris, décision une fois par mois, 0,2 % de frais par mouvement, sans levier, sans vente à découvert, argent en attente à 0 %. Impôts et change non comptés. Sur le graphique, chaque ligne horizontale double la précédente.</p>
{legende(noms)}<div class="defile">{lignes(r['courbes'])}</div>{si}<p>Une stratégie qui gagne sur une période et perd sur l'autre n'est pas un avantage prouvé.</p>
<h2>Fréquence de hausse sur tout l'historique</h2>{fr}<p class="d">Hors dividendes pour les indices. Les ETF ont une histoire courte et surtout haussière : un 100 % à 10 ans n'est pas une garantie.</p>
<h2>Limites à garder en tête</h2><ul><li>Une guerre, une élection ou une décision de la Fed n'entre dans le modèle que par ses effets mesurés (indices de presse, taux).</li>
<li>Les probabilités de guerre et d'élection n'entrent pas dans le modèle : leur historique est trop court pour vérifier qu'elles aident à prévoir le marché. L'outil les enregistre à chaque lancement pour pouvoir les noter plus tard.</li>
<li>Les indices politique et géopolitique viennent surtout de la presse américaine et anglophone.</li><li>Chaque donnée est utilisée avec son retard de publication, mais le chômage, l'inflation et la production sont pris dans leur version corrigée après coup.</li>
<li>À 1 an, il n'y a qu'environ 26 périodes indépendantes depuis 2000 : c'est peu.</li></ul>
<p class="d">Sources : Yahoo Finance (cours), FRED (taux, crédit, VIX, chômage, inflation, incertitude politique de Baker, Bloom et Davis), Caldara et Iacoviello (risque géopolitique), Kalshi et Manifold (probabilités d'événements), Le Monde, France 24, BBC, Al Jazeera et Fed (titres).</p>
</main><div id="b"></div><script type="application/json" id="dc">{json.dumps(r['courbes'], ensure_ascii=False)}</script><script>{JS}</script></body></html>"""
    h = onglets(h.replace("{ENTRAINEMENT}", section_entrainement(r["entrainement"], r["carnet"]).replace("<h2>Carnet", section_boucle(r["boucle"]) + "<h2>Carnet", 1)))
    f = Path(__file__).parent / "rapport.html"; f.write_text(h)
    return f
