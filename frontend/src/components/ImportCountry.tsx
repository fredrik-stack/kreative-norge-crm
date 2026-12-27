import {useId, useState} from "react";
import type {ImportV2Context} from "../api";

const priority = ["NO","SE","DK","FI","DE","GB"];
const names = new Intl.DisplayNames(["nb"], {type:"region"});
const fold = (s:string) => s.toLocaleLowerCase("nb").trim();

export function ImportCountry({label, context, value, disabled, onChange, review}:{
  label:string; context:ImportV2Context; value:string; disabled?:boolean;
  onChange:(region:string)=>void; review?:boolean;
}) {
  const [search,setSearch] = useState(false);
  const [query,setQuery] = useState("");
  const id = useId();
  const list = context.countries ?? [];
  const first = priority.filter(code=>list.includes(code));
  const regions = [...first,
    ...list.filter(code=>!priority.includes(code)).sort((a,b)=>names.of(a)!.localeCompare(names.of(b)!,"nb"))];
  const options = regions.map(code=>{
    const dial = context.calling_codes?.[code];
    const title = names.of(code) ?? code;
    return {code,title:dial ? title+" (+"+dial+")" : title};
  });
  const term=fold(query);
  const matches = options.filter(item=>fold(item.title).includes(term)||fold(item.code)===term);
  return <div className="field">
    <label className="field-label" htmlFor={id}>{label}</label>
    {search && <input type="search" aria-label="Søk etter land, landskode eller regionkode"
      placeholder="Nederland, +31 eller NL" autoFocus value={query} disabled={disabled}
      onKeyDown={e=>{
        if(e.key==="Escape"){e.preventDefault();e.stopPropagation();setSearch(false);setQuery("");document.getElementById(id)?.focus();}
        if(e.key==="Enter"){e.preventDefault();document.getElementById(id)?.focus();}
      }} onChange={e=>setQuery(e.target.value)}/>}
    <select id={id} data-review-field={review?"phone_country":undefined} disabled={disabled} value={value}
      onChange={event=>{
        const next=event.target.value;
        if(next==="search"){setSearch(true);return;}
        setQuery("");setSearch(false);onChange(next);
      }}>
      <option value="">Velg land</option>
      {!search && options.slice(0,first.length).map(({code,title})=>
        <option key={code} value={code}>{title}</option>)}
      {!search && <option value="search">Søk blant alle land …</option>}
      {value && !matches.some(o=>o.code===value) &&
        <option disabled value={value}>{options.find(o=>o.code===value)?.title??value}</option>}
      {matches.filter(o=>search||!priority.includes(o.code)).map(({code,title})=>
        <option key={code} value={code}>{title}</option>)}
    </select>
    {search && <span role="status" className="meta">{matches.length?matches.length+" treff":"Ingen land funnet"}</span>}
    {!review && label.startsWith("Land for") && <span className="meta">For numre uten landskode. Kan avklares senere.</span>}
  </div>;
}
