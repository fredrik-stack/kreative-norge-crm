"""Bounded public geographic sources; never accept CRM/person context or coordinates."""
from datetime import date
from functools import lru_cache
from pathlib import Path
import hashlib,json,re,unicodedata
from django.conf import settings
from django.core import signing
from django.utils import timezone
from urllib.parse import urlencode
from urllib.request import Request,build_opener,HTTPRedirectHandler

CATALOG=Path(__file__).resolve().parents[1]/'data/place_sources_20261129.json'
SOURCE_ATTRIBUTIONS=['SSB Klass (CC BY 4.0)','© Kartverket — https://www.kartverket.no']

class SourceError(Exception):pass

class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self,*args,**kwargs):return None

def normalize(value):
    if not isinstance(value,str):raise SourceError('INVALID_TEXT')
    return ' '.join(unicodedata.normalize('NFKC',value).casefold().split())

@lru_cache(maxsize=1)
def catalog():return json.loads(CATALOG.read_text())

def current(record):
    today=timezone.localdate().isoformat()
    if record['namespace']=='KARTVERKET_SSR_STED' and record.get('source_status')!='aktiv':return False
    return (record.get('valid_from') is None or record['valid_from']<=today) and (record.get('valid_to') is None or today<record['valid_to'])

def countries():
    return {r['country_code']:r['name'] for r in catalog()['records'] if r['kind']=='COUNTRY' and current(r)}

def record_key(record):return '|'.join(record[k] for k in ('namespace','external_id','version'))

def record_digest(record):return hashlib.sha256(json.dumps(record,sort_keys=True,separators=(',',':'),ensure_ascii=False).encode()).hexdigest()

def source_record(key):
    row=next((r for r in catalog()['records'] if record_key(r)==key),None)
    if row is None:raise SourceError('SOURCE_NOT_FOUND')
    return dict(row)


@lru_cache(maxsize=1)
def _current_index(day):
    """Cache only the bundled catalogue. Rebuild at the local validity boundary."""
    by_key, by_name, counties = {}, {}, {}
    for record in catalog()['records']:
        if not current(record):
            continue
        by_key[record_key(record)] = record
        if record['namespace'] == 'SSB_KLASS_104':
            counties[record['external_id']] = record
        for alias in {normalize(n) for n in [record['name'], *record['aliases']]}:
            by_name.setdefault(alias, []).append(record)
    return by_key, by_name, counties


def exact_records(name):
    return _current_index(timezone.localdate())[1].get(normalize(name), ())


def source_names(key):
    record = _current_index(timezone.localdate())[0].get(key)
    return [record['name'], *record['aliases']] if record else []


def draft_source(key):
    """Typed, versioned identity, including the county used in the displayed label."""
    records, _, counties = _current_index(timezone.localdate())
    record = records.get(key)
    if not record:
        return None
    county = counties.get(record.get('region_code')) if record['namespace'] == 'SSB_KLASS_131' else None
    return {k: record[k] for k in ('name', 'kind', 'country_code', 'municipality', 'namespace',
                                   'external_id', 'version', 'source_url', 'attribution')} | {
        'key': key, 'source_digest': record_digest([record, county]),
        'region': county['name'] if county else record.get('region', ''),
    }

def administrative_codes(record):
    """Derived only from controlled sources, never from a caller's strings."""
    if not current(record):return []
    if record['namespace']=='SSB_KLASS_104':
        return [{'namespace':'SSB_KLASS_104','code':record['external_id'],'version':record['version']}]
    if record['namespace']=='SSB_KLASS_131':
        result=[{'namespace':'SSB_KLASS_131','code':record['external_id'],'version':record['version']}]
        county=next((r for r in catalog()['records'] if r['namespace']=='SSB_KLASS_104' and r['external_id']==record['region_code'] and current(r)),None)
        if county:result.append({'namespace':'SSB_KLASS_104','code':county['external_id'],'version':county['version']})
        return result
    if record['namespace']=='KARTVERKET_SSR_STED':
        result=[]
        for code in record.get('municipality_codes',[]) or ([record['municipality_code']] if record.get('municipality_code') else []):
            municipality=next((r for r in catalog()['records'] if r['namespace']=='SSB_KLASS_131' and r['external_id']==code and current(r)),None)
            if municipality:result.extend(administrative_codes(municipality))
            elif code=='2100':result.append({'namespace':'KARTVERKET_SSR_TERRITORY','code':'2100','version':record['version']})
        if record.get('territory_code')=='2100':result.append({'namespace':'KARTVERKET_SSR_TERRITORY','code':'2100','version':record['version']})
        return list({(r['namespace'],r['code']):r for r in result}.values())
    return []

def search_sources(query,*,country_code=None,kind=None,limit=30):
    q=normalize(query)
    if not 2<=len(q)<=100:raise SourceError('INVALID_QUERY')
    if country_code is not None and country_code not in countries():raise SourceError('INVALID_COUNTRY')
    result=[]
    for r in catalog()['records']:
        if country_code and r['country_code']!=country_code:continue
        if kind and r['kind']!=kind:continue
        if any(q in normalize(n) for n in r['aliases']) or q==r['external_id'].casefold():
            result.append({**r,'key':record_key(r),'current':current(r)})
    rows = sorted(result,key=lambda r:(not r['current'],normalize(r['name']),r['external_id'],r['version']))[:limit]
    return [row | {'draft_source': draft_source(row['key'])} if row['current'] else row for row in rows]


def lookup_ssr(query,*,municipality_code=None):
    if settings.PLACE_PROVIDER_LOOKUP_ENABLED is not True:raise SourceError('PROVIDER_LOOKUP_DISABLED')
    return [{**r,'key':record_key(r),'current':True,'confirmation_token':signing.dumps(r,salt='place-ssr-v1',compress=True)}
            for r in _ssr_records(query,municipality_code=municipality_code)]

def _ssr_records(query,*,municipality_code=None,variants=False):
    """Transport shared by explicitly authorized callers. Never mint a general creation token here."""
    q=normalize(query)
    if not 2<=len(q)<=100 or any(c in query for c in ('@','\n','\r')):raise SourceError('INVALID_QUERY')
    params={'sok':query,'treffPerSide':20,'filtrer':'navn.stedsnummer,navn.stedstatus,navn.stedsnavn,navn.kommuner,navn.fylker,navn.navneobjekttype,metadata'}
    if variants and len(q)>=5:params['fuzzy']='true'
    if municipality_code:
        if not re.fullmatch(r'\d{4}',municipality_code) or not any(r['namespace']=='SSB_KLASS_131' and r['external_id']==municipality_code and current(r) for r in catalog()['records']):raise SourceError('INVALID_MUNICIPALITY')
        params['knr']=municipality_code
    url='https://ws.geonorge.no/stedsnavn/v1/sted?'+urlencode(params)
    try:
        with build_opener(NoRedirect).open(Request(url,headers={'Accept':'application/json','User-Agent':'Kreative-Norge-place-lookup'}),timeout=8) as response:
            if response.geturl().split('/')[2]!='ws.geonorge.no':raise SourceError('INVALID_PROVIDER_RESPONSE')
            raw=response.read(1_000_001)
            if len(raw)>1_000_000:raise SourceError('PROVIDER_RESPONSE_TOO_LARGE')
            body=json.loads(raw)
    except SourceError:raise
    except Exception:raise SourceError('PROVIDER_UNAVAILABLE') from None
    result=[]
    for row in body.get('navn',[])[:20]:
        if row.get('stedstatus')!='aktiv':continue
        names=[n['skrivemåte'] for n in row.get('stedsnavn',[]) if n.get('skrivemåtestatus') in ('godkjent og prioritert','internasjonal og prioritert') and isinstance(n.get('skrivemåte'),str)]
        if not names or type(row.get('stedsnummer')) is not int:continue
        # Reject incidental fuzzy matches; an explicit candidate must have a unique geographic context.
        municipalities=[m['kommunenummer'] for m in row.get('kommuner',[]) if re.fullmatch(r'\d{4}',str(m.get('kommunenummer','')))]
        r={'namespace':'KARTVERKET_SSR_STED','external_id':str(row['stedsnummer']),'version':timezone.localdate().isoformat(),'name':names[0],'aliases':list(dict.fromkeys(names)), 'kind':'TERRITORY' if row['stedsnummer']==586988 else {'Fylke':'REGION','Kommune':'MUNICIPALITY','By':'CITY'}.get(row.get('navneobjekttype'),'LOCALITY'),'country_code':'NO','region':', '.join(x.get('fylkesnavn','') for x in row.get('fylker',[])),'municipality':', '.join(x.get('kommunenavn','') for x in row.get('kommuner',[])),'region_code':'','municipality_code':'','municipality_codes':municipalities,'valid_from':None,'valid_to':None,'source_status':'aktiv','source_url':'https://ws.geonorge.no/stedsnavn/v1/sted?stedsnummer='+str(row['stedsnummer']),'attribution':'© Kartverket — https://www.kartverket.no'}
        if not municipalities:continue
        if variants and isinstance(row.get('navneobjekttype'),str):
            r['place_type']=row['navneobjekttype'][:80]
        result.append(r)
    return result


def confirmed_source(*,source_key=None,confirmation_token=None):
    if (source_key is None)==(confirmation_token is None):raise SourceError('EXPLICIT_SOURCE_REQUIRED')
    if source_key is not None:
        if not isinstance(source_key,str) or len(source_key)>250:raise SourceError('INVALID_SOURCE')
        r=source_record(source_key)
    else:
        if settings.PLACE_PROVIDER_LOOKUP_ENABLED is not True:raise SourceError('PROVIDER_LOOKUP_DISABLED')
        if not isinstance(confirmation_token,str) or len(confirmation_token)>8000:raise SourceError('INVALID_SOURCE')
        try:r=signing.loads(confirmation_token,salt='place-ssr-v1',max_age=900)
        except signing.BadSignature:raise SourceError('STALE_SOURCE_CONFIRMATION') from None
        # Signed, short-lived server-whitelisted data: no provider request inside a write transaction.
    if not current(r):raise SourceError('HISTORICAL_SOURCE_REQUIRES_REVIEW')
    return r
