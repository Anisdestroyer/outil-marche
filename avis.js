// Règles de l'onglet « Une action ». Mêmes règles pour tous, aucune prévision du sens du marché.
const sansAccent=s=>s.normalize('NFD').replace(/[\u0300-\u036f]/g,'').toLowerCase().replace(/[’']/g,' ');
const pct=v=>(v<0?'−':'')+Math.abs(v*100).toFixed(0)+'\u00a0%',euro=v=>Math.round(v).toLocaleString('fr-FR')+'\u00a0€';
const plat=s=>sansAccent(s).replace(/[?!;:()\-…"«»]|[.,](?!\d)/g,' ').replace(/\s+/g,' ').trim();
const NB={un:1,une:1,deux:2,trois:3,quatre:4,cinq:5,six:6,sept:7,huit:8,neuf:9,dix:10,quinze:15,vingt:20};
const SURNOMS={'Alphabet (Google)':['youtube'],'ExxonMobil':['exxon','exxon mobil'],'TotalEnergies':['total energies'],'LVMH':['louis vuitton'],"McDonald's":['mcdonalds','mcdo','mc donald s'],'JPMorgan':['jp morgan'],'Coca-Cola':['coca'],'PepsiCo':['pepsi'],"L'Oréal":['loreal'],'Novo Nordisk':['novo'],'GE Aerospace':['general electric'],'Procter & Gamble':['procter','procter et gamble'],'Johnson & Johnson':['johnson et johnson'],'Dassault Systèmes':['dassault systemes'],'STMicroelectronics':['stmicro'],'Société Générale':['socgen']};
function lireQuestion(q,T){
  const s=' '+plat(q)+' ',brut=' '+q.replace(/[^\p{L}\p{N}.\-]/gu,' ')+' ';let ou=null,l=0;
  T.forEach((x,i)=>{const p=x.nom.match(/^(.*?)(?:\s*\((.*)\))?$/),essai=(n,vu)=>{if(vu&&n.length>l){ou=i;l=n.length}};
    [p[1],p[2]].filter(Boolean).concat(SURNOMS[x.nom]||[]).forEach(n=>{n=plat(n);essai(n,s.includes(' '+n+' '))});
    if(x.t.length>2)essai(x.t,brut.includes(' '+x.t+' '));                            // code boursier : en majuscules seulement (« dis » n'est pas Disney)
    if(x.nom=='TotalEnergies')essai('total',/ (dans|sur|chez|action|actions|acheter|vendre|garder) total /.test(s))});
  const n='((?:\\d{1,3}(?: \\d{3})+(?!\\d)|\\d+)(?:[.,]\\d+)?)',m=s.match(new RegExp(n+'\\s*(k|mille)?\\s*(?:€|euros?\\b|eur\\b)'))||s.match(new RegExp('€\\s*'+n+'\\s*(k\\b)?')),
    d=s.match(new RegExp('(?:^| )(\\d+|'+Object.keys(NB).join('|')+')\\s*(jours?|semaines?|mois|ans?|annees?)\\b'));let duree=null;
  if(d){const v=(NB[d[1]]||+d[1])*({j:1/30,s:7/30,m:1,a:12}[d[2][0]]);duree=v<=1?21:v<=6?63:v<36?252:1260}
  return{i:ou,montant:m?+(parseFloat(m[1].replace(/[\s\u00a0\u202f]/g,'').replace(',','.'))*(m[2]?1000:1)).toFixed(2):null,duree}}
function avis(x,o){ // o : montant, deja, total, duree (séances), coussin, tri, frais
  const R=[],add=(g,t,c,n)=>R.push({g,t,c,n}),garde=!(o.montant>0),mise=(o.montant||0)+(o.deja||0);
  const perte=Math.max(.05,-x.b252),max=Math.min(.10,.02/perte);
  // total : tout l'argent placé, avant cet achat, action déjà détenue comprise
  const fond=o.total==null?null:Math.max(o.total,o.deja||0)+(o.montant||0),poids=fond?mise/fond:null;
  const avant=fond==null?null:Math.max(o.total,o.deja||0),place=fond==null?null:Math.max(0,(max*avant-(o.deja||0))/(1-max)); // l'argent ajouté grossit aussi le total
  if(!o.coussin)add(2,"Tu n'as pas indiqué d'épargne de sécurité. Un imprévu pourrait t'obliger à vendre au pire moment.","avoir environ 3 mois de dépenses de côté");
  if(o.duree<=63)add(2,"Ta durée est trop courte : sur quelques mois, le résultat tient surtout au hasard.","pouvoir laisser l'argent au moins 3 ans");
  else if(o.duree<1260)add(1,"Ta durée est courte pour une action seule : après une chute, il faut parfois des années pour remonter.","pouvoir laisser l'argent au moins 3 ans");
  if(poids==null)add(1,"Sans le total de tes placements, je ne peux pas dire si la somme est trop grosse.","indiquer le total de tes placements");
  else if(poids>max*1.001)add(poids>2*max?2:1,`Cette action pèserait ${pct(poids)} de tes placements. Vu son risque, le repère est ${pct(max)} au plus.`,garde?`ramener la ligne à ${euro(max*fond)} environ`:place>=1?`mettre ${euro(place)} au plus`:"avoir plus de placements à côté, ou ne rien ajouter");
  else add(0,`Elle pèserait ${pct(poids)} de tes placements, sous le repère de ${pct(max)}.`);
  if(!garde&&o.frais>0){const f=2*o.frais/o.montant;if(f>.02)add(1,`Les frais d'achat et de vente mangent ${(f*100).toFixed(1).replace('.',',')} % de la somme.`,"regrouper les achats ou payer moins de frais")}
  if(x.perte)add(1,`L'entreprise a perdu de l'argent en ${x.annee}.`,"un retour aux bénéfices");
  else if(x.per==null)add(1,"Les comptes gratuits sont incomplets : je ne peux pas juger le prix.","vérifier le prix et les bénéfices dans le rapport annuel");
  else if(x.per>50)add(1,`Elle est très chère : ${Math.round(x.per)} fois ses bénéfices de ${x.annee}. La moindre déception peut coûter gros.`,"un prix plus bas, ou des bénéfices nettement plus hauts");
  else add(0,`Elle vaut ${Math.round(x.per)} fois ses bénéfices de ${x.annee}${x.per>30?", ce qui est élevé":x.per<10?" : c'est bas, souvent parce que le marché s'attend à une baisse des bénéfices":""}.`,undefined,x.per>30||x.per<10);
  if(o.tri){if(x.tri=='non')add(2,`Elle ne passe pas le premier tri islamique (${x.tri_pourquoi}).`,"choisir une action qui passe le tri");
    else if(x.tri=='verifier')add(1,`Critères islamiques à vérifier : ${x.tri_pourquoi}.`,"l'accord d'une personne qualifiée");
    else add(0,"Elle passe le premier tri islamique. Ce n'est pas un avis religieux.")}
  const g=Math.max(...R.map(r=>r.g));R.sort((a,b)=>b.g-a.g);
  return{g,titre:(garde?["Raisonnable à garder","À surveiller ou à alléger","Trop risqué de garder autant"]:["Raisonnable","À limiter","À éviter pour l'instant"])[g],raisons:R,change:R.filter(r=>r.c).map(r=>r.c),max,place,poids,mise,garde}}
if(typeof module!='undefined')module.exports={avis,lireQuestion};
