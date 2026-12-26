"""Source-local consolidation and explicit mapping. No identity matching/approval."""
import copy
from . import display_names, schema
from .sources import SourceError


def _value(field,value,issues,ref):
 value=str(value).strip()
 if field not in schema.BOOLS or not value:return value
 if value.casefold() in ('true','false'):return value.casefold()=='true'
 issues.append(dict(code='INVALID_BOOLEAN',field=field,refs=[ref]));return value


def build(source,branch,mapping):
 issues=[];entries=[]
 if branch=='PACKAGE':
  if source['format'] not in ('XLSX','GOOGLE_SHEET') or source['contract']!=schema.VERSION or set(source['sheets'])!=set(schema.SHEETS):raise SourceError('KN_IMPORT_VERSION_AND_FOUR_SHEETS_REQUIRED')
  for sheet,fields in schema.SHEETS.items():
   table=source['sheets'][sheet]
   if set(table['headers'])!=set(fields):raise SourceError('KN_IMPORT_COLUMNS_MUST_MATCH_SCHEMA')
   for row in table['rows']:
    values={k:_value(k,v,issues,dict(sheet=sheet,row=row['row'],column=k)) for k,v in row['values'].items()}
    entries.append((sheet,values,dict(sheet=sheet,row=row['row'])))
 elif branch in ('CUSTOM','CHECKIN'):
  if not isinstance(mapping,dict) or not mapping:raise SourceError('MAPPING_REQUIRED')
  for sheet,selection in mapping.items():
   if sheet not in source['sheets'] or not isinstance(selection,dict) or set(selection)-{'entities','ignored','deferred'}:raise SourceError('INVALID_MAPPING_SHEET')
   table=source['sheets'][sheet]
   mapped_columns=set()
   entities=selection.get('entities',{})
   ignored=selection.get('ignored',[])
   deferred=selection.get('deferred',[])
   if not isinstance(entities,dict) or set(entities)-set(schema.SHEETS) or not isinstance(ignored,list) or not isinstance(deferred,list):raise SourceError('INVALID_MAPPING')
   for target,fields in entities.items():
    if not isinstance(fields,dict) or set(fields)-set(schema.SHEETS[target]):raise SourceError('INVALID_MAPPING_FIELD')
    for field,column in fields.items():
     if not isinstance(column,str) or column not in table['headers']:raise SourceError('INVALID_MAPPING_COLUMN')
     mapped_columns.add(column)
   if mapped_columns|set(ignored)|set(deferred)!=set(table['headers']) or set(ignored)&mapped_columns or set(deferred)&mapped_columns:raise SourceError('MAPPING_REQUIRES_EXPLICIT_COLUMN_CHOICE')
   for row in table['rows']:
    for column in deferred:issues.append(dict(code='DEFERRED_COLUMN_REQUIRES_REVIEW',field=column,refs=[dict(sheet=sheet,row=row['row'],column=column)]))
    actor_id=person_id=None
    for target in ('AKTØRER','PERSONER','KOBLINGER','STEDER'):
     fields=entities.get(target,{})
     if not fields:continue
     values={field:_value(field,row['values'].get(column,''),issues,dict(sheet=sheet,row=row['row'],column=column)) for field,column in fields.items()}
     if not any(v!='' for v in values.values()):continue
     identity=schema.IDENTITIES[target]
     values.setdefault(identity,f'{sheet}:{row["row"]}:{schema.TYPES[target]}')
     if target=='AKTØRER':actor_id=values[identity]
     if target=='PERSONER':person_id=values[identity]
     if target=='KOBLINGER':
      if actor_id:values.setdefault('actor_source_id',actor_id)
      if person_id:values.setdefault('person_source_id',person_id)
     if target=='STEDER' and bool(actor_id)!=bool(person_id):
      values.setdefault('entity_type','actor' if actor_id else 'person');values.setdefault('entity_source_id',actor_id or person_id)
     entries.append((target,values,dict(sheet=sheet,row=row['row'],mapping=fields)))
 else:raise SourceError('INVALID_SOURCE_BRANCH')
 candidates={};contact_owners={};contact_values={};link_pairs={}
 for sheet,values,ref in entries:
  kind=schema.TYPES[sheet];identity=values.get(schema.IDENTITIES[sheet],'')
  if not identity:
   issues.append(dict(code='SOURCE_ID_REQUIRED',refs=[ref],field=schema.IDENTITIES[sheet]));continue
  if not isinstance(identity,str) or len(identity)>160:raise SourceError('INVALID_SOURCE_ID')
  key=kind+':'+identity
  candidate=candidates.setdefault(key,dict(key=key,type=kind,source_id=identity,fields={},conflicts={},contacts=[],contact_choices=[],refs=[],problems=[]))
  candidate['refs'].append(ref)
  if kind=='link':
   pair=(values.get('actor_source_id',''),values.get('person_source_id',''))
   if identity in link_pairs and link_pairs[identity]!=pair:candidate['problems'].append(dict(code='LINK_ID_PAIR_CONFLICT',refs=[ref]))
   link_pairs.setdefault(identity,pair)
   contact_id=values.get('contact_source_id','')
   if contact_id:
    choice=next((v for v in candidate['contact_choices'] if v['contact_source_id']==contact_id),None)
    if choice is None:
     choice=dict(contact_source_id=contact_id,refs=[],conflicts=[]);candidate['contact_choices'].append(choice)
    choice['refs'].append(ref)
    if values.get('publish_contact','')!='':
     value=values['publish_contact']
     if choice['conflicts']:
      if value not in choice['conflicts']:choice['conflicts'].append(value)
     elif 'publish_contact' in choice and choice['publish_contact']!=value:
      choice['conflicts']=[choice.pop('publish_contact'),value]
      candidate['problems'].append(dict(code='CONFLICTING_CONTACT_PUBLICATION',refs=choice['refs']))
     else:choice['publish_contact']=value
   elif values.get('publish_contact','')!='':candidate['problems'].append(dict(code='CONTACT_REFERENCE_REQUIRED',refs=[ref]))
  if kind=='person' and (values.get('contact_value') or values.get('contact_source_id')):
   contact_id=values.get('contact_source_id') or f'{identity}:{ref["sheet"]}:{ref["row"]}'
   if contact_id in contact_owners and contact_owners[contact_id]!=identity:
    candidate['problems'].append(dict(code='CONTACT_ID_OWNER_CONFLICT',refs=[ref]))
    prior_owner=candidates.get('person:'+contact_owners[contact_id])
    if prior_owner:prior_owner['problems'].append(dict(code='CONTACT_ID_OWNER_CONFLICT',refs=prior_owner['refs']+[ref]))
    continue
   contact_owners.setdefault(contact_id,identity)
   contact={k:v for k,v in values.items() if k.startswith('contact_') and v!=''}
   contact['contact_source_id']=contact_id
   prior=contact_values.get(contact_id)
   if prior:
    prior['refs'].append(ref)
    for field,value in contact.items():
     if field in prior.get('conflicts',{}):
      if value not in prior['conflicts'][field]:prior['conflicts'][field].append(value)
     elif field in prior and prior[field]!=value:
      prior.setdefault('conflicts',{})[field]=[prior.pop(field),value]
      candidate['problems'].append(dict(code='CONTACT_VALUE_CONFLICT',field=field,refs=prior['refs']))
     else:prior[field]=value
   else:
    contact['refs']=[ref];candidate['contacts'].append(contact);contact_values[contact_id]=contact
  for field,value in values.items():
   if field==schema.IDENTITIES[sheet] or (kind=='person' and field.startswith('contact_')) or (kind=='link' and field in ('contact_source_id','publish_contact')) or value=='':continue
   old=candidate['fields'].get(field,'')
   if field in candidate['conflicts']:
    if value not in candidate['conflicts'][field]:candidate['conflicts'][field].append(value)
   elif old!='' and old!=value:
    candidate['conflicts'][field]=[old,value];candidate['fields'].pop(field,None)
   else:candidate['fields'][field]=value
 for candidate in candidates.values():
  display_names.suggest(candidate)
  fields=candidate['fields'];kind=candidate['type']
  for field,values in candidate['conflicts'].items():candidate['problems'].append(dict(code='CONFLICTING_SOURCE_VALUES',field=field,refs=candidate['refs']))
  if kind in ('actor','person') and not fields.get('name' if kind=='actor' else 'full_name'):candidate['problems'].append(dict(code='NAME_REQUIRES_REVIEW',refs=candidate['refs']))
  if kind=='link':
   for field,prefix in (('actor_source_id','actor'),('person_source_id','person')):
    if prefix+':'+str(fields.get(field,'')) not in candidates:candidate['problems'].append(dict(code='INVALID_REFERENCE',field=field,refs=candidate['refs']))
   for choice in candidate['contact_choices']:
    if contact_owners.get(choice['contact_source_id'])!=fields.get('person_source_id'):candidate['problems'].append(dict(code='CONTACT_REFERENCE_WRONG_PERSON',refs=choice['refs']))
  if kind=='place':
   entity_type=fields.get('entity_type');source_id=fields.get('entity_source_id')
   if entity_type not in ('actor','person') or str(entity_type)+':'+str(source_id) not in candidates:candidate['problems'].append(dict(code='INVALID_PLACE_ENTITY_REFERENCE',refs=candidate['refs']))
 for issue in issues:
  for candidate in candidates.values():
   if any(ref['sheet']==issue['refs'][0]['sheet'] and ref['row']==issue['refs'][0]['row'] for ref in candidate['refs']):candidate['problems'].append(issue)
 return {'candidates':list(candidates.values()),'source_problems':issues,'mapping_complete':branch=='PACKAGE' or bool(mapping)}


def mapping_suggestions(source):
 """Only exact known names are safe. Ambiguous source columns remain unresolved."""
 result={}
 aliases={'navn':('AKTØRER','name'),'aktørnavn':('AKTØRER','name'),'personnavn':('PERSONER','full_name'),'organisasjonsnummer':('AKTØRER','org_number'),'e-post':('AKTØRER','email')}
 for sheet,table in source['sheets'].items():
  rows=[]
  for column in table['headers']:
   targets=[(name,column) for name,fields in schema.SHEETS.items() if column in fields]
   if column.casefold() in aliases:targets=[aliases[column.casefold()]]
   target=targets[0] if len(targets)==1 else None
   rows.append(dict(column=column,target=list(target) if target else None,status='SUGGESTED' if target else 'REQUIRES_CHOICE',samples=[r['values'][column] for r in table['rows'][:2]]))
  result[sheet]=rows
 return result
