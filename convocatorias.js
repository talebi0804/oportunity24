'use strict';
const $ = id=>document.getElementById(id);
const query=$('query'), kind=$('kind'), results=$('results'), status=$('status'), more=$('more');
const labels={empleo:'Empleo público',ayudas:'Ayudas y subvenciones',becas:'Becas'};
const normal=s=>String(s).normalize('NFD').replace(/[\u0300-\u036f]/g,'').toLowerCase().trim();
const isBoeLink=(url,id)=>{
  try {const u=new URL(url);return u.origin==='https://www.boe.es'&&u.pathname==='/diario_boe/txt.php'&&u.searchParams.get('id')===id;} catch {return false;}
};
const dateText=s=>new Intl.DateTimeFormat('es-ES',{dateStyle:'medium',timeZone:'UTC'}).format(new Date(s));
let entries=[],checked='',limit=12,loaded=false,partial=false;
function render(){
  if(!loaded)return;
  const words=normal(query.value).split(/\s+/).filter(Boolean);
  const filtered=entries.filter(e=>(!kind.value||e.category===kind.value)&&words.every(word=>normal(e.title+' '+labels[e.category]).includes(word)));
  results.replaceChildren();
  for(const e of filtered.slice(0,limit)){
    const card=document.createElement('article');card.className='card';
    const meta=document.createElement('span');meta.className='tag';meta.textContent=labels[e.category]+' · España';
    const title=document.createElement('h3');title.textContent=e.title;
    const date=document.createElement('small');date.textContent='Publicado el '+dateText(e.published);
    const link=document.createElement('a');link.href=e.url;link.rel='noreferrer';link.textContent='Consultar anuncio oficial →';
    card.append(meta,title,date,link);results.append(card);
  }
  status.textContent=(filtered.length?('Mostrando '+Math.min(limit,filtered.length)+' de '+filtered.length+' publicaciones. '):'No hay coincidencias en las publicaciones disponibles. ')+(partial?'Selección inicial consultada el ':'Última consulta del sumario: ')+dateText(checked)+'.';
  more.hidden=limit>=filtered.length;
}
function changed(){limit=12;render()}
query.addEventListener('input',changed);kind.addEventListener('change',changed);
more.addEventListener('click',()=>{limit+=12;render()});
async function start(){
  try{
    const response=await fetch('/data/boe.json',{cache:'no-cache',credentials:'omit'});
    if(!response.ok)throw Error('Feed unavailable');
    const data=await response.json();
    checked=data.checked_at;
    if(!Number.isFinite(Date.parse(checked))||!Array.isArray(data.entries))throw Error('Invalid feed');
    const now=Date.now(),age=now-Date.parse(checked);
    if(age>4*86400000||age< -86400000){
      status.textContent='La última consulta no es suficientemente reciente. Consulta directamente el diario oficial del BOE para ver novedades.';
      return;
    }
    partial=data.partial===true;
    entries=data.entries.filter(e=>e&&typeof e.title==='string'&&Object.hasOwn(labels,e.category)&&isBoeLink(e.url,e.id)&&Number.isFinite(Date.parse(e.published))&&now-Date.parse(e.published)<9*86400000&&Date.parse(e.published)<=now+86400000);
    loaded=true;render();
  }catch{
    status.textContent='No hemos podido cargar las publicaciones. Puedes consultar el BOE directamente con el enlace de abajo.';
  }
}
start();
