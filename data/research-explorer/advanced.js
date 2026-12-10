/* E2: exact local ID pivots and metadata-only comparison. */
(function(global){'use strict';
const norm=global.ResearchEngine.norm;
function create(r,u,c,e){
 const core=global.ResearchEngine.create(r,u,c,e), all=core.search(), byId=new Map(all.map(x=>[x.id,x]));
 const concepts=new Map(r.concepts.map(x=>[x.id,x]));
 const entities=e.entities, pubs=r.bibliography, stmts=r.statements;
 const pubByShort=new Map(Object.keys(pubs).map(id=>[id.split('#').pop(),id]));
 const pairs=new Map(r.clusterPairs.map(p=>[p.left+'|'+p.right,p]));
 const clusterNames=new Map(r.clusters.map(x=>[x.id,x.name]));
 const placeLabels=x=>[...x.legacy_geographic_labels,...x.title_place_signals.map(a=>a.place_label)].filter(Boolean);
 const placeMap=new Map();for(const x of Object.values(u.records))for(const label of placeLabels(x)){const k=norm(label);if(k&&!placeMap.has(k))placeMap.set(k,label);}
 const periodMap=new Map(Object.entries(u.records).map(([id,x])=>[id,x.numeric_title_periods.map(s=>{const m=String(s).match(/^(\d{4})\s*[–—-]\s*(\d{4})$/);return m&&+m[1]<=+m[2]?[+m[1],+m[2],s]:null;}).filter(Boolean)]));
 const yearMap=new Map(Object.entries(pubs).filter(([id,p])=>/^\d{4}$/.test(String(p.year))).map(([id,p])=>[id,+p.year]));
 const index={};for(const [id,s] of Object.entries(stmts))for(const key of [s.subject_id,s.object_id]){if(!index[key])index[key]=new Set();index[key].add(id);}
 function pivot(id,candidates=false){const found=byId.get(id);if(!found)return null;const selected=new Set([id]);let pids=new Set(),sids=new Set();const addPub=p=>{if(p&&pubs[p])pids.add(p);};
  if(found.kind==='concept'){const x=concepts.get(id);for(const p of x.bibliography)addPub(p);for(const k of x.resources)selected.add(k);for(const row of core.search({concept:id,candidates}))selected.add(row.id);}
  else if(found.kind==='publication'){addPub(id);for(const x of r.concepts)if(x.bibliography.includes(id))selected.add(x.id);}
  else if(found.kind==='entity'){for(const s of index[id]||[])sids.add(s);}
  else if(found.kind==='statement'){sids.add(id);}
  else if(found.kind==='clusterPair'){for(const p of pairs.get(id).sharedPublications)addPub(p);}
  else return null;
  // For an entity or statement, keep only matching documented statements, not all source relations.
  if(!['entity','statement'].includes(found.kind))for(const p of pids)for(const s of pubs[p].statementIds)sids.add(s);
  for(const s of sids){selected.add(s);const st=stmts[s];if(!st)continue;addPub(st.source);for(const key of [st.subject_id,st.object_id]){if(entities[key])selected.add(key);else if(['entity','statement'].includes(found.kind))addPub(pubByShort.get(key));}}
  for(const p of pids)selected.add(p);
  return {id,title:found.title,kind:found.kind,ids:selected};
 }
 function search(o={}){const {placeExact,fromYear,toYear,timeMode,pivotId,...rest}=o;const p=pivotId?pivot(pivotId,!!rest.candidates):null;if(pivotId&&!p)return [];
  const lo=fromYear===''||fromYear==null?-Infinity:Number(fromYear),hi=toYear===''||toYear==null?Infinity:Number(toYear);if(Number.isNaN(lo)||Number.isNaN(hi)||lo>hi)return [];
  const bounded=Number.isFinite(lo)||Number.isFinite(hi);if(timeMode&&!['publication','titlePeriod'].includes(timeMode))return [];
  // Place search only uses documented place label fields, never dates or free text.
  const place=norm(rest.place);delete rest.place;
  const urbanPivot=p?.kind==='concept'?new Map(core.search({...rest,concept:p.id}).filter(x=>x.kind==='urbanBib'||x.kind==='urbanSource').map(x=>[x.id,x.status])):null;
  return core.search(rest).filter(x=>{if(p&&!p.ids.has(x.id))return false;if(urbanPivot&&(x.kind==='urbanBib'||x.kind==='urbanSource')&&!urbanPivot.has(x.id))return false;if(place||placeExact){const rec=u.records[x.id];if(!rec)return false;const labels=placeLabels(rec).map(norm);if(place&&!labels.some(k=>k.includes(place)))return false;if(placeExact&&!labels.includes(norm(placeExact)))return false;}
   if(bounded){if(timeMode==='publication'){const y=yearMap.get(x.id);if(y===undefined||y<lo||y>hi)return false;}else if(timeMode==='titlePeriod'){if(!periodMap.get(x.id)?.some(([a,b])=>a<=hi&&b>=lo))return false;}else return false;}return true;
  }).map(x=>({...x,status:x.status.includes("кандидат")?x.status:(urbanPivot?.get(x.id)||x.status),publicationYear:yearMap.get(x.id)??'',titlePeriods:(periodMap.get(x.id)||[]).map(a=>a[2]).join(' | ')}));
 }
 function compare(a,b,o={}){if(!a||!b||norm(a)===norm(b)||!placeMap.has(norm(a))||!placeMap.has(norm(b)))return null;const opts={...o,place:'',placeExact:''};const left=search({...opts,placeExact:a}),right=search({...opts,placeExact:b}),rightIds=new Set(right.map(x=>x.id)),shared=left.filter(x=>rightIds.has(x.id));const tally=rows=>({bibliography:rows.filter(x=>x.kind==='urbanBib').length,sources:rows.filter(x=>x.kind==='urbanSource').length,candidates:rows.filter(x=>x.status.includes('кандидат')).length});return {left,right,shared,counts:{left:tally(left),right:tally(right),shared:tally(shared)}};}
 function csv(rows){const fields=['kind','id','title','alternate','detail','status','source','extra','url','publicationYear','titlePeriods'];const cell=v=>{let s=String(v??'');if(/^[\s]*[=+\-@\t\r]/.test(s))s="'"+s;return '"'+s.replace(/"/g,'""')+'"';};return '\ufeff'+fields.join(',')+'\r\n'+rows.map(r=>fields.map(k=>cell(r[k])).join(',')).join('\r\n');}
 return {...core,search,pivot,compare,csv,places:[...placeMap.values()].sort((a,b)=>a.localeCompare(b,'sr')),pairs:r.clusterPairs.map(p=>({id:p.left+'|'+p.right,left:clusterNames.get(p.left),right:clusterNames.get(p.right),count:p.sharedPublications.length})),chronology:{publication:yearMap.size,titlePeriod:[...periodMap.values()].filter(a=>a.length).length}};
}
global.ResearchAdvanced={create};if(typeof module!=='undefined')module.exports=global.ResearchAdvanced;
})(globalThis);
