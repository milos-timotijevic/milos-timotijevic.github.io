#!/usr/bin/env python3
"""Read-only cross-layer integrity check, no external network dependency."""
import csv,json,re,sys
from pathlib import Path
from collections import defaultdict
ROOT=Path(sys.argv[1] if len(sys.argv)>1 else '.')
SITE='https://milos-timotijevic.github.io/'
BASE=SITE+'data/publications.jsonld#'
def rows(p):
 with (ROOT/p).open(encoding='utf-8-sig',newline='') as f:return list(csv.DictReader(f))
def nodes(p):return {n['@id']:n for n in json.loads((ROOT/p).read_text())['@graph']}
def walk(x):
 if isinstance(x,dict):
  yield x
  for v in x.values():yield from walk(v)
 elif isinstance(x,list):
  for v in x:yield from walk(v)
def oa(n):
 return {v['value'] for v in (n.get('identifier') if isinstance(n.get('identifier'),list) else [n.get('identifier')]) if isinstance(v,dict) and v.get('propertyID')=='OpenAlex'}
def link(n,w):
 same=n.get('sameAs',[]);return 'https://openalex.org/'+w in (same if isinstance(same,list) else [same])
pub=rows('data/publications.csv');links=rows('data/openalex-links.csv');m={r['local_id']:r['openalex_work_id'] for r in links}
assert len(m)==len(links)==len(set(m.values()))
assert all(r['link_status'] in {'VERIFIED_API','VERIFIED_REPORT'} and re.fullmatch(r'W\d+',r['openalex_work_id']) for r in links)
assert {r['id']:r['openalex_work_id'] for r in pub if r['openalex_work_id']}==m
p=nodes('data/publications.jsonld');g=nodes('data/knowledge-graph.jsonld');e=nodes('data/entities/entity-graph.jsonld')
byid={r['id']:r for r in pub};bibli=(ROOT/'bibliography/index.html').read_text()
for i,w in m.items():
 for n in (p[BASE+i],g[BASE+i]):assert oa(n)=={w} and link(n,w),(i,w)
 assert re.search(r'<a\b[^>]*href=["\']https://openalex.org/(?:works/)?'+w+r'["\']',bibli),i
 url=byid[i]['landing_page'];page=ROOT/url.split('#')[0].removeprefix(SITE)
 s=page.read_text()
 assert re.search(r'<a\b[^>]*href=["\']https://openalex.org/(?:works/)?'+w+r'["\']',s),i
 docs=[json.loads(a) for a in re.findall(r'<script\b[^>]*type=["\']application/ld\+json["\'][^>]*>(.*?)</script>',s,re.S|re.I)]
 assert any(oa(n)=={w} and (link(n,w) or any(v==f'https://openalex.org/works/{w}' for v in (n.get('sameAs') or []))) for d in docs for n in walk(d)),i
 if BASE+i in e:assert e[BASE+i].get('kg:openAlexIndexRecord')=={'@id':'https://openalex.org/'+w},i
dataset=g['https://doi.org/10.7910/DVN/LYPAQH'];assert oa(dataset)=={'W7240247442'} and link(dataset,'W7240247442')
assert 'https://openalex.org/W7240247442' in (ROOT/'data/index.html').read_text()
assert all('W'+x['previous_id'].removeprefix('W') not in m.values() and x['canonical_id'] in m.values() for x in rows('data/openalex-redirects.csv'))
print(f'PASS: {len(m)} unique publication identities (CSV, registry, JSON-LD, visible links, main graph, existing entity nodes); separate Dataverse record; redirects canonical.')
