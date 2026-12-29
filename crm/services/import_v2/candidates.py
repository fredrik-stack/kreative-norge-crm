"""Source-local consolidation and explicit mapping. No identity matching/approval."""
import copy
import re
from . import display_names, schema
from .sources import SourceError


def _value(field,value,issues,ref):
 value=str(value).strip()
 if field not in schema.BOOLS or not value:return value
 if value.casefold() in ('true','false'):return value.casefold()=='true'
 issues.append(dict(code='INVALID_BOOLEAN',field=field,refs=[ref]));return value



def mixed_phone(column):
    return re.fullmatch(r"mobil\s*/\s*kontor", column.strip(), re.IGNORECASE) is not None


def phone_mapping(selection, table, mapped_columns):
    """Bind each nonempty number to a physical source row before creating candidates."""
    if "phone" not in selection:
        return None, {}
    phone = selection["phone"]
    if not isinstance(phone, dict) or set(phone) != {"column", "owners"}:
        raise SourceError("INVALID_PHONE_MAPPING")
    column = phone["column"]
    if not isinstance(column, str) or column not in table["headers"] or not mixed_phone(column) or column in mapped_columns:
        raise SourceError("INVALID_PHONE_MAPPING")
    owners = phone["owners"]
    rows = {str(row["row"]) for row in table["rows"] if row["values"][column].strip()}
    if owners in ("actor", "person"):
        owners = {row: owners for row in rows}
    if not isinstance(owners, dict) or set(owners) != rows or any(
        owner not in ("actor", "person", "omit") for owner in owners.values()
    ):
        raise SourceError("PHONE_OWNER_REQUIRED")
    entities = selection.get("entities", {})
    for owner, sheet, field in (("actor", "AKTØRER", "phone"), ("person", "PERSONER", "contact_value")):
        if owner in owners.values() and field in entities.get(sheet, {}):
            raise SourceError("DUPLICATE_PHONE_MAPPING")
    mapped_columns.add(column)
    return column, owners


def _channels(selection, table, mapped, profile):
    """Resolve every nonempty typed cell to one explicit owner per row."""
    columns = selection.get("contacts", [])
    if not isinstance(columns, list) or len(columns) > len(table["headers"]):
        raise SourceError("INVALID_CONTACT_MAPPING")
    if columns and not profile:
        raise SourceError("PROFILE_TYPE_REQUIRED")
    rows = {}
    legacy, owners = phone_mapping(selection, table, mapped)
    if legacy:
        mapped.remove(legacy)
        columns = [*columns, {"kind": "PHONE", "column": legacy, "owners": owners}]
    for spec in columns:
        if not isinstance(spec, dict) or set(spec) != {"kind", "column", "owners"}:
            raise SourceError("INVALID_CONTACT_MAPPING")
        kind, column, owners = spec["kind"], spec["column"], spec["owners"]
        if (kind not in ("EMAIL", "PHONE") or not isinstance(column, str)
                or column not in table["headers"] or column in mapped):
            raise SourceError("INVALID_CONTACT_MAPPING")
        mapped.add(column)
        filled = {str(row["row"]) for row in table["rows"] if row["values"][column].strip()}
        if owners in ("person", "actor"):
            owners = {key: owners for key in filled}
        if not isinstance(owners, dict) or set(owners) != filled:
            raise SourceError("CONTACT_OWNER_REQUIRED")
        for key, owner in owners.items():
            if owner not in ("actor", "person", "omit") or profile in schema.PROFILES and owner not in ("omit", profile):
                raise SourceError("CONTACT_OWNER_REQUIRED")
            if owner != "omit":
                rows.setdefault(int(key), []).append((owner, kind, column))
    return rows


def _row_groups(sheet, table, entities, selection, questions):
    """A repeated name is only a question. Require a decision for each physical group."""
    answers = selection.get("row_groups", {})
    if not isinstance(answers, dict) or any(type(value) is not bool for value in answers.values()):
        raise SourceError("INVALID_ROW_GROUP")
    groups = {}
    for target, field in (("AKTØRER", "name"), ("PERSONER", "full_name")):
        fields = entities.get(target, {})
        if field not in fields:
            continue
        key = schema.IDENTITIES[target]
        for row in table["rows"]:
            values = row["values"]
            if any(values.get(column, "").strip() for column in
                   (fields.get(key), entities.get("KOBLINGER", {}).get(key))):
                continue
            name = values[fields[field]].strip()
            if name:
                groups.setdefault((schema.TYPES[target], name), []).append(row["row"])
    aliases, known = {}, set()
    for (kind, name), numbers in groups.items():
        if len(numbers) < 2:
            continue
        key = f"{kind}:{numbers[0]}"
        known.add(key)
        if questions is not None:
            questions.append(dict(sheet=sheet, key=key, name=name, kind=kind, rows=numbers))
        if answers.get(key):
            for number in numbers:
                aliases[kind, number] = numbers[0]
    if set(answers) - known:
        raise SourceError("INVALID_ROW_GROUP")
    return aliases


def _custom_entries(source, mapping, issues, questions=None):
    """Prefer a supplied link ID even if only the last channel row has it."""
    def supplies_ids(selection):
        if not isinstance(selection, dict) or not selection.get("link_rows"):
            return False
        entities = selection.get("entities")
        links = entities.get("KOBLINGER") if isinstance(entities, dict) else None
        return isinstance(links, dict) and "link_source_id" in links

    pairs, references = {}, {}
    entries = _mapped_entries(source, mapping, issues, questions)
    # Ordinary flat lists have no link IDs. Keep those and legacy imports streaming.
    if isinstance(mapping, dict) and any(map(supplies_ids, mapping.values())):
        entries = list(entries)
        for target, values, ref in entries:
            if target != "KOBLINGER" or not mapping[ref["sheet"]].get("link_rows"):
                continue
            pair = values["actor_source_id"], values["person_source_id"]
            identity = values.get("link_source_id")
            if identity and (pairs.setdefault(pair, identity) != identity or references.setdefault(identity, pair) != pair):
                raise SourceError("ROW_REFERENCE_CONFLICT", sheet=ref["sheet"], row=ref["row"])
    for target, values, ref in entries:
        if target == "KOBLINGER" and not values.get("link_source_id") and mapping[ref["sheet"]].get("link_rows"):
            pair = values["actor_source_id"], values["person_source_id"]
            identity = pairs.setdefault(pair, f'{ref["sheet"]}:{ref["row"]}:link')
            if references.setdefault(identity, pair) != pair:
                raise SourceError("ROW_REFERENCE_CONFLICT", sheet=ref["sheet"], row=ref["row"])
            values["link_source_id"] = identity
        yield target, values, ref


def _mapped_entries(source, mapping, issues, questions):
    if not isinstance(mapping, dict) or not mapping:
        raise SourceError("MAPPING_REQUIRED")
    profile_ids, channel_ids = {}, {}
    for sheet, selection in mapping.items():
        if (sheet not in source["sheets"] or not isinstance(selection, dict)
                or set(selection) - {"entities", "ignored", "deferred", "phone", "place_owner", "contacts",
                                    "profile_type", "link_rows", "row_groups"}):
            raise SourceError("INVALID_MAPPING_SHEET")
        table = source["sheets"][sheet]
        mapped = set()
        entities = selection.get("entities", {})
        ignored, deferred = selection.get("ignored", []), selection.get("deferred", [])
        profile = selection.get("profile_type")
        if "profile_type" in selection and profile not in ("actor", "person", "mixed"):
            raise SourceError("PROFILE_TYPE_REQUIRED")
        linked = selection.get("link_rows")
        if ("link_rows" in selection and (type(linked) is not bool or profile != "mixed")
                or "row_groups" in selection and not linked):
            raise SourceError("INVALID_ROW_GROUP")
        if (not isinstance(entities, dict) or set(entities) - set(schema.SHEETS)
                or not isinstance(ignored, list) or not isinstance(deferred, list)):
            raise SourceError("INVALID_MAPPING")
        if profile:
            if profile == "person" and ("AKTØRER" in entities or "KOBLINGER" in entities):
                raise SourceError("PROFILE_TYPE_CONFLICT")
            if profile == "actor" and ("PERSONER" in entities or "KOBLINGER" in entities):
                raise SourceError("PROFILE_TYPE_CONFLICT")
        for target, fields in entities.items():
            if not isinstance(fields, dict) or set(fields) - set(schema.SHEETS[target]):
                raise SourceError("INVALID_MAPPING_FIELD")
            for field, column in fields.items():
                if not isinstance(column, str) or column not in table["headers"] or profile and column in mapped:
                    raise SourceError("INVALID_MAPPING_COLUMN")
                mapped.add(column)
        if not all(isinstance(c, str) for c in ignored+deferred) or set(ignored) & set(deferred):
            raise SourceError("INVALID_MAPPING")
        if profile and selection.get("contacts") and any(
                key.startswith("contact_") for key in entities.get("PERSONER", {})):
            raise SourceError("INVALID_CONTACT_MAPPING")
        row_contacts = _channels(selection, table, mapped, profile)
        if any(re.fullmatch(r"hvor vil du delta\??", column.strip(), re.IGNORECASE) for column in mapped):
            raise SourceError("ATTENDANCE_NOT_PROFILE")
        place_owner = selection.get("place_owner")
        if (place_owner not in (None, "actor", "person") or place_owner and
                ({"entity_type", "entity_source_id"} & set(entities.get("STEDER", {})) or
                 profile in schema.PROFILES and profile != place_owner)):
            raise SourceError("INVALID_PLACE_OWNER")
        if mapped | set(ignored) | set(deferred) != set(table["headers"]) or set(ignored+deferred) & mapped:
            raise SourceError("MAPPING_REQUIRES_EXPLICIT_COLUMN_CHOICE")
        if linked is False and entities.get("KOBLINGER"):
            raise SourceError("INDEPENDENT_LINK_FIELDS")
        aliases = _row_groups(sheet, table, entities, selection, questions) if linked else {}
        for row in table["rows"]:
            at = dict(sheet=sheet, row=row["row"])
            for column in deferred:
                issues.append(dict(code="DEFERRED_COLUMN_REQUIRES_REVIEW", field=column, refs=[dict(at, column=column)]))
            actor_id = person_id = None
            typed = row_contacts.get(row["row"], [])
            for target in ("AKTØRER", "PERSONER", "KOBLINGER", "STEDER"):
                fields = dict(entities.get(target, {}))
                person_cells = []
                for owner, channel, column in typed:
                    if owner == "actor" and target == "AKTØRER":
                        if channel.lower() in fields:
                            raise SourceError("DUPLICATE_ACTOR_CONTACT", **at)
                        fields[channel.lower()] = column
                    if owner == "person" and target == "PERSONER":
                        person_cells.append((channel, column))
                same_row = linked and target == "KOBLINGER" and actor_id and person_id
                if not fields and not person_cells and not same_row:
                    continue
                values = {field: _value(field, row["values"][column], issues, dict(at, column=column))
                          for field, column in fields.items()}
                if not profile and person_cells:  # Legacy combined "Mobil / kontor" column
                    if values.get("contact_type") not in (None, "", "PHONE"):
                        raise SourceError("DUPLICATE_PHONE_MAPPING")
                    fields["contact_value"] = person_cells[0][1]
                    values.update(contact_type="PHONE", contact_value=row["values"][fields["contact_value"]].strip())
                    person_cells = []
                identity = schema.IDENTITIES[target]
                data = {key for key, value in values.items() if value != ""}
                if not data and not person_cells and not same_row:
                    continue
                kind = schema.TYPES[target]
                if linked and kind in schema.PROFILES:
                    column = entities.get("KOBLINGER", {}).get(identity)
                    explicit = row["values"].get(column, "").strip()
                    if explicit:
                        if values.get(identity) and values[identity] != explicit:
                            raise SourceError("ROW_REFERENCE_CONFLICT", **at)
                        values[identity] = explicit
                # The same safeguard applies to old clients without a sheet type.
                if target == "AKTØRER" and not data & {"name", "org_number", "website"}:
                    if data - {identity}:
                        raise SourceError("ACTOR_OWNER_MISSING", **at)
                    if linked:
                        actor_id = values.get(identity)
                    continue
                if profile and target == "PERSONER" and not person_cells and not data - {identity}:
                    if linked:
                        person_id = values.get(identity)
                    continue
                supplied = bool(values.get(identity))
                if (identity not in values or profile and not values[identity]) and not (linked and kind == "link"):
                    number = aliases.get((kind, row["row"]), row["row"])
                    values[identity] = f'{sheet}:{number}:{kind}'
                if kind in schema.PROFILES and profile_ids.setdefault((kind, values[identity]), supplied) != supplied:
                    raise SourceError("ROW_REFERENCE_CONFLICT", **at)
                if target == "AKTØRER":
                    actor_id = values[identity]
                if target == "PERSONER":
                    person_id = values[identity]
                if target == "KOBLINGER":
                    for key, owner in (("actor_source_id", actor_id), ("person_source_id", person_id)):
                        if owner and (key not in values or linked and not values[key]):
                            values[key] = owner
                    if linked and not (values.get("actor_source_id") and values.get("person_source_id")):
                        raise SourceError("ROW_REFERENCE_REQUIRED", **at)
                if target == "STEDER" and place_owner:
                    owner_id = actor_id if place_owner == "actor" else person_id
                    if not owner_id:
                        raise SourceError("PLACE_OWNER_REQUIRED", **at)
                    values.update(entity_type=place_owner, entity_source_id=owner_id)
                elif target == "STEDER" and actor_id and person_id and not {"entity_type", "entity_source_id"} & set(fields):
                    raise SourceError("PLACE_OWNER_REQUIRED", **at)
                elif target == "STEDER" and bool(actor_id) != bool(person_id):
                    values.setdefault("entity_type", "actor" if actor_id else "person")
                    values.setdefault("entity_source_id", actor_id or person_id)
                yield target, values, dict(at, mapping=fields)
                for channel, column in person_cells:
                    # Physical coordinates remain stable across reordering of choices and reanalysis.
                    number = table["headers"].index(column) + 1
                    contact = dict(person_source_id=person_id, contact_type=channel,
                                   contact_source_id=f'{sheet}:{row["row"]}:{number}:{channel}',
                                   contact_value=row["values"][column])
                    if linked:
                        contact["contact_source_id"] = channel_ids.setdefault(
                            (person_id, channel, contact["contact_value"]), contact["contact_source_id"])
                    yield target, contact, dict(at, mapping={"contact_value": column}, column=column)


def build(source,branch,mapping,*,questions=None):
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
  entries=_custom_entries(source,mapping,issues,questions)
 else:raise SourceError('INVALID_SOURCE_BRANCH')
 candidates={};contact_owners={};contact_values={};link_pairs={}
 for sheet,values,ref in entries:
  kind=schema.TYPES[sheet];identity=values.get(schema.IDENTITIES[sheet],'')
  if not identity:
   issues.append(dict(code='SOURCE_ID_REQUIRED',refs=[ref],field=schema.IDENTITIES[sheet]));continue
  if not isinstance(identity,str) or len(identity)>160:raise SourceError('INVALID_SOURCE_ID')
  key=kind+':'+identity
  candidate=candidates.setdefault(key,dict(key=key,type=kind,source_id=identity,fields={},conflicts={},contacts=[],contact_choices=[],refs=[],problems=[]))
  if 'column' not in ref:candidate['refs'].append(ref)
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


ACTOR_NAMES = ("aktørnavn", "virksomhetsnavn", "virksomhet", "bedrift / arrangør", "organisasjon", "aktør", "organisasjonsnavn")
PERSON_NAMES = ("full_name", "personnavn", "kontaktperson", "navn på person", "deltakernavn")
CHANNELS = {"epostadresse": "EMAIL", "epost": "EMAIL", "email": "EMAIL",
            "telefonnummer": "PHONE", "telefon": "PHONE", "mobil": "PHONE", "phone": "PHONE"}


def suggested_profile(table):
    headers = {column.casefold() for column in table["headers"]}
    actor = any(name in headers for name in ACTOR_NAMES)
    person = any(name in headers for name in PERSON_NAMES)
    if actor and person:
        return "mixed"
    if actor:
        return "actor"
    if person:
        return "person"
    return None


def mapping_suggestions(source):
    """Generic names and contact columns need the editor's choice of profile."""
    result = {}
    aliases = {"org.nr": ("AKTØRER","org_number"), "nettside": ("AKTØRER","website"),
               "tittel": ("KOBLINGER","title"), "rolle": ("KOBLINGER","role"),
               "organisasjonsnummer": ("AKTØRER","org_number"),
               "sted": ("STEDER","original_place_value"), "fylke": ("STEDER","region"),
               **{name: ("AKTØRER","name") for name in ACTOR_NAMES},
               **{name: ("PERSONER","full_name") for name in PERSON_NAMES}}
    for sheet, table in source["sheets"].items():
        rows = []
        # Distinguish the profile's own source key from an explicitly named link reference.
        mixed = suggested_profile(table) == "mixed"
        profile_keys = {"actor_source_id": ("AKTØRER", "actor_source_id"),
                        "person_source_id": ("PERSONER", "person_source_id"),
                        "Koblet kontakt": ("KOBLINGER", "contact_source_id")}
        if {"contact_type", "contact_value"} <= set(table["headers"]):
            profile_keys["contact_source_id"] = ("PERSONER", "contact_source_id")
        for column in table["headers"]:
            label = column.casefold()
            targets = [(name, column) for name, fields in schema.SHEETS.items() if column in fields]
            target = aliases.get(label, targets[0] if len(targets) == 1 else None)
            if mixed:
                target = profile_keys.get(column, target)
            channel = CHANNELS.get(re.sub(r"[-\s]+|[0-9]+$", "", label))
            if label in ("navn", "name") or channel or mixed_phone(column):
                target = None
            offer = dict(column=column, target=list(target) if target else None,
                         status="SUGGESTED" if target else "REQUIRES_CHOICE",
                         samples=[r["values"][column] for r in table["rows"][:2]])
            if channel:
                offer["channel"] = channel
            if mixed_phone(column):
                offer["phones"] = column_values(table, column)
            rows.append(offer)
        result[sheet] = rows
    return result


def column_values(table, column):
    return [{"row": r["row"], "value": r["values"][column]} for r in table["rows"] if r["values"][column].strip()]
