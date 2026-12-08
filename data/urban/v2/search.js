'use strict';
const letters={'а':'a','б':'b','в':'v','г':'g','д':'d','ђ':'đ','е':'e','ж':'ž','з':'z','и':'i','ј':'j','к':'k','л':'l','љ':'lj','м':'m','н':'n','њ':'nj','о':'o','п':'p','р':'r','с':'s','т':'t','ћ':'ć','у':'u','ф':'f','х':'h','ц':'c','ч':'č','џ':'dž','ш':'š'};
function norm(v){return String(v??'').normalize('NFC').toLowerCase().replace(/[а-яђјљњћџ]/g,c=>letters[c]??c).replace(/đ/g,'dj').normalize('NFD').replace(/\p{M}/gu,'').replace(/\s+/g,' ').trim();}
function periods(r){return [...r.numeric_title_periods,...r.other_title_period_signals.filter(x=>x.kind!=='event_or_concept_only').map(x=>x.normalized_label)];}
function terms(q){return [...String(q??'').matchAll(/"([^"\n]+)"|([^\s"]+)/g)].map(m=>norm(m[1]??m[2])).filter(Boolean);}
const isStat=r=>r.layer==='source'&&(r.statistical_corpus===true||r.id.startsWith('STAT001-'));
const hayCache=new WeakMap();
function filterRows(rows,f={}){const q=terms(f.text);return rows.filter(r=>{const t={legacy:r.legacy_primary_topics,supported:r.title_supported_topics,candidate:r.other_candidate_topics},p={legacy:r.legacy_geographic_labels,title:r.title_place_signals.map(x=>x.place_label),editorial:r.editorial_geographic_labels||[]};const tb=f.topicBasis||'conservative',pb=f.placeBasis||'any';const tv=tb==='any'?Object.values(t).flat():tb==='conservative'?[...t.legacy,...t.supported]:t[tb]||[];const pv=pb==='any'?Object.values(p).flat():p[pb]||[];let hay=hayCache.get(r);if(hay===undefined){hay=norm([r.citation,r.title,r.id,r.candidate_id,r.catalogue_id,r.publisher_label,r.publication_place,r.catalogue_responsibility_as_recorded,r.working_title_family,...(r.editorial_geographic_labels||[]),...(r.editorial_search_labels||[]),...r.author_labels].join(' '));hayCache.set(r,hay);}return (!f.layer||(f.layer==='statistical'?isStat(r):r.layer===f.layer))&&(!f.family||r.working_title_family===f.family)&&(!f.pubPlace||(r.publication_place||'').split('; ').includes(f.pubPlace))&&(!f.status||r.verification===f.status)&&q.every(w=>hay.includes(w))&&(f.topic?tv.includes(f.topic):['any','conservative'].includes(tb)||tv.length>0)&&(f.place?pv.includes(f.place):pb==='any'||pv.length>0)&&(!f.period||periods(r).includes(f.period));});}
if(typeof module!=='undefined')module.exports={filterRows,norm,periods};
if(typeof document!=='undefined'){
const el=id=>document.getElementById(id);
const form=el('filters');
let rows=[],topics={},filtered=[],page=0,ready=false;
const size=25;
const fields=['text','layer','topic','topicBasis','place','placeBasis','period','status','family','pubPlace'];
const statuses={V1:'непосредни увид',V2:'ауторитативни метаподаци',V3:'секундарна потврда',V4:'делимична потврда или противречност',V5:'преузети библиографски навод'};
function appendText(parent,tag,content,cls){let n=document.createElement(tag);n.textContent=content;if(cls)n.className=cls;parent.append(n);return n;}
function opts(id,values){for(const [value,label] of values){let n=document.createElement('option');n.value=value;n.textContent=label;el(id).append(n);}}
function readFilters(){return Object.fromEntries(fields.map(k=>[k,el(k).value]));}
function hasCriteria(f){return !!(terms(f.text).length||f.layer||f.topic||f.place||f.period||f.status||f.family||f.pubPlace||['legacy','supported','candidate'].includes(f.topicBasis)||['legacy','title','editorial'].includes(f.placeBasis));}
function clearRecordURL(){const url=new URL(location.href);if(url.searchParams.has('record')){url.searchParams.delete('record');if(url.hash.startsWith('#record-'))url.hash='';history.replaceState(null,'',url);}}
function idle(message='Унесите појам или изаберите критеријум претраге. / Enter a term or select a search criterion.'){
  filtered=[];page=0;el('results').replaceChildren();el('activeFilters').textContent='';el('actionStatus').textContent='';el('resultCount').textContent=message;el('page').textContent='';el('pagination').hidden=true;el('prev').disabled=true;el('next').disabled=true;
}
function renderRecord(r,expand=false){
  const a=document.createElement('article');a.id='record-'+r.id;
  appendText(a,'h3',r.citation);
  const primary=[...new Set(r.legacy_primary_topics.map(x=>topics[x]||x))];
  const supported=[...new Set(r.title_supported_topics.map(x=>topics[x]||x))];
  const geography=[...new Set(r.legacy_geographic_labels)];
  if(primary.length)appendText(a,'p','Тема: '+primary.join('; '),'meta');
  if(supported.length)appendText(a,'p','Тема поткрепљена насловом: '+supported.join('; '),'meta');
  if(geography.length)appendText(a,'p','Географске одреднице из првобитне класификације: '+geography.join('; '),'meta');
  const details=document.createElement('details');details.open=expand;a.append(details);
  appendText(details,'summary','Детаљни подаци о запису / Record details');
  appendText(details,'p',`Ознака записа: ${r.id} · ${r.layer==='bibliography'?'Литература':'Извор'}`,'meta');
  appendText(details,'p',`Степен библиографске проверености: ${r.verification}${statuses[r.verification]?' — '+statuses[r.verification]:''}`,'meta');
  for(const [label,values] of [['Тема из првобитне класификације',primary],['Тема поткрепљена насловом',supported],['Остале предложене теме',r.other_candidate_topics.map(x=>topics[x]||x)],['Географске одреднице из првобитне класификације',geography],['Географске одреднице издвојене из наслова',r.title_place_signals.map(x=>x.place_label)],['Предложене географске одреднице (редакцијске)',r.editorial_geographic_labels||[]],['Временске одреднице издвојене из наслова',periods(r)],['Предложена врста извора',r.source_type_candidate?[r.source_type_candidate]:[]]])if(values.length)appendText(details,'p',`${label}: ${values.join('; ')}`,'meta');
  if(isStat(r)||r.catalogue_id||r.publisher_label){
    if(r.publisher_label)appendText(details,'p',`Издавач / Publisher: ${r.publisher_label}`,'meta');
    else if(isStat(r))appendText(details,'p','Издавач није утврђен / Publisher not established','meta');
    if(r.publication_place)appendText(details,'p',`Место издања / Publication place: ${r.publication_place}`,'meta');
    else if(isStat(r))appendText(details,'p','Место издања није утврђено / Publication place not established','meta');
    if(r.publisher_basis==='author_confirmed_corporate_author_publisher_E1')appendText(details,'p','Издавач: потврда аутора истраживања (E.1).','meta');
    if(r.publication_place_basis==='author_confirmed_publisher_seat_E2')appendText(details,'p','Место издања: потврда аутора истраживања (E.2). Не означава географски обухват података.','meta');
    if(r.publication_place_basis==='prior_rc3_citation_restored_G')appendText(details,'p','Место издања: очувано из претходног библиографског навода (G). Није нова независна провера.','meta');
    if(r.publisher_basis==='prior_rc3_citation_restored_G')appendText(details,'p','Издавач: очуван из претходног библиографског навода (G).','meta');
    if(r.publication_year||r.publication_date_as_recorded)appendText(details,'p',`Година издања / Publication year: ${r.publication_year||r.publication_date_as_recorded}`,'meta');
    if(isStat(r))appendText(details,'p',`Период према каталогу / Catalogue period: ${r.catalogue_period||'није утврђен / not established'}`,'meta');
    if(r.working_title_family)appendText(details,'p',`Радна породица наслова / Title family: ${r.working_title_family}`,'meta');
    if(r.projection)appendText(details,'p','Демографска пројекција — није остварени статистички резултат.','meta');
    if(r.territorial_scope_note)appendText(details,'p',`Територијална напомена: ${r.territorial_scope_note}`,'meta');
    if(r.catalogue_match_status==='provisional_multiple_candidates')appendText(details,'p','Привремена каталошка подударност — идентитет издања није коначно разрешен.','meta');
    if(r.catalogue_id){appendText(details,'p',`COBISS ID: ${r.catalogue_id}`,'meta');if(/^https:\/\/plus(?:-legacy)?\.cobiss\.net\//.test(r.catalogue_url||'')){const l=appendText(details,'a','Каталошки запис / Catalogue record');l.href=r.catalogue_url;}}
    if(r.prior_citation)appendText(details,'p',`Претходни навод / Previous citation: ${r.prior_citation}`,'meta');
  }
  if(r.candidate_id){appendText(details,'p',`Кандидатски ID / Candidate ID: ${r.candidate_id}`,'meta');appendText(details,'p',`Библиографско порекло / Bibliographic provenance: ${r.bibliographic_provenance}`,'meta');for(const url of r.evidence_urls||[]){if(/^https?:\/\//i.test(url)){const l=appendText(details,'a','Доказ / Evidence');l.href=url;details.append(document.createTextNode(' '));}}}
  if(r.correction_note)appendText(details,'p',r.correction_note,'meta');
  appendText(details,'p',`Порекло записа / Record origin: ${r.origin} · Верзија издања: 2.0-rc4-supp1`,'meta');
  appendText(details,'p',`Ознака ресурса (IRI): ${r.iri}`,'meta');
  const actions=document.createElement('div');actions.className='buttons';a.append(actions);
  const link=appendText(actions,'a','Веза до записа / Record view');link.href='https://milos-timotijevic.github.io/data/urban/v2/?record='+encodeURIComponent(r.id)+'#record-'+encodeURIComponent(r.id);
  const copy=appendText(actions,'button','Копирај навод / Copy citation');copy.type='button';
  const feedback=appendText(a,'p','','meta');feedback.setAttribute('role','status');feedback.hidden=true;
  const citation=`${r.citation} [${r.id}; KG-URBAN-002, 2.0-rc4-supp1] ${link.href}`;
  copy.addEventListener('click',async()=>{feedback.hidden=false;try{await navigator.clipboard.writeText(citation);feedback.textContent='Навод копиран / Citation copied';}catch{feedback.textContent='Означите и копирајте навод / Select and copy the citation';let fallback=a.querySelector('textarea');if(!fallback){fallback=document.createElement('textarea');fallback.readOnly=true;fallback.rows=4;fallback.style.width='100%';fallback.setAttribute('aria-label','Библиографски навод за копирање / Citation to copy');fallback.value=citation;a.append(fallback);}fallback.focus();fallback.select();}});
  el('results').append(a);
}
function display(expand=false){
  el('results').replaceChildren();const total=filtered.length;
  el('resultCount').textContent=total?`Пронађено ${total} записа. / ${total} records found.`:'Нема записа који одговарају задатим критеријумима. / No matching records.';
  el('pagination').hidden=total<=size;el('page').textContent=total?`${page+1} / ${Math.ceil(total/size)}`:'';
  el('prev').disabled=page===0;el('next').disabled=(page+1)*size>=total;
  for(const r of filtered.slice(page*size,(page+1)*size))renderRecord(r,expand);
}
function apply(){const f=readFilters();if(!hasCriteria(f)){idle();return;}filtered=filterRows(rows,f);page=0;el('actionStatus').textContent='';display();el('activeFilters').textContent=Object.entries(f).filter(([k,v])=>v&&v!=='any'&&v!=='conservative').map(([k,v])=>k==='text'?v:el(k).selectedOptions[0]?.textContent||v).join(' · ');}
form.addEventListener('submit',e=>{e.preventDefault();if(!ready)return;clearRecordURL();apply();});
form.addEventListener('reset',()=>{if(!ready)return;clearRecordURL();idle();});
el('showAll').addEventListener('click',()=>{if(!ready)return;form.reset();filtered=rows.slice();page=0;el('activeFilters').textContent='Сви записи, према редоследу у регистру; нису препорука. / All records in register order; not a recommendation.';display();});
el('prev').addEventListener('click',()=>{if(page>0){page--;display();}});
el('next').addEventListener('click',()=>{if((page+1)*size<filtered.length){page++;display();}});
Promise.all([fetch('search_index.json').then(r=>{if(!r.ok)throw Error('index');return r.json()}),fetch('topics.json').then(r=>{if(!r.ok)throw Error('topics');return r.json()})]).then(([idx,t])=>{
  rows=idx.records;topics=t;opts('topic',Object.entries(t).sort((a,b)=>a[1].localeCompare(b[1],'sr')));
  for(const [id,vals] of [['place',rows.flatMap(r=>[...r.legacy_geographic_labels,...r.title_place_signals.map(x=>x.place_label),...(r.editorial_geographic_labels||[])])],['period',rows.flatMap(periods)]])opts(id,[...new Set(vals)].sort((a,b)=>a.localeCompare(b,'sr')).map(v=>[v,v]));
  for(const [id,vals] of [['family',rows.map(r=>r.working_title_family)],['pubPlace',rows.flatMap(r=>(r.publication_place||'').split('; '))]])opts(id,[...new Set(vals.filter(Boolean))].sort((a,b)=>a.localeCompare(b,'sr')).map(v=>[v,v]));
  ready=true;form.querySelector('button[type=submit]').disabled=false;el('showAll').disabled=false;
  const rid=new URLSearchParams(location.search).get('record');
  if(rid!==null){el('text').value=rid;filtered=rows.filter(r=>r.id===rid);el('activeFilters').textContent='Појединачни запис / Individual record';display(true);if(filtered.length)document.getElementById('record-'+rid)?.scrollIntoView();}
  else idle();
}).catch(()=>{ready=false;form.querySelector('button[type=submit]').disabled=true;el('showAll').disabled=true;idle('Подаци за претрагу нису учитани. Отворите страницу на академском сајту или преузмите библиографију и списак извора у табеларном формату (CSV). / Search data could not be loaded. Use the academic website or download the CSV files.');});
}
