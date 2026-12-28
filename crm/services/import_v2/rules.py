"""O-24: server-selected stable target sets; field changes never reselect them."""
import copy
import hashlib
import json
from phonenumbers import SUPPORTED_REGIONS
from . import schema
from .sources import SourceError


def category_slug(value):
 if isinstance(value,list):
  slugs={category_slug(v) for v in value}
  return next(iter(slugs)) if len(slugs)==1 else None
 for slug,name in schema.CATEGORY_NAMES.items():
  if value in (slug,name):return slug
 return None

def _initialize(candidate, settings, excluded):
 if candidate['key'] in excluded:candidate['excluded']=True
 if candidate['type'] in schema.PROFILES:
  candidate['fields'].setdefault('enrichment',settings['enrichment'])
  candidate['fields'].setdefault('phone_country',settings['phone_country'])


def _apply(candidate, rule, has_place):
 field=rule['field'];value=copy.deepcopy(rule['value'])
 if field=='missing_place':
  if candidate['type'] in schema.PROFILES and not candidate.get('excluded'):
   candidate.setdefault('missing_place',value)
 elif field=='place_mode':
  if candidate['type']=='place' or candidate['type'] in schema.PROFILES and has_place():
   candidate['fields']['place_mode']=value
 elif candidate['type'] in schema.PROFILES:
  if field=='phone_country':
   if any(number and not number.lstrip().startswith('+') for number,country in profile_phones(candidate)):
    candidate['fields'][field]=value
    for contact in candidate['contacts']:
     if contact.get('contact_type')=='PHONE' and not str(contact.get('contact_value','')).lstrip().startswith('+'):contact['contact_country']=value
  elif field in ('editorial_tags','internal_tags'):
   existing=candidate['fields'].get(field,[])
   if isinstance(existing,str):existing=[v.strip() for v in existing.split(';') if v.strip()]
   candidate['fields'][field]=value if rule['mode']=='REPLACE' else sorted(set(existing+value)) if rule['mode']=='ADD' else [v for v in existing if v not in value]
  elif field in ('category','subcategory'):
   old=candidate['fields'].get(field,[])
   old=old if isinstance(old,list) else [v.strip() for v in str(old).split(';') if v.strip()]
   if rule['mode']=='REPLACE':candidate['fields'][field]=value
   elif rule['mode']=='ADD':candidate['fields'][field]=list(dict.fromkeys(old+[value]))
   else:candidate['fields'][field]=[v for v in old if (category_slug(v) if field=='category' else v)!=value]
  else:candidate['fields'][field]=value


def effective_candidate(candidate, *, settings, excluded, rules, has_place):
 result=copy.deepcopy(candidate)
 _initialize(result, settings, excluded)
 for rule in rules:
  if result['key'] in rule['target_keys']:
   _apply(result, rule, lambda: has_place)
 return result


def effective(payload):
 result=copy.deepcopy(payload['candidates']);by_key={c['key']:c for c in result}
 excluded=set(payload.get('excluded_candidate_keys',[]))
 for candidate in result:
  _initialize(candidate,payload['settings'],excluded)
 for rule in payload['rules']:
  for key in rule['target_keys']:
   candidate=by_key[key]
   _apply(candidate, rule, lambda: bool(profile_places(candidate, payload)))
 return result


def tag_rules(rules, *, only_key=None):
    """Index the original operations separately from the frozen analysis basis."""
    result = {}
    for rule in rules:
        if rule["field"] not in ("editorial_tags", "internal_tags"):
            continue
        for key in rule["target_keys"]:
            if only_key is None or key == only_key:
                result.setdefault(key, []).append(rule)
    return result


def review_tags(candidate, by_key, profile):
    """Carry untouched CRM tags into the rule result without changing the source.

    The effective candidate already contains the final source-side additions and
    removals. A replacement discards the previous CRM base. Otherwise only the
    named removals can subtract from that base. Lists preserve literal commas.
    """
    operations = by_key.get(candidate["key"])
    if not operations or candidate["type"] not in schema.PROFILES:
        return candidate
    fields = dict(candidate["fields"])
    retained = {}
    for rule in operations:
        field = rule["field"]
        previous = retained.setdefault(field, profile.get(field, []))
        if rule["mode"] == "REPLACE":
            retained[field] = []
        elif rule["mode"] == "REMOVE":
            retained[field] = [name for name in previous if name not in rule["value"]]
    for field, names in retained.items():
        seen = {name.casefold() for name in names}
        fields[field] = names + [name for name in fields[field] if name.casefold() not in seen]
    return candidate | {"fields": fields, "tag_rule_fields": sorted(retained)}


def profile_phones(candidate):
 fields=candidate['fields']
 if candidate['type']=='actor':return [(str(fields.get('phone','')),str(fields.get('phone_country','')))]
 return [(str(c.get('contact_value','')),str(c.get('contact_country') or fields.get('phone_country',''))) for c in candidate['contacts'] if c.get('contact_type')=='PHONE']

def profile_places(candidate,payload):
 return [c['fields'].get('original_place_value','') for c in payload['candidates'] if c['type']=='place' and c['fields'].get('entity_type')==candidate['type'] and c['fields'].get('entity_source_id')==candidate['source_id']]

def select(payload,selection):
 if not isinstance(selection,dict) or set(selection)-{'scope','type','filter','keys'}:raise SourceError('INVALID_RULE_SELECTION')
 scope=selection.get('scope');kind=selection.get('type');filter=selection.get('filter');keys=selection.get('keys',[])
 if scope not in ('ALL','TYPE','FILTERED','MANUAL'):raise SourceError('INVALID_RULE_SCOPE')
 candidates=effective(payload)
 if scope in ('TYPE','FILTERED') and kind not in ('actor','person','link','place'):raise SourceError('INVALID_RULE_TYPE')
 if scope=='FILTERED' and (kind not in schema.PROFILES or filter not in schema.FILTERS):raise SourceError('INVALID_PREANALYSIS_FILTER')
 if scope=='MANUAL' and (not isinstance(keys,list) or len(keys)!=len(set(keys)) or set(keys)-{c['key'] for c in candidates}):raise SourceError('INVALID_MANUAL_SELECTION')
 targets=[]
 for c in candidates:
  match=scope=='ALL' or scope=='TYPE' and c['type']==kind or scope=='MANUAL' and c['key'] in keys
  if scope=='FILTERED' and c['type']==kind:
   fields=c['fields'];slug=category_slug(fields.get('category',''))
   if filter=='MISSING_CATEGORY':match=not fields.get('category') and 'category' not in c['conflicts']
   if filter=='MISSING_SUBCATEGORY':match=bool(slug and schema.SUBCATEGORIES[slug] and not fields.get('subcategory') and 'subcategory' not in c['conflicts'])
   if filter=='PHONE_COUNTRY':match=any(number and not number.lstrip().startswith('+') and not country for number,country in profile_phones(c))
  if match:targets.append(c['key'])
 canonical={'scope':scope,'type':kind if scope in ('TYPE','FILTERED') else None,'filter':filter if scope=='FILTERED' else None,'keys':sorted(keys) if scope=='MANUAL' else []}
 key=hashlib.sha256(json.dumps(canonical|{'target_keys':sorted(targets)},sort_keys=True).encode()).hexdigest()
 return canonical|{'selection_key':key,'target_keys':targets}

def missing_place_scope(payload):
 selected=set(payload['selection']['target_keys'])
 profiles={c['key'] for c in payload['candidates'] if c['type'] in schema.PROFILES and c['key'] in selected}
 excluded=profiles & set(payload.get('excluded_candidate_keys',[]))
 sourced={str(c['fields'].get('entity_type'))+':'+str(c['fields'].get('entity_source_id'))
          for c in payload['candidates'] if c['type']=='place'} & (profiles-excluded)
 prior={k for r in payload['rules'] if r['field']=='missing_place' and
        r['selection_key']!=payload['selection']['selection_key'] for k in r['target_keys']}
 eligible=profiles-excluded-sourced
 return dict(total=len(profiles),missing=len(eligible-prior),sourced=len(sourced),
             excluded=len(excluded),already_set=len(eligible & prior)), sorted(eligible-prior)


def set_rule(payload,*,field,mode,value,ctx=None,agreement_id=None):
 if field not in schema.RULE_FIELDS or mode not in ('ADD','REPLACE','REMOVE','KEEP'):raise SourceError('INVALID_RULE_FIELD_OR_MODE')
 if mode=='KEEP':
  selection=payload['selection']
  payload['rules']=[r for r in payload['rules'] if not (r['selection_key']==selection['selection_key'] and r['field']==field)]
  return payload
 if field in ('category','subcategory','editorial_tags','internal_tags'):
  if field=='category' and mode!='KEEP' and value not in schema.CATEGORY_NAMES:raise SourceError('ESTABLISHED_CATEGORY_REQUIRED')
  if field=='subcategory' and mode not in ('KEEP','REMOVE'):
   selected=payload['selection']['target_keys'];effective_by_key={c['key']:c for c in effective(payload)}
   # Parent is an explicit rule for THIS set or common established effective parent.
   parent_rule=next((r for r in reversed(payload['rules']) if r['selection_key']==payload['selection']['selection_key'] and r['field']=='category'),None)
   parents={category_slug(effective_by_key[k]['fields'].get('category','')) for k in selected if effective_by_key[k]['type'] in schema.PROFILES}
   parent=parent_rule['value'] if parent_rule and parent_rule['mode']!='REMOVE' else next(iter(parents)) if len(parents)==1 else None
   if not parent or value not in schema.SUBCATEGORIES[parent]:raise SourceError('SUBCATEGORY_PARENT_REQUIRED')
  if field.endswith('tags') and (not isinstance(value,list) or len(value)>30 or any(not isinstance(v,str) or not 1<=len(v)<=80 for v in value)):raise SourceError('INVALID_TAG_RULE')
 else:
  if mode not in ('REPLACE','KEEP'):raise SourceError('INVALID_RULE_MODE')
  if field=='phone_country' and value not in SUPPORTED_REGIONS:raise SourceError('EXPLICIT_PHONE_COUNTRY_REQUIRED')
  if field=='enrichment' and value not in schema.ENRICHMENT:raise SourceError('INVALID_ENRICHMENT')
  if field=='place_mode' and value not in ('INDIVIDUAL','GROUP_EQUAL'):raise SourceError('INVALID_PLACE_MODE')
 selection=payload['selection']
 rules=[r for r in payload['rules'] if not (r['selection_key']==selection['selection_key'] and r['field']==field)]
 targets=selection['target_keys']
 if field=='missing_place':
  from . import profile_places
  _,targets=missing_place_scope(payload)
  if not targets:raise SourceError('NO_MISSING_PLACES')
  value=profile_places.bulk_choice(value,ctx,agreement_id)
 rules.append(dict(selection_key=selection['selection_key'],target_keys=targets,field=field,mode=mode,value=value))
 payload['rules']=rules
 return payload

def summary(payload):
 candidates=effective(payload);counts={kind:sum(c['type']==kind for c in candidates) for kind in ('actor','person','link','place')}
 effects=[]
 for rule in payload['rules']:
  affected=[];places=set();profiles=set()
  for c in candidates:
   if c['key'] not in rule['target_keys']:continue
   if rule['field']=='place_mode':
    values=profile_places(c,payload) if c['type'] in schema.PROFILES else [c['fields'].get('original_place_value','')] if c['type']=='place' else []
    if any(values):
     affected.append(c['key'])
     places.update(" ".join(v.split()).casefold() for v in values if v.strip())
     fields=c['fields']
     profiles.add((fields.get('entity_type'),fields.get('entity_source_id')) if c['type']=='place' else (c['type'],c['source_id']))
   elif rule['field']=='missing_place':
    if not c.get('excluded') and c.get('missing_place')==rule['value']:affected.append(c['key'])
   elif c['type'] in schema.PROFILES:
    if rule['field']!='phone_country' or any(n and not n.lstrip().startswith('+') for n,country in profile_phones(c)):affected.append(c['key'])
  effect=dict(field=rule['field'],selection_key=rule['selection_key'],count=len(affected),place_values=len(places))
  if rule['field']=='place_mode':
   effect['profiles']=len(profiles & {(c['type'],c['source_id']) for c in candidates if c['type'] in schema.PROFILES})
  effects.append(effect)
 levels={level:0 for level in schema.ENRICHMENT}
 for candidate in candidates:
  if candidate['type'] in schema.PROFILES and not candidate.get('excluded'):
   level=candidate['fields']['enrichment']
   if level in levels:levels[level]+=1
 return {'missing_place_scope':missing_place_scope(payload)[0],'counts':counts,'enrichment_counts':levels,'selection_count':len(payload['selection']['target_keys']),'effects':effects,'applied_effects':[e for e in effects if e['count']],'candidate_problems':sum(len(c['problems']) for c in candidates),'analysis_available':False}
