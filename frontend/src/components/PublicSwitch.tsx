import {useId} from "react";
import "./PublicSwitch.css";

export function PublicSwitch({label, checked, onChange, disabled, hint}: {
  label:string; checked:boolean; onChange:(next:boolean)=>void; disabled?:boolean; hint?:string;
}) {
  const id = useId();
  return <label className="public-switch">
    <span><strong id={id}>{label}</strong>{hint && <small id={id+"-hint"}>{hint}</small>}</span>
    <input role="switch" type="checkbox" aria-labelledby={id} aria-describedby={hint ? id+"-hint" : undefined}
      checked={checked} disabled={disabled} onChange={event=>onChange(event.currentTarget.checked)}/>
  </label>;
}
