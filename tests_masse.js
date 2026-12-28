// Campagne massive : node tests_masse.js [nombre] [graine]. Le juge est réécrit à part, il n'utilise pas avis.js.
const {avis,lireQuestion}=require('./avis.js'),fs=require('fs');
const T=JSON.parse(fs.readFileSync(__dirname+'/resultats.json')).actions.titres,N=+(process.argv[2]||1e5);let s=+(process.argv[3]||1)>>>0;
const R=()=>{s=s+0x6D2B79F5|0;let t=Math.imul(s^s>>>15,1|s);t=t+Math.imul(t^t>>>7,61|t)^t;return((t^t>>>14)>>>0)/4294967296},P=a=>a[Math.floor(R()*a.length)];
const KO={},nb={},ko=(id,ex)=>{(KO[id]??={n:0,ex:[]}).n++;if(KO[id].ex.length<4)KO[id].ex.push(ex)},ok=(id,c,ex)=>{nb[id]=(nb[id]||0)+1;if(!c)ko(id,ex())};
const D=[21,63,252,1260],somme=()=>P([()=>Math.round(R()*500),()=>Math.round(R()*1e4),()=>+(R()*1e3).toFixed(2),()=>R()*1e7,()=>1,()=>.01])();
function juge(x,o){let g=0;const up=n=>g=Math.max(g,n);if(!o.coussin)up(2);if(o.duree<252)up(2);else if(o.duree<1260)up(1);
 const cap=Math.min(.1,.02/Math.max(.05,-x.b252));if(o.total==null)up(1);else{const w=(o.montant+o.deja)/(Math.max(o.total,o.deja)+o.montant);if(w>2*cap)up(2);else if(w>cap*1.001)up(1)}
 if(o.montant>0&&o.frais>0&&2*o.frais/o.montant>.02)up(1);if(x.perte||x.per==null||x.per>50)up(1);if(o.tri)up({oui:0,verifier:1,non:2}[x.tri]);return g}
const phrases=[(m,a,d)=>`Est-ce que je mets ${m} dans ${a} pendant ${d} ?`,(m,a,d)=>`${m} ${a} ${d}`,(m,a,d)=>`je veux acheter ${a}, ${m}, ${d}`,(m,a,d)=>`${a} ${d} ${m}`,(m,a,d)=>`Dis-moi si ${m} sur ${a} c'est bien pour ${d}`,(m,a,d)=>`J’ai ${m} à placer (${a}) sur ${d}…`,(m,a,d)=>`${a} : ${m} ; ${d} !`];
const montants=()=>{const e=1+Math.floor(R()*9999),c=P(['00','50','99']);return P([[`${e} €`,e],[`${e}€`,e],[`${e} euros`,e],[`${e.toLocaleString('fr-FR')} €`,e],[`${e},${c} €`,+`${e}.${c}`],[`${e}.${c} €`,+`${e}.${c}`],[`${e} EUR`,e],[`€${e}`,e],[`${e%90+1}k€`,(e%90+1)*1000],[`${e%90+1} 000 €`,(e%90+1)*1000]])};
const durees=()=>P([['1 mois',21],['3 mois',63],['6 mois',63],['12 mois',252],['18 mois',252],['1 an',252],['2 ans',252],['3 ans',1260],['5 ans',1260],['10 années',1260],['un an',252],['deux ans',252],['cinq ans',1260],['trois mois',63],['2 semaines',21],['10 jours',21],['une semaine',21]]);
const noms=x=>{const m=x.nom.match(/^(.*?)(?: \((.*)\))?$/),b=[m[1],m[2]].filter(Boolean);return P([...b,...b.map(n=>n.toUpperCase()),...b.map(n=>n.toLowerCase()),...b.map(n=>n.normalize('NFD').replace(/[\u0300-\u036f]/g,'')),...b.map(n=>n.replace(/'/g,'’')),...b.map(n=>n.replace(/-/g,' '))])};
const rien=["dis moi si c'est bien de placer 100 €","quel est le coût de 50 euros","je mets tout sur le livret 200 €","","   ","<script>alert(1)</script>","😀😀 100 €","a".repeat(5000),"faut-il attendre 3 mois ?","combien ça coûte ?","je dis oui","1e999 €","-","((((","100 € dans Zorglub","le chat dort","cat","all in"];
for(let i=0;i<N;i++){const x=P(T),k=i%10;
 if(k<6){const o={montant:R()<.1?0:somme(),deja:R()<.6?0:somme(),total:R()<.1?null:R()<.05?0:somme(),duree:P(D),coussin:R()<.6,tri:R()<.5,frais:P([0,0,1,2.5,10])};if(!o.montant&&!o.deja)o.deja=5;
  let r;try{r=avis(x,o)}catch(e){ko('AVIS-plante',[x.nom,o,e.message]);continue}const X=()=>[x.nom,o,r.titre,r.raisons.map(q=>q.t)];
  if(k==0)ok('AVIS-verdict-juge',r.g===juge(x,o),X);
  else if(k==1)ok('AVIS-textes-propres',!/NaN|undefined|null|Infinity/.test(JSON.stringify([r.titre,r.raisons.map(q=>[q.t,q.c||'']),r.change]))&&r.raisons.length>0,X);
  else if(k==2){const c=avis(x,{...o,coussin:true}),l=avis(x,{...o,duree:1260});ok('AVIS-prudence-monotone',c.g<=r.g&&l.g<=r.g,X)}
  else if(k==3){const q={...o,frais:0,montant:o.montant||1};ok('AVIS-plus-gros-jamais-mieux',avis(x,{...q,montant:q.montant*(1+R()*5)}).g>=avis(x,q).g,()=>[x.nom,q])}
  else if(k==4){ // le montant conseillé doit lui-même respecter le repère
    if(r.place!=null&&!r.garde&&r.place>=1){const v=avis(x,{...o,montant:Math.floor(r.place)});ok('AVIS-montant-conseillé-accepté',v.poids<=v.max*1.001,()=>[x.nom,o,{conseil:r.place,poids:v.poids,max:v.max}])}else ok('AVIS-montant-conseillé-accepté',r.place==null||r.place>=0,X)}
  else ok("AVIS-raison-grave-en-tete",r.raisons[0].g===r.g&&(r.g==0||r.change.length>0),X)}
 else if(k<9){const [m,v]=montants(),[d,j]=durees(),n=noms(x),q=P(phrases)(m,n,d);let r;try{r=lireQuestion(q,T)}catch(e){ko('LIRE-plante',[q,e.message]);continue}
  if(k==6)ok('LIRE-action',r.i!=null&&T[r.i].nom===x.nom,()=>[q,r.i==null?null:T[r.i].nom]);else if(k==7)ok('LIRE-montant',Math.abs(r.montant-v)<.001,()=>[q,r.montant,v]);else ok('LIRE-duree',r.duree===j,()=>[q,r.duree,j])}
 else{const q=P(rien);let r;try{r=lireQuestion(q,T);ok('LIRE-pas-d-action-inventée',r.i==null,()=>[q.slice(0,60),T[r.i].nom])}catch(e){ko('LIRE-plante',[q.slice(0,60),e.message])}}}
console.log(JSON.stringify({total:N,nb,KO}));
