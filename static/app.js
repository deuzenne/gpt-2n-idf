"use strict";
const $=id=>document.getElementById(id);
let rows=[],history=false,serial=0;
function node(tag,text,cls){const n=document.createElement(tag);n.textContent=text;if(cls)n.className=cls;return n}
function clean(s){const doc=new DOMParser().parseFromString(String(s),"text/html");return doc.body.textContent||""}
function eventText(r){
 const names=[...new Set(r.lines.map(l=>[l.mode,l.name].filter(Boolean).join(" ")).filter(Boolean))];
 const title=clean(r.title).trim(),message=clean(r.message).trim();
 return [names.length?(names.length===1?"Ligne : ":"Lignes : ")+names.join(", "):"",title,message===title?"":message].filter(Boolean).join("\n\n");
}
function copyIcon(copied=false){
 const ns="http://www.w3.org/2000/svg";
 const svg=document.createElementNS(ns,"svg");
 for(const [k,v] of Object.entries({viewBox:"0 0 24 24",width:"20",height:"20",fill:"none",stroke:"currentColor","stroke-width":"1.8","stroke-linecap":"round","stroke-linejoin":"round","aria-hidden":"true",focusable:"false"}))svg.setAttribute(k,v);
 const shapes=copied?[["path",{d:"m5 12 4 4L19 6"}]]:[
  ["rect",{x:"8",y:"8",width:"13",height:"13",rx:"2"}],
  ["path",{d:"M16 5V4a2 2 0 0 0-2-2H4a2 2 0 0 0-2 2v10a2 2 0 0 0 2 2h1"}]
 ];
 for(const [tag,attrs] of shapes){
  const element=document.createElementNS(ns,tag);
  for(const [k,v] of Object.entries(attrs))element.setAttribute(k,v);
  svg.append(element);
 }
 return svg;
}
function copyButton(r){
 const button=node("button","","event-copy");
 button.type="button";
 button.append(copyIcon());
 button.title="Copier";
 button.setAttribute("aria-label","Copier cet événement et ses lignes");
 let timer;
 button.onclick=async()=>{
  const text=eventText(r);
  let copied=false;
  try{
   if(!navigator.clipboard)throw Error();
   await navigator.clipboard.writeText(text);
   copied=true;
  }catch(e){
   // Older iOS/PWA: select the plain text, try legacy copy, keep a
   // selectable field only if automatic clipboard access is refused.
   const field=document.createElement("textarea");
   field.className="event-copy-fallback";
   field.readOnly=true;
   field.value=text;
   field.setAttribute("aria-label","Texte de l’événement à copier manuellement");
   const topRow=button.parentElement;
   topRow.parentElement.querySelector(".event-copy-fallback")?.remove();
   topRow.after(field);
   field.focus();
   field.select();
   field.setSelectionRange(0,field.value.length);
   try{copied=document.execCommand("copy")}catch(_){}
   if(copied)field.remove();
  }
  clearTimeout(timer);
  button.replaceChildren(copyIcon(copied));
  button.classList.toggle("is-copied",copied);
  button.title=copied?"Copié":"Copier";
  button.setAttribute("aria-label",copied?"Événement copié":"Texte sélectionné : utiliser Copier dans le menu");
  timer=setTimeout(()=>{button.replaceChildren(copyIcon());button.classList.remove("is-copied");button.title="Copier";button.setAttribute("aria-label","Copier cet événement et ses lignes")},2200);
 };
 return button;
}
function render(){
 const q=$("search").value.toLocaleLowerCase("fr"),mode=$("mode").value,sev=$("severity").value;
 const matches=rows.filter(r=>(!mode||r.lines.some(l=>l.mode===mode))&&(!sev||r.severity===sev)&&(!q||JSON.stringify(r).toLocaleLowerCase("fr").includes(q)));
 $("count").textContent=matches.length+" information(s)";
 const frag=document.createDocumentFragment();
 matches.forEach(r=>{const a=node("article","");a.dataset.severity=r.severity;
 const top=node("div","","event-top");
 const info=node("div","","event-top-info");
 for(const l of r.lines)info.append(node("span",[l.mode,l.name].filter(Boolean).join(" "),"line"));
 info.append(node("small",[r.severity,r.cause].filter(Boolean).join(" · ")));
 top.append(info,copyButton(r));
 a.append(top,node("h2",clean(r.title)),node("p",clean(r.message),"message"));
 const stops=r.objects.filter(o=>o.type!=="line").map(o=>o.name).filter(Boolean);
 if(stops.length)a.append(node("small",stops.join(" · ")));
 if(r.updated)a.append(node("p","Mise à jour source : "+r.updated));
 frag.append(a)});
 $("feed").replaceChildren(frag);
}
async function load(){
 const id=++serial;
 try{const res=await fetch("/api/traffic?history="+(history?1:0),{cache:"no-store"});if(!res.ok)throw Error();const d=await res.json();if(id!==serial)return;
 rows=d.incidents;const select=$("mode"),prev=select.value;
 select.replaceChildren(new Option("Tous les modes",""),...[...new Set(rows.flatMap(r=>r.lines.map(l=>l.mode)).filter(Boolean))].sort().map(m=>new Option(m,m)));select.value=prev;if(select.selectedIndex<0)select.selectedIndex=0;
 $("status").textContent=d.error?"Source indisponible : "+d.error:d.collecting?"Actualisation en cours":!d.last_success?"En attente de la première collecte":Date.now()/1000-d.last_success>650?"Données anciennes":"Source actualisée";
 $("fresh").textContent=d.last_success?"Dernière collecte réussie : "+new Date(d.last_success*1000).toLocaleString("fr-FR"):"Aucune donnée validée";
 $("version").textContent="v"+d.version+" · build "+d.build;render();
 }catch(e){if(id===serial)$("status").textContent="Serveur indisponible — données non actualisées"}
}
$("refresh").onclick=async()=>{const b=$("refresh");b.disabled=true;try{const r=await fetch("/api/refresh",{method:"POST",headers:{"X-2N-Request":"refresh"}});if(!r.ok)throw Error();$("status").textContent="Collecte demandée…";setTimeout(load,1500);setTimeout(load,8000)}catch(e){$("status").textContent="Actualisation refusée"}finally{setTimeout(()=>b.disabled=false,3000)}};
for(const id of ["active","history"])$(id).onclick=()=>{history=id==="history";$("active").setAttribute("aria-pressed",String(!history));$("history").setAttribute("aria-pressed",String(history));load()};
for(const id of ["search","mode","severity"])$(id).addEventListener("input",render);
load();setInterval(load,300000);document.addEventListener("visibilitychange",()=>{if(!document.hidden)load()});
if("serviceWorker"in navigator)navigator.serviceWorker.register("/sw.js").catch(()=>{});

async function readDiagnostic(){
 const b=$("diag-read"),out=$("diag-report"),copy=$("diag-copy");
 b.disabled=true;copy.disabled=true;
 $("diag-status").textContent="Lecture du dernier échantillon…";
 try{
  const res=await fetch("/api/diagnostic/prim",{cache:"no-store"});
  if(!res.ok)throw Error();
  const d=await res.json();
  out.value=d.report;copy.disabled=!out.value;
  $("diag-status").textContent=d.available?"Rapport prêt à copier.":d.collecting?"Collecte en cours. Réessayer dans quelques instants.":"Pas encore d’échantillon. Utiliser Refresh puis relire.";
 }catch(e){out.value="";$("diag-status").textContent="Diagnostic indisponible. Recharge la page."}
 finally{b.disabled=false}
}
$("diag-read").onclick=readDiagnostic;
$("diagnostic").addEventListener("toggle",()=>{if($("diagnostic").open)readDiagnostic()});
$("diag-copy").onclick=async()=>{
 const out=$("diag-report");
 try{
  if(!navigator.clipboard)throw Error();
  await navigator.clipboard.writeText(out.value);
  $("diag-status").textContent="Diagnostic copié. Tu peux le coller dans ChatGPT.";
 }catch(e){
  out.focus();out.select();out.setSelectionRange(0,out.value.length);
  try{if(document.execCommand("copy")){$("diag-status").textContent="Diagnostic copié.";return}}catch(_){}
  $("diag-status").textContent="Texte sélectionné. Utilise Copier dans le menu iOS.";
 }
};
