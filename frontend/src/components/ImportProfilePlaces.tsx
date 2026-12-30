import {useEffect, useRef, useState} from "react";
import {
  searchPlaces, type PlaceRecord, type CatalogPlace, type ImportPlaceDecision, type ImportPlaceRelation, type ImportReviewDetail,
  type ImportReviewCommand, type ImportV2State,
} from "../api";
import {Field} from "./Field";
import {CatalogLabel, placeLabel, ReviewPlaceChoice} from "./ImportReviewChoices";
import {PublicSwitch} from "./PublicSwitch";

type Props={
  detail:ImportReviewDetail; disabled:boolean;
  change:(command:ImportReviewCommand)=>Promise<boolean>;
};
type Editor=Props & {
  tenantId:number;
  onEditing:(key:string,dirty:boolean,saving:boolean)=>void;
};

function placeCommand(row:ImportPlaceRelation|undefined,item?:PlaceRecord):ImportReviewCommand {
  return {
    type:"PROFILE_PLACE",place_ordinal:row?.ordinal??null,expected_place_revision:row?.revision??null,
    mode:item?"SELECT":"OMIT",place_id:item?.id??null,place_revision:item?.revision??null,
  };
}

function PlaceChoice({row,...props}:Editor & {row?:ImportPlaceRelation}){
  const {detail,change,disabled}=props;
  const [editing,setEditing]=useState(false);
  const value=row??detail.additional_place;
  const research=!row&&!value&&detail.model_trial?detail.card?.research:undefined;
  const place=research?.place;
  const suggested=place?.option;
  const options=[...(row?.options??[]),...(row?.catalog_options??[])];
  const chosen=value?.selected??value?.catalog;
  const offer=row?.offer??row?.catalog_offer;
  const confirmed=chosen&&!value?.problem&&(!row||row.status==="APPROVED");
  const omitted=row?.status==="SKIPPED";
  const focus=row?"dependency:"+row.ordinal:"original_place_value";
  const needsIdentity=!detail.review.decisions.identity&&!detail.proposed_identity;
  async function submit(cmd:ImportReviewCommand){
    const saved=await change(cmd);
    if(saved)setEditing(false);
    return saved;
  }
  const select=(item?:PlaceRecord|CatalogPlace)=>submit(item&&"source_digest" in item?
    {type:"PROFILE_PLACE",mode:"CATALOG",source_key:item.key,source_digest:item.source_digest,
     place_ordinal:row?.ordinal??null,expected_place_revision:row?.revision??null}:placeCommand(row,item));
  const missing=row&&!confirmed&&!omitted&&!options.length&&!value?.unresolved;
  return <div className="import-review-fields">
    {value?.problem==="PLACE_IDENTITY_CHANGED"&&<p role="alert">Profilen er endret. Bekreft stedet på nytt.</p>}
    {value?.problem==="PLACE_CHANGED"&&<p role="alert">Stedet er endret. Velg på nytt.</p>}
    {needsIdentity&&<p>Velg hvilken profil stedet tilhører først.</p>}
    {confirmed&&<p role="status">Bekreftet · {"source_digest" in chosen?<CatalogLabel item={chosen}/>:placeLabel(chosen,true)}
      {value?.origin==="RULE"?" · fra jobbregler":""}{value?.existing?" · finnes på profilen":""}
      {value?.evidence_url&&<> · <a href={value.evidence_url} target="_blank" rel="noopener noreferrer">Kilde for sted</a></>}</p>}
    {value?.unresolved&&<p role="status">Uavklart · {value.unresolved} · Lagret som tekst i utkastet. Du kan gå videre til et annet kort.</p>}
    {research&&place&&suggested&&<>
      <span>Forslag · {"source_digest" in suggested?<CatalogLabel item={suggested}/>:placeLabel(suggested,true)}
        {" · "}<a href={place.source_url} target="_blank" rel="noopener noreferrer">Kilde for sted</a></span>
      <div className="actions">
        <button type="button" className="primary-button" disabled={disabled||needsIdentity}
          onClick={()=>void submit({type:"PROFILE_PLACE",mode:"RESEARCH",place_ordinal:null,expected_place_revision:null,
            research_stamp:research.stamp,option_key:"key" in suggested?suggested.key:suggested.id,
            option_version:"source_digest" in suggested?suggested.source_digest:suggested.revision})}>
          Godkjenn {suggested.name}
        </button>
        <button type="button" className="ghost-button" disabled={disabled} onClick={()=>void select()}>Fortsett uten sted</button>
      </div>
    </>}
    {omitted&&<p role="status">{row.label} er utelatt fra importen.</p>}
    {editing&&offer&&<p className="meta">Foreslått ved godkjenning · {placeLabel(offer,true)}</p>}
    {missing&&!editing&&<p className="meta">{row.label} · Ingen sikker stedskobling. Kildeteksten beholdes.</p>}
    {!confirmed&&!omitted&&!editing&&!value?.unresolved&&row&&options.length===1&&<>
      <span>{"source_digest" in options[0]?<CatalogLabel item={options[0]}/>:placeLabel(options[0],true)}</span>
      {offer&&<span className="meta">Inngår i samlet godkjenning.</span>}
      <button data-review-field={focus} type="button" className="primary-button"
        disabled={disabled||needsIdentity} onClick={()=>void select(options[0])}>
        Godkjenn {options[0].name}{!offer&&options[0].kind==="MUNICIPALITY"?" kommune":""}
      </button>
    </>}
    {!confirmed&&!omitted&&!editing&&!value?.unresolved&&options.length>1&&<>
      <p>Velg hvilken oppføring du mener.</p>
      {options.map((place,i)=><div className="actions" key={"id" in place?place.id:place.key}>
        <button type="button" data-review-field={i===0?focus:undefined}
          className="ghost-button" disabled={disabled||needsIdentity} onClick={()=>void select(place)}>{placeLabel(place,true)}</button>
        {"source_digest" in place&&<CatalogLabel item={place} sourceOnly/>}
      </div>)}
    </>}
    <div className="actions">
      {!editing&&(confirmed||row||value?.problem)&&<button type="button" className="ghost-button"
        data-review-field={missing?focus:undefined} disabled={disabled} onClick={()=>setEditing(true)}>
        {missing||omitted?"Endre sted":"Endre"}
      </button>}
      {(confirmed||row&&!omitted||!row&&value?.problem)&&<button type="button"
        className="ghost-button" disabled={disabled} onClick={()=>void select()}>{row||value?.unresolved?"Fortsett uten sted":"Fjern sted"}</button>}
      {editing&&<button type="button" className="ghost-button" disabled={disabled} onClick={()=>setEditing(false)}>Avbryt</button>}
    </div>
    {(editing||!row&&!confirmed&&!value?.problem)&&
      <ReviewPlaceChoice {...props} disabled={disabled||needsIdentity} relation={row} optional={!row}
        change={cmd=>submit({...cmd,type:"PROFILE_PLACE",place_ordinal:row?.ordinal??null,
          expected_place_revision:row?.revision??null})}/>}
    {value?.existing&&<p className="meta">Eksisterende sted og synlighet beholdes. Endringer i importen gjelder bare utkastet.</p>}
  </div>;
}

export function ImportProfilePlaces(props:Editor){
  const {detail}=props;
  if(detail.place_available===false)return <p>Stedsregisteret er ikke tilgjengelig. Kontroller tilgangen til kontoret.</p>;
  return <div className="import-review-fields">
    {!!detail.linked_places?.length&&<p className="meta">Tilknyttet i CRM · {detail.linked_places.map(item=>placeLabel(item,true)).join(" / ")}</p>}
    {detail.related_places.length?detail.related_places.map(row=>row.excluded?
      <p key={row.ordinal}>{row.label} · Utelatt før analyse</p>:
      <PlaceChoice key={row.ordinal} row={row} {...props}/>):<PlaceChoice {...props}/>}
    <p className="meta">Ny stedstilknytning er privat og endrer ikke primærsted eller Musikkontor.</p>
  </div>;
}

export function ImportPlaceVisibility({detail,change,disabled}:Props){
  if(detail.candidate.type!=="actor"||detail.place_available===false)return null;
  function visibility(value:ImportPlaceDecision,row?:ImportPlaceRelation){
    const item=value.selected;
    if(!item||value.problem||row&&row.status!=="APPROVED")return null;
    return <PublicSwitch key={row?.ordinal??"additional"} label={"Vis sted offentlig · "+placeLabel(item)}
      checked={value.is_public===true} disabled={disabled||value.existing}
      hint={value.existing?"Endre synligheten for et eksisterende sted på aktørkortet.":undefined}
      onChange={is_public=>void change({...placeCommand(row,item),is_public})}/>;
  }
  return <>{detail.related_places.map(row=>visibility(row,row))}
    {detail.additional_place&&visibility(detail.additional_place)}</>;
}

export function ImportPlaceRule({tenantId,state,disabled,onChange}:{
  tenantId:number;state:ImportV2State;disabled:boolean;onChange:(value:unknown)=>Promise<boolean>;
}){
  const scope=state.summary.missing_place_scope;
  const key=state.payload.selection.selection_key;
  const rule=state.payload.rules.find(r=>r.selection_key===key&&r.field==="missing_place");
  const active=rule?.value as PlaceRecord|undefined;
  const [query,setQuery]=useState("");
  const [results,setResults]=useState<PlaceRecord[]>([]);
  const [selected,setSelected]=useState<PlaceRecord>();
  const [message,setMessage]=useState("");
  const request=useRef(0);
  useEffect(()=>{
    request.current++;
    setSelected(undefined);setResults([]);setQuery("");setMessage("");
    return ()=>{request.current++;};
  },[key,tenantId,state.id,active?.id]);
  if(!scope||!scope.total)return null;
  async function search(){
    const seq=++request.current;
    setResults([]);setSelected(undefined);setMessage("Søker …");
    try{
      const result=await searchPlaces(tenantId,query.trim(),"");
      if(seq!==request.current)return;
      setResults(result.places);
      setMessage(result.places.length?"":"Ingen aktive treff. Du kan legge til et sted på profilen under gjennomgang.");
    }catch{if(seq===request.current)setMessage("Kontroller tilgangen til stedsregisteret og prøv igjen.");}
  }
  return <div className="import-review-fields">
    <strong>Fyll bare manglende sted</strong>
    <span>{scope.missing} av {scope.total} profiler i utvalget mangler sted. {scope.sourced} har sted i kilden. {scope.already_set} har et annet massevalg. {scope.excluded} er utelatt.</span>
    <p className="meta">Gjelder nye profiler. Eksisterende CRM-profiler og steder beholdes. Ingen endring av offentlig visning, primærsted eller Musikkontor.</p>
    {active&&<>
      <span role="status">{placeLabel(active)} · {rule?.target_keys.length} i utvalget</span>
      <button type="button" className="ghost-button" disabled={disabled} onClick={()=>void onChange("")}>Fjern stedsvalget</button>
    </>}
    {scope.missing>0&&<>
      <Field label="Legg til sted"><input value={query} maxLength={100} disabled={disabled}
        onChange={e=>{request.current++;setQuery(e.target.value);setSelected(undefined);setResults([]);setMessage("");}}
        onKeyDown={e=>{if(e.key==="Enter"&&query.trim()){e.preventDefault();void search();}}}/></Field>
      <button type="button" className="ghost-button" disabled={disabled||!query.trim()} onClick={()=>void search()}>Søk etter steder</button>
      {message&&<p role="status">{message}</p>}
      {results.map(place=><button key={place.id} type="button" className="ghost-button" disabled={disabled}
        aria-pressed={selected?.id===place.id} onClick={()=>setSelected(place)}>{placeLabel(place)}</button>)}
      {selected&&<button type="button" className="primary-button" disabled={disabled||!selected.revision}
        onClick={async()=>{if(await onChange({place_id:selected.id,place_revision:selected.revision}))setSelected(undefined);}}>
        Bekreft {selected.name} for {scope.missing} {scope.missing===1?"profil":"profiler"}
      </button>}
    </>}
  </div>;
}
