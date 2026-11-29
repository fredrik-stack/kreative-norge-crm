"""Deterministic candidates, never truth or writes. Public codes with dated lineage."""
from collections import defaultdict,deque
from functools import lru_cache
from pathlib import Path
import json,re
from . import place_sources as sources

@lru_cache(maxsize=1)
def _index():
    names=defaultdict(list);codes=defaultdict(list);current={}
    for row in sources.catalog()['records']:
        for name in row['aliases']:
            names[sources.normalize(name)].append(row)
            base=re.sub(r'\s*\([^()]+\)$','',name)
            if base!=name:names[sources.normalize(base)].append(row)
        codes[(row['namespace'],row['external_id'])].append(row)
        if sources.current(row):current[(row['namespace'],row['version'],row['external_id'])]=row
    return names,codes,current

@lru_cache(maxsize=1)
def _successor_graph():
    versions={r['version']:r['valid_from']for r in sources.catalog()['sources']if r.get('classification')in(104,131)}
    changed=set();splits=set()
    data=json.loads((Path(__file__).resolve().parents[1]/'data/place_correspondences_20261129.json').read_text());graph=defaultdict(set)
    for table in data['tables']:
        namespace='SSB_KLASS_'+str(table['classification']);a=table['source_version'];b=table['target_version']
        mapping=defaultdict(set)
        for item in table['maps']:
            old,new=(item['source'],item['target'])if versions[a]<versions[b]else(item['target'],item['source'])
            mapping[old].add(new)
        oldv,newv=(a,b)if versions[a]<versions[b]else(b,a)
        for code,targets in mapping.items():
            changed.add((namespace,oldv,code))
            if len(targets)==1:graph[(namespace,oldv,code)].add((namespace,newv,next(iter(targets))))
            else:splits.add((namespace,oldv,code))
    # Change tables contain changed codes only. Carry an unchanged exact code/name
    # across adjacent dated versions; this yields review candidates, never mapping.
    records=sources.catalog()['records']
    for namespace in ('SSB_KLASS_104','SSB_KLASS_131'):
        ordered=sorted({r['version'] for r in records if r['namespace']==namespace},key=lambda v:versions[v])
        for oldv,newv in zip(ordered,ordered[1:]):
            older={r['external_id']:r for r in records if r['namespace']==namespace and r['version']==oldv}
            newer={r['external_id']:r for r in records if r['namespace']==namespace and r['version']==newv}
            for code in older.keys()&newer.keys():
                if older[code]['name']==newer[code]['name'] and (namespace,oldv,code)not in changed:
                    graph[(namespace,oldv,code)].add((namespace,newv,code))
    return graph,splits


def lineage(record):
    key=(record['namespace'],record['version'],record['external_id']);current=_index()[2]
    if key in current:return [current[key]],False
    queue=deque([key]);seen=set();found={};unresolved=False
    graph,splits=_successor_graph()
    while queue:
        key=queue.popleft()
        if key in seen:continue
        seen.add(key)
        if key in current:found[key]=current[key]
        else:
            next_keys=graph.get(key,())
            if key in splits or not next_keys:unresolved=True
            queue.extend(next_keys)
    return list(found.values()),unresolved


def current_successors(record):return lineage(record)[0]


def _candidate(record):
    return {k:record.get(k)for k in ('namespace','external_id','version','name','kind','country_code','region_code','municipality_code','valid_from','valid_to')}|{'source_key':sources.record_key(record)}


def _part(raw,region_code=None,country_code=None):
    value=sources.normalize(raw);names,codes,_=_index()
    options=list(names.get(value,[]))
    if re.fullmatch(r'\d{4}',value):options+=codes.get(('SSB_KLASS_131',value),[])
    if re.fullmatch(r'\d{2}',value):options+=codes.get(('SSB_KLASS_104',value),[])
    if country_code:options=[r for r in options if r['country_code']==country_code]
    # Municipalities/localities take precedence over a same-labelled county/country.
    municipalities=[r for r in options if r['kind']=='MUNICIPALITY']
    if municipalities:options=municipalities
    elif any(r['kind']in('REGION','TERRITORY')for r in options):options=[r for r in options if r['kind']in('REGION','TERRITORY')]
    current={};historical={};lines=[];has_current=False;unresolved_history=False
    for r in options:
        if sources.current(r):current[sources.record_key(r)]=r;has_current=True
        else:
            historical[sources.record_key(r)]=r
            successors,blocked=lineage(r)
            unresolved_history|=blocked
            for successor in successors:current[sources.record_key(successor)]=successor
            if successors:lines.append({'source':_candidate(r),'successors':[_candidate(x)for x in successors]})
    candidates=[r for r in current.values()if region_code is None or r.get('region_code')==region_code]
    if len(candidates)>1:status='AMBIGUOUS'
    elif len(candidates)==1:
        if candidates[0]['kind']=='COUNTRY'and candidates[0]['country_code']!='NO':status='FOREIGN_REVIEW'
        elif unresolved_history:status='HISTORICAL_REVIEW'
        elif has_current:status='CURRENT_CANDIDATE'
        else:status='HISTORICAL_REVIEW'
    elif historical:status='HISTORICAL_REVIEW'
    else:status='FOREIGN_REVIEW'if country_code and country_code!='NO'else'UNRESOLVED'
    return {'raw_text':raw,'status':status,'country_code':country_code,'candidates':[_candidate(r)for r in sorted(candidates,key=sources.record_key)],'historical_candidates':[_candidate(r)for r in historical.values()],'lineage':lines,'unresolved_history':unresolved_history,'mapping_approved':False}


def parse_legacy(raw):
    if raw is None:raw=''
    if not isinstance(raw,str)or len(raw)>4000:raise sources.SourceError('INVALID_LEGACY_PLACE_TEXT')
    if not raw.strip():return {'raw_text':raw,'status':'EMPTY','parts':[],'writes':0,'mapping_approved':False}
    # A final country/county qualifies a place; it is not an extra unrelated place.
    comma=[s.strip()for s in raw.split(',')]
    country=region=None
    if len(comma)==2:
        qualifiers=[r for r in _index()[0].get(sources.normalize(comma[-1]),[])if sources.current(r)]
        country_row=next((r for r in qualifiers if r['kind']=='COUNTRY'),None)
        region_row=next((r for r in qualifiers if r['kind']=='REGION'),None)
        if country_row:country=country_row['country_code']
        elif region_row:region=region_row['region_code'];country='NO'
        if country or region:
            result=_part(comma[0],region,country)
            if country_row or result['candidates']:
                return {'raw_text':raw,'status':'CURRENT_CANDIDATE'if result['status']=='CURRENT_CANDIDATE'else'REVIEW_REQUIRED','parts':[result],'writes':0,'mapping_approved':False}
    parts=[p.strip()for p in re.split(r'[;,\n/]+',raw)if p.strip()]
    if len(parts)>30:raise sources.SourceError('TOO_MANY_PLACE_PARTS')
    parsed=[_part(p)for p in parts]
    return {'raw_text':raw,'status':'CURRENT_CANDIDATE'if parsed and all(p['status']=='CURRENT_CANDIDATE'for p in parsed)else'REVIEW_REQUIRED','parts':parsed,'writes':0,'mapping_approved':False}
