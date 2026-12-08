/* Derived retrieval only: no assertion or identity inference. No network calls here. */
(function (global) {
'use strict';
const cy='абвгдђежзијклљмнњопрстћуфхцчџш',la=['a','b','v','g','d','dj','e','z','z','i','j','k','l','lj','m','n','nj','o','p','r','s','t','c','u','f','h','c','c','dz','s'];
function norm(value){return String(value??'').toLowerCase().replace(/[а-шђјљњћџ]/g,c=>la[cy.indexOf(c)]??c).replace(/đ/g,'dj').normalize('NFD').replace(/\p{M}/gu,'').replace(/[^a-z0-9]+/g,' ').trim();}
const unique=a=>[...new Set(a)];
const frag=id=>String(id).split('#').pop();
const kinds={concept:'Појам',publication:'Сопствена публикација',activity:'Изложба / наступ / тематски ресурс',entity:'Ентитет',statement:'Документована релација',urbanBib:'Урбана литература',urbanSource:'Урбани извор — каталошки запис',dataset:'Скуп података',clusterPair:'Међукластерска путања'};
const statuses={candidate:'Радни тематски кандидат — проверити публикацију',legacy:'Наслеђена класификација',title:'Тема подржана насловом',catalog:'Каталошки метаподаци — не и садржај извора',retrieval:'Тематска / изведена путања — није историјски доказ',documented:'Документована релација — проверити изворни контекст'};
function create(r,u,c,e){
 const concepts=new Map(r.concepts.map(x=>[x.id,x])),clusters=new Map(r.clusters.map(x=>[x.id,x])),pubByShort=new Map(Object.entries(r.bibliography).map(([id,p])=>[frag(id),p.title_sr||p.title_en||id]));
 const name=id=>e.entities[id]?.label||pubByShort.get(id)||id;
 const base=[]; const add=(x)=>{x.search=norm([x.id,x.title,x.alternate,x.detail,x.status,x.source,x.extra].flat().join(' '));base.push(x);};
 for(const x of r.concepts)add({id:x.id,kind:'concept',title:x.alternateName||x.name,alternate:x.name,detail:`${x.bibliography.length} библиографских записа · ${x.statementPathCount} путања`,url:x.id.split('#')[0],status:statuses.retrieval});
 for(const [id,x] of Object.entries(r.bibliography))add({id,kind:'publication',title:x.title_sr||x.title_en,alternate:x.title_en,detail:`${x.year||'Година није наведена'} · ${x.statementIds.length} документованих релација`,url:x.landing_page,status:statuses.retrieval});
 for(const [id,x] of Object.entries(r.resources))add({id,kind:'activity',title:x.name||id,detail:x.types.join(', '),url:x.page,status:statuses.retrieval});
 for(const [id,x] of Object.entries(e.entities))add({id,kind:'entity',title:x.label,alternate:x.alternate,detail:`${x.kind} · ${x.status}`,extra:x.aliases,url:x.wikidata||x.url||(x.geonames?'https://www.geonames.org/'+x.geonames:''),source:x.sourceFile,status:'Регистар ентитета'});
 for(const [id,x] of Object.entries(r.statements)){const source=r.bibliography[x.source];add({id,kind:'statement',title:`${name(x.subject_id)} — ${e.relationLabels[x.relation]||x.relation} — ${name(x.object_id)}`,detail:`${x.evidence_page||'Локатор није наведен'} · ${x.confidence||'Степен није наведен'}`,extra:[x.subject_id,x.object_id,e.evidenceNotes[frag(id)]||''].join(' · '),url:source?.landing_page||'',source:source?.title_sr||source?.title_en||x.source,status:statuses.documented});}
 for(const [id,x] of Object.entries(u.records))add({id,kind:x.layer==='bibliography'?'urbanBib':'urbanSource',title:x.citation,detail:`${x.verification||''} · ${x.classification_note||''}`,extra:[...x.legacy_geographic_labels,...x.title_place_signals.map(a=>a.place_label),...x.numeric_title_periods.map(a=>JSON.stringify(a))].join(' '),source:x.sourcePointer,status:x.layer==='bibliography'?'Библиографски запис':statuses.catalog,url:'../urban/v2/'});
 for(const x of c.datasets)add({id:x.id,kind:'dataset',title:x.title_sr||x.title_en,alternate:x.title_en,detail:`${x.version||'Верзија није наведена'} · ${x.distributions.length} дистрибуција · ${x.description}`,url:x.landing_page,status:x.status});
 for(const x of r.clusterPairs)add({id:x.left+'|'+x.right,kind:'clusterPair',title:clusters.get(x.left).name+' — '+clusters.get(x.right).name,detail:`${x.sharedPublications.length} заједничких библиографских записа`,status:statuses.retrieval,url:x.left.split('#')[0]});
 function search(o={}){
  const terms=norm(o.query).split(' ').filter(Boolean);const chosen=concepts.get(o.concept);const cluster=clusters.get(o.cluster);
  let conceptIds=chosen?[chosen.id]:cluster?r.concepts.filter(x=>x.id.split('#')[0]===cluster.id.split('#')[0]||x.bibliography.some(p=>cluster.publications.includes(p))).map(x=>x.id):[];
  const restricted=!!(chosen||cluster);const cs=conceptIds.map(id=>concepts.get(id));
  let pubs=chosen?chosen.bibliography:cluster?cluster.publications:[];if(chosen&&cluster)pubs=pubs.filter(id=>cluster.publications.includes(id));
  const pubSet=new Set(pubs),resSet=new Set(cs.flatMap(x=>x.resources)),stmtSet=new Set(pubs.flatMap(id=>r.bibliography[id]?.statementIds||[])),entSet=new Set([...stmtSet].flatMap(id=>[r.statements[id]?.subject_id,r.statements[id]?.object_id]));
  const topics=new Set(u.bridges.filter(b=>conceptIds.includes(b.concept)).map(b=>b.topic));if(o.topic){if(restricted&&!topics.has(o.topic))topics.clear();else{topics.clear();topics.add(o.topic);}}
  const urbanRestricted=restricted||!!o.topic;
  const results=[];
  for(const x of base){if(o.kind&&o.kind!==x.kind)continue;if(terms.some(t=>!x.search.includes(t)))continue;
   const urban=x.kind==='urbanBib'||x.kind==='urbanSource';let status=x.status;
   if((o.topic||o.place)&&!urban)continue;
   if(urban&&urbanRestricted){const rec=u.records[x.id];const legacy=rec.legacy_primary_topics.some(t=>topics.has(t)),title=rec.title_supported_topics.some(t=>topics.has(t)),cand=rec.other_candidate_topics.some(t=>topics.has(t));
    if(legacy||title)status=(legacy?statuses.legacy:statuses.title)+(rec.layer==='source'?' · '+statuses.catalog:'');else if(cand&&o.candidates)status=statuses.candidate;else continue;
   }else if(restricted&&!urban){if(x.kind==='concept'&&!conceptIds.includes(x.id))continue;if(x.kind==='publication'&&!pubSet.has(x.id))continue;if(x.kind==='activity'&&(!resSet.has(x.id)||(chosen&&cluster&&!pubs.some(p=>r.bibliography[p]?.landing_page===r.resources[x.id].page))))continue;if(x.kind==='statement'&&!stmtSet.has(x.id))continue;if(x.kind==='entity'&&!entSet.has(x.id))continue;if(x.kind==='dataset'||x.kind==='clusterPair')continue;}
   if(urban&&o.place&&!norm(x.extra).includes(norm(o.place)))continue;
   results.push({...x,status});
  }
  return results;
 }
 function csv(rows){const fields=['kind','id','title','alternate','detail','status','source','extra','url'];const cell=v=>{let s=String(v??'');if(/^[\s]*[=+\-@\t\r]/.test(s))s="'"+s;return '"'+s.replace(/"/g,'""')+'"';};return '\ufeff'+fields.join(',')+'\r\n'+rows.map(r=>fields.map(k=>cell(r[k])).join(',')).join('\r\n');}
 return {search,csv,kinds,concepts:r.concepts,clusters:r.clusters,topics:u.topics,counts:base.reduce((a,x)=>(a[x.kind]=(a[x.kind]||0)+1,a),{})};
}
global.ResearchEngine={create,norm};if(typeof module!=='undefined')module.exports=global.ResearchEngine;
})(globalThis);
