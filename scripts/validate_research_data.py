"""Read-only checks of the public research modules. Standard library only.
Does not establish historical truth, RDF/SHACL conformity, or licensing rights.
"""
import csv
import hashlib
import json
import re
from html.parser import HTMLParser
from pathlib import Path
import sys

ROOT = Path(sys.argv[1] if len(sys.argv) > 1 else '.').resolve()
DATA = ROOT / 'data'
errors = []
def check(condition, message):
    if not condition:
        errors.append(message)
def read_json(path):
    return json.loads(path.read_text(encoding='utf-8-sig'))
def rows(path, delimiter=','):
    with path.open(encoding='utf-8-sig', newline='') as handle:
        reader = csv.DictReader(handle, delimiter=delimiter)
        result = list(reader)
        check(bool(reader.fieldnames) and len(set(reader.fieldnames)) == len(reader.fieldnames), f'{path.name}: invalid header')
        check(all(None not in r and None not in r.values() for r in result), f'{path.name}: inconsistent row width')
        return result
def keys(records, field, label):
    values = [r[field] for r in records]
    check(all(values) and len(set(values)) == len(values), f'{label}: empty or duplicate {field}')
    return set(values)
def digest(path, expected, size=None):
    b = path.read_bytes()
    check(hashlib.sha256(b).hexdigest() == expected, f'{path.relative_to(ROOT)}: SHA-256 mismatch')
    if size is not None:
        check(len(b) == size, f'{path.relative_to(ROOT)}: size mismatch')
def manifest_files(base, manifest, expected, count=False):
    listed = [f['path'] for f in manifest['files']]
    check(set(listed) == set(expected) and len(listed) == len(expected), f'{base.name}: incomplete or unexpected manifest inventory')
    seen = set()
    for f in manifest['files']:
        path = (base / f['path']).resolve()
        check(path.is_relative_to(base) and path not in seen, f'Invalid manifest path: {path}')
        if not path.is_relative_to(base):
            continue
        seen.add(path)
        digest(path, f['sha256'], f['bytes'])
        if count:
            n = len(rows(path)) if path.suffix == '.csv' else len(read_json(path)['@graph'])
            check(n == f['recordCount'], f'{path.name}: record count mismatch')
    return len(seen)

class DocumentParser(HTMLParser):
    def __init__(self):
        super().__init__(); self.ids=[]; self.blocks=[]; self.active=False
    def handle_starttag(self, tag, attrs):
        a=dict(attrs)
        if 'id' in a: self.ids.append(a['id'])
        if tag=='script' and a.get('type')=='application/ld+json': self.active=True; self.blocks.append('')
    def handle_endtag(self,tag):
        if tag=='script': self.active=False
    def handle_data(self,data):
        if self.active: self.blocks[-1]+=data

def validate_documentation():
    site='https://milos-timotijevic.github.io/'
    def doc(path):
        p=DocumentParser(); p.feed(path.read_text(encoding='utf-8')); return p
    catalog=doc(DATA/'index.html')
    check('catalog' in catalog.ids and 'bibliographic-data' in catalog.ids and 'dataset' in catalog.ids,'catalogue: missing stable anchor')
    graph=read_json(DATA/'knowledge-graph.jsonld')['@graph']; nodes={n['@id']:n for n in graph}
    cg=json.loads(catalog.blocks[0])['@graph']; cn={n['@id']:n for n in cg if '@id' in n}
    catid=site+'data/#catalog'; bi=site+'data/#bibliographic-data'; core=site+'data/#dataset'; export=site+'data/publications.jsonld#dataset'
    check(cn[catid]['dataset']==nodes[catid]['dataset'],'catalogue membership differs between HTML and main graph')
    check(nodes[core].get('hasPart')=={'@id':bi} and nodes[bi].get('isPartOf')=={'@id':core},'bibliographic component relationship mismatch')
    check(all(not d['contentUrl'].endswith('/knowledge-graph.jsonld') for d in nodes[bi]['distribution']),'structural graph misclassified as bibliography distribution')
    check(read_json(DATA/'publications.jsonld')['@graph'][0].get('isPartOf')=={'@id':bi},'publication export identity relationship mismatch')
    for sub,manifest in [('entities','entity-manifest.json'),('urban','manifest.json'),('1901','manifest.json'),('heritage/ovcar-kablar-2024','manifest.json')]:
        base=DATA/sub; page=doc(base/'index.html'); url=site+'data/'+sub+'/'; id=url+'#dataset'; m=read_json(base/manifest)
        check('dataset' in page.ids,f'{sub}: missing dataset anchor')
        j=json.loads(page.blocks[0])['@graph']; ds=next((n for n in j if n.get('@id')==id),None)
        if ds is None: ds=j[0].get('mainEntity',{})
        check(ds.get('@id')==id and ds.get('version')==m['version'],f'{sub}: dataset identity or version mismatch')
        check(id in nodes and id in cn and {'@id':id} in nodes[catid]['dataset'],f'{sub}: missing catalogue reference')
        check(ds.get('subjectOf',{}).get('url')==url+manifest,f'{sub}: missing manifest documentation link')
        if sub=='1901': expected={site+x for x in m['files_sha256']}
        else: expected={url+x['path'] for x in m['files'] if x['path'].endswith(('.csv','.jsonld','.ttl'))}
        dist=ds.get('distribution',[]); actual=[x.get('contentUrl') for x in dist]
        check(set(actual)==expected and len(actual)==len(expected),f'{sub}: dataset distribution inventory mismatch')
    citation=(ROOT/'citation/index.html').read_text(encoding='utf-8')
    bib=re.findall(r'@\w+\{([^,{}]+),',citation)
    check(len(bib)>=6 and len(bib)==len(set(bib)),'citation: missing or duplicate BibTeX keys')
    print('Documentation: catalogue, dataset identity, distribution coverage, anchors and BibTeX keys checked')

def urban_discovery_version_errors(version, readme, llms):
    """Check current public discovery entries, not historical release mentions."""
    patterns = (
        ('README.md', readme, r'^\| `data/urban/v2/` \|[^\n]*?research module \(([^()\n]+)\)'),
        ('llms.txt', llms, r'^- \[Urban historiography[^\]\n]*corpus search, version ([^\]\n]+)\]\(https://milos-timotijevic\.github\.io/data/urban/v2/\):'),
    )
    result = []
    for path, content, pattern in patterns:
        matches = re.findall(pattern, content, re.MULTILINE)
        if matches != [version]:
            result.append(f'urban v2: {path} current version must be {version!r}; found {matches!r}')
    return result

def validate_urban_v2():
    u = DATA/'urban/v2'
    if not u.exists():
        return
    m = read_json(u/'manifest.json')
    expected = {'README.md','bibliography.csv','index.html','search.js','search_index.json','shapes.ttl','sources.csv','style.css','topics.json','urban-knowledge-graph.jsonld','urban-knowledge-graph.ttl'}
    has_series = m.get('version') == '2.0-rc4' or 'separate_series_records' in m['counts']
    if has_series:
        expected.add('series_audit.csv')
    n = manifest_files(u, m, expected)
    check({p.name for p in u.iterdir() if p.is_file()} == expected | {'manifest.json'}, 'urban v2: unexpected physical inventory')
    b = rows(u/'bibliography.csv',';'); src = rows(u/'sources.csv',';')
    bi = keys(b,'id','urban v2 bibliography'); si = keys(src,'id','urban v2 sources')
    check(not (bi & si), 'urban v2: overlapping record IDs')
    check(len(b)==m['counts']['bibliography'] and len(src)==m['counts']['sources'], 'urban v2: record counts mismatch')
    idx = read_json(u/'search_index.json'); records = idx['records']; ids = keys(records,'id','urban v2 search index')
    check(ids==bi|si, 'urban v2: index coverage mismatch')
    if has_series:
        series = rows(u/'series_audit.csv',';')
        series_ids = keys(series,'id','urban v2 series')
        series_iris = keys(series,'iri','urban v2 series')
        check(len(series)==m['counts'].get('separate_series_records'), 'urban v2: series count mismatch')
        check(not (series_ids & ids), 'urban v2: series IDs overlap active records')
        check(not (series_iris & {r['iri'] for r in records}), 'urban v2: series IRIs overlap active records')
        check(all(r['status']=='separate_series_description_not_counted_as_issue' for r in series), 'urban v2: incorrect series status')
        check(len(records)==m['counts'].get('records'), 'urban v2: active record count mismatch')
    check(idx['version']==m['version'], 'urban v2: index version mismatch')
    topics = read_json(u/'topics.json'); check(len(topics)==m['counts']['topics'], 'urban v2: topic count mismatch')
    by_id = {r['id']:r for r in b+src}
    for r in records:
        if r['id'] not in by_id: continue
        rr = by_id[r['id']]
        for f in ('iri','citation','verification','layer'):
            check(r[f]==rr[f], f"urban v2: index {f} mismatch {r['id']}")
        check(r['layer']==('bibliography' if r['id'] in bi else 'source'), f"urban v2: incorrect layer {r['id']}")
        check(r['verification'] in {'V1','V2','V3','V4','V5'}, f"urban v2: invalid verification {r['id']}")
        check(set(r['legacy_primary_topics']) <= topics.keys(), f"urban v2: unknown legacy topic {r['id']}")
        for field in ('title_supported_topics','other_candidate_topics'):
            for t in r[field]:
                check(isinstance(t,str) and t in topics, f"urban v2: unknown candidate topic {r['id']}")
    url = 'https://milos-timotijevic.github.io/data/urban/v2/'
    page = DocumentParser(); html = (u/'index.html').read_text(encoding='utf-8'); page.feed(html)
    ds = json.loads(page.blocks[0]); check('dataset' in page.ids and ds.get('@id')==url+'#dataset' and ds.get('version')==m['version'], 'urban v2: dataset identity/version/anchor mismatch')
    check(ds.get('subjectOf',{}).get('url')==url+'manifest.json', 'urban v2: manifest link missing')
    distributions = {'bibliography.csv','sources.csv','urban-knowledge-graph.jsonld','urban-knowledge-graph.ttl','search_index.json','topics.json'}
    if has_series:
        distributions.add('series_audit.csv')
    actual = [d['contentUrl'] for d in ds['distribution']]
    check(set(actual)=={url+p for p in distributions} and len(actual)==len(distributions), 'urban v2: distribution inventory mismatch')
    if m['status']=='release_candidate_blocked':
        check('noindex' in html, 'urban v2: blocked candidate must not be indexed')
        check(url not in (ROOT/'sitemap.xml').read_text(encoding='utf-8') and url not in (ROOT/'llms.txt').read_text(encoding='utf-8'), 'urban v2: blocked candidate advertised in public discovery files')
    elif m['status']=='approved_for_website_publication':
        check(m.get('public_scope_approved') is True, 'urban v2: missing public scope approval')
        check(m.get('formal_shacl')=='deferred_with_author_approval', 'urban v2: incorrect SHACL status')
        check(idx.get('status')==m['status'], 'urban v2: index release status mismatch')
        check(not re.search(r'<meta[^>]+(?:noindex|nofollow)', html, re.I), 'urban v2: approved release blocked by robots meta')
        check(url in (ROOT/'sitemap.xml').read_text(encoding='utf-8') and url in (ROOT/'llms.txt').read_text(encoding='utf-8'), 'urban v2: approved release missing discovery entry')
        errors.extend(urban_discovery_version_errors(
            m['version'], (ROOT/'README.md').read_text(encoding='utf-8'),
            (ROOT/'llms.txt').read_text(encoding='utf-8')))
    else:
        check(False, 'urban v2: unknown release status')
    print(f'Urban v2: {n} manifest files; {len(b)} bibliography + {len(src)} sources; {len(records)} index records checked')

def main():
    pubs = keys(rows(DATA/'publications.csv'), 'id', 'publications')
    e = DATA/'entities'; em = read_json(e/'entity-manifest.json')
    en = manifest_files(e, em, {'people.csv','institutions.csv','places.csv','sources.csv','aircraft.csv','relations.csv','relation-types.csv','entity-graph.jsonld'}, True)
    types = {v: 'Publication' for v in pubs}
    for file, key, typ, scope in [('people','person_id','Person','people'),('institutions','institution_id','Institution','institutions'),('places','place_id','Place','places'),('sources','source_entity_id','Source','historicalSources'),('aircraft','aircraft_id','Aircraft','aircraft')]:
        rs = rows(e/(file+'.csv')); ks = keys(rs,key,file)
        check(not ks.intersection(types), f'{file}: conflicting identifier space')
        types.update({v:typ for v in ks})
        check(len(rs)==em['scope'][scope], f'{file}: scope mismatch')
        for r in rs:
            check(r['source_id'] in pubs, f'{file}: unresolved source {r[key]}')
    pr = rows(e/'relation-types.csv'); keys(pr,'relation_type_id','predicates'); keys(pr,'relation','predicates')
    preds = {r['relation']:r for r in pr}
    rel = rows(e/'relations.csv'); keys(rel,'relation_id','relations')
    check(len(rel)==em['scope']['relations'], 'entity relation scope mismatch')
    check(len(pr)==em['scope']['relationTypes'], 'entity predicate scope mismatch')
    check(len({r['source_id'] for r in rel})==em['scope']['publications'], 'entity source publication scope mismatch')
    check(len(read_json(e/'entity-graph.jsonld')['@graph'])==em['scope']['jsonLdNodes'], 'entity graph scope mismatch')
    for r in rel:
        label = r['relation_id']; pred = preds.get(r['relation'])
        check(r['source_id'] in pubs, f'{label}: unresolved source')
        check(r['confidence'] in {'high','medium','low'}, f'{label}: invalid confidence')
        check(bool(r['evidence_page'] and r['evidence_note']), f'{label}: missing evidence')
        check(pred is not None, f'{label}: unknown predicate')
        if pred:
            for side in ('subject','object'):
                check(types.get(r[side+'_id']) in pred[side+'_type'].split('|'), f'{label}: invalid {side} type or identifier')
    print(f'Entity module: {en} manifest files; {len(rel)} relation records checked')
    u = DATA/'urban'; um = read_json(u/'manifest.json'); un = manifest_files(u,um, {'README.md','index.html','bibliography.csv','predicate_dictionary.csv','theme_vocabulary.csv','urban_entities.csv','urban_relations.csv','urban-knowledge-graph.jsonld','urban-knowledge-graph.ttl','urban-search-index.jsonld','urban-search-index.ttl'})
    b = rows(u/'bibliography.csv',';'); t=rows(u/'theme_vocabulary.csv',';'); ur=rows(u/'urban_relations.csv',';')
    bi=keys(b,'ID записа','urban bibliography'); ti=keys(t,'code','urban themes'); keys(ur,'relation_id','urban relations')
    up=keys(rows(u/'predicate_dictionary.csv',';'),'predicate','urban predicates')
    for label,rs in [('records',b),('topics',t),('statements',ur)]: check(len(rs)==um['counts'][label], f'urban {label}: count mismatch')
    for r in b: check(r['Шифра области'] in ti, f"urban bibliography: invalid theme {r['ID записа']}")
    for r in ur:
        check(r['record_id'] in bi, f"urban relation: invalid record {r['relation_id']}")
        check(r['predicate'] in up, f"urban relation: invalid predicate {r['relation_id']}")
    print(f'Urban module: {un} manifest files; {len(ur)} statements checked (not RDF/SHACL validation)')
    h=DATA/'1901'; hm=read_json(h/'manifest.json'); total=0
    check(set(hm['files_sha256']) == {'data/1901/'+n for n in ('awards-source-attested.csv','senators-source-attested.csv','deputies-source-attested.csv','heading-boundary-audit.csv','source-assertions.jsonld')}, '1901: incomplete or unexpected manifest inventory')
    for path,sha in hm['files_sha256'].items():
        target=(ROOT/path).resolve()
        check(target.is_relative_to(h),f'1901: invalid manifest path {path}')
        if target.is_relative_to(h): digest(target,sha)
    award_ids = set()
    for name in ('awards','senators','deputies'):
        rs=rows(h/(name+'-source-attested.csv')); keys(rs,'record_id',name); total+=len(rs)
        if name == 'awards': award_ids = {r['record_id'] for r in rs}
        for r in rs:
            check(bool(r['printed_page'].strip() and r['pdf_page'].strip()), f"1901 missing locator: {r['record_id']}")
            if r.get('person_candidate_id'): check(types.get(r['person_candidate_id'])=='Person', f"1901 unresolved candidate: {r['record_id']}")
        check(len(rs)==hm['record_counts'][name], f'1901 {name}: count mismatch')
        for r in rs: check(r['source_id'] in pubs,f"1901 unresolved source: {r['record_id']}")
    for r in rows(h/'heading-boundary-audit.csv'):
        check(r['record_id'] in award_ids, f"1901 unresolved heading boundary: {r['record_id']}")
    check(total==hm['total_source_attestations'], '1901: total count mismatch')
    print(f'1901 module: {len(hm["files_sha256"])} manifest files; {total} source attestations checked')
    g=DATA/'heritage/ovcar-kablar-2024'; gm=read_json(g/'manifest.json'); gr={}
    gn=manifest_files(g,gm,{'personal-name-index.csv','iconographic-index.csv','iconography-by-chapter.csv','map-places.csv','monastery-chapters.csv','suggested-graph-relations.csv'})
    for name,scope in [('personal-name-index','personal_entries'),('iconographic-index','iconographic_entries'),('iconography-by-chapter','iconography_chapter_occurrences'),('map-places','map_places'),('monastery-chapters','chapters'),('suggested-graph-relations','suggested_graph_relations')]:
        rs=rows(g/(name+'.csv'));gr[name]=rs
        check(len(rs)==gm['counts'][scope], f'heritage {name}: count mismatch')
        for r in rs:
            for k,typ in [('existing_place_id','Place'),('existing_institution_id','Institution'),('institution_id','Institution'),('source_publication_id','Publication')]:
                if r.get(k): check(types.get(r[k])==typ, f'heritage {name}: invalid {k} {r[k]}')
    terms=keys(gr['iconographic-index'],'term_id','heritage iconographic index');keys(gr['personal-name-index'],'person_index_entry_id','heritage personal index')
    for r in gr['iconography-by-chapter']: check(r['iconographic_term_id'] in terms, f"heritage unresolved iconographic term: {r['iconographic_term_id']}")
    merged={(r['subject_id'],r['relation'],r['object_id'],r['source_id']) for r in rel}
    for r in gr['suggested-graph-relations']:
        check((r['subject_id'],r['relation_type'],r['object_id'],gm['source_publication_id']) in merged,'heritage: documented integrated relation not found')
    chapters=keys(gr['monastery-chapters'],'chapter_name','heritage chapters')
    for r in gr['iconography-by-chapter']:
        check(r['chapter'] in chapters, f"heritage unresolved chapter: {r['chapter']}")
    print(f'Heritage module: {gn} manifest files; six CSV registers checked')
    validate_documentation()
    validate_urban_v2()
    for error in errors: print('ERROR:',error)
    print(f'Research-data validation: {len(errors)} error(s)')
    return bool(errors)
if __name__=='__main__':
    sys.exit(main())
