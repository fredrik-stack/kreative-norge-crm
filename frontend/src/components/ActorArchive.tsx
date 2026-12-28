import "../archive.css";
import {useEffect, useRef, useState} from "react";
import {createPortal} from "react-dom";
import {
  ApiError, applyArchiveAction, getArchive, getArchiveImpact,
  type ArchiveAction, type ArchiveImpact,
} from "../api";
import {useReadDialog} from "../hooks/useReadDialog";

type Props = {
  tenantId: number;
  actorId: number;
  disabled?: boolean;
  restore?: boolean;
  onDone: (id: number) => Promise<void> | void;
};

const labels = {archive:"Arkiver for mitt musikkontor", restore:"Gjenopprett aktør", delete:"Slett aktør"};

function ImpactDialog({tenantId, actorId, restore, onDone, onClose}: Props & {onClose:()=>void}) {
  const [impact,setImpact] = useState<ArchiveImpact|null>(null);
  const [busy,setBusy] = useState(false);
  const [message,setMessage] = useState("");
  const [action,setAction] = useState<ArchiveAction>(restore?"restore":"archive");
  const alive = useRef(true);
  const dialog = useReadDialog(() => {if (!busy) onClose();});
  useEffect(() => {
    alive.current = true;
    let active = true;
    getArchiveImpact(tenantId,actorId).then(value => {
      if (!active) return;
      if (value.id !== actorId || value.archived !== Boolean(restore)) {
        setMessage("Arkivstatus er endret. Last inn siden på nytt.");
      } else setImpact(value);
    }).catch(() => {if (active) setMessage("Kunne ikke kontrollere aktøren. Kontroller tilgangen din.");});
    return () => {active=false; alive.current=false;};
  }, [tenantId,actorId,restore]);

  async function apply() {
    if (!impact || busy || message) return;
    setBusy(true);
    let confirmed = false;
    try {
      const receipt = await applyArchiveAction(tenantId,impact,action);
      if (action === "delete" ? !receipt.deleted : receipt.archived !== (action==="archive")) throw new Error();
      confirmed = true;
      if (alive.current) await onDone(actorId);
      if (alive.current) onClose();
    } catch (error) {
      setMessage(confirmed ? "Endringen er lagret. Last inn siden på nytt for å oppdatere oversikten."
        : error instanceof ApiError && error.status===409 ? "Grunnlaget er endret. Lukk og kontroller aktøren på nytt."
        : "Endringen er ikke bekreftet. Kontroller arkivet før du prøver igjen.");
    } finally { if (alive.current) setBusy(false); }
  }

  return createPortal(<div className="modal-backdrop">
    <div role="dialog" aria-modal="true" aria-labelledby="archive-title" className="detail-modal archive-dialog" ref={dialog} tabIndex={-1}>
      <h2 id="archive-title">{impact?.name ?? "Kontroller aktøren"}</h2>
      {message ? <p role="alert">{message}</p> : !impact ? <p role="status">Kontrollerer tilknytninger og historikk…</p> : <>
        {impact.can_delete && !restore && <fieldset>
          <legend>Hva vil du gjøre?</legend>
          {(["archive","delete"] as const).map(value => <label className="inline-check" key={value}>
            <input type="radio" name="actor-action" value={value} checked={action===value}
              disabled={busy} onChange={()=>setAction(value)} /> {labels[value]}
          </label>)}
        </fieldset>}
        {!impact.can_delete && !restore && <p>
          {impact.protected_assignment ? "Aktøren har en vernet kontortilknytning. " : ""}
          {impact.protected_release ? "Bildeutgivelser må bevares i historikken. " : ""}
          Du kan arkivere aktøren og gjenopprette den senere.
        </p>}
        {action==="delete" ? <p>Dette sletter aktøren og {impact.contacts} personkoblinger permanent.
          Personene og kontaktverdiene beholdes. Aktøren forsvinner også fra offentlige sider. Sletting kan ikke angres.</p>
        : <>
          <p>{restore ? "Aktøren vises igjen hos ditt musikkontor." :
            "Aktøren fjernes fra arbeidslisten, søket og importforslag hos ditt musikkontor."}</p>
          <p>Personene blir værende i Personer. Alle kontaktverdier, titler og {impact.contacts} koblinger bevares.</p>
          <p>{impact.other_active ? "Andre musikkontorer beholder sin tilknytning. Offentlig visning er uendret." :
            restore ? "Aktøren publiseres ikke automatisk." :
            impact.published ? "Dette er siste synlige tilknytning. Aktøren avpubliseres og det offentlige bildet stanses." :
            "Aktøren forblir upublisert."}</p>
          <p>Bildeansvar, bildehistorikk og eventuelle sperrer beholdes. Handlingen loggføres.</p>
        </>}
      </>}
      <div className="actions">
        <button type="button" className="ghost-button" disabled={busy} onClick={onClose}>Lukk</button>
        {impact && !message && <button type="button" disabled={busy} className={action==="delete"?"link-delete":"primary-button"}
          onClick={()=>void apply()}>{busy ? "Lagrer…" : labels[action]}</button>}
      </div>
    </div>
  </div>,document.body);
}

export function ArchiveActionButton(props: Props) {
  const [open,setOpen] = useState(false);
  return <>
    <button type="button" className={props.restore?"ghost-button":"link-delete"} disabled={props.disabled}
      onClick={()=>setOpen(true)}>{props.restore?"Gjenopprett":"Fjern aktør"}</button>
    {open && <ImpactDialog {...props} onClose={()=>setOpen(false)}/>}
  </>;
}

export function ActorArchive({tenantId,onRestored}:{tenantId:number;onRestored:()=>Promise<void>}) {
  const [query,setQuery]=useState("");
  const [rows,setRows] = useState<{id:number;name:string}[]|null>(null);
  const [error,setError] = useState(false);
  const load = async () => {
    setRows(null); setError(false);
    try { setRows(await getArchive(tenantId)); } catch { setError(true); }
  };
  return <details className="archive-list" onToggle={event=>{if(event.currentTarget.open) void load();}}>
    <summary>Arkiverte aktører</summary>
    {error ? <p role="alert">Arkivet kunne ikke hentes. Kontroller tilgangen din.</p>
      : !rows ? <p>Henter arkivet…</p> : !rows.length ? <p>Arkivet er tomt.</p>
      : <><input type="search" className="search-input" aria-label="Søk i arkivet" placeholder="Søk i arkivet" value={query} onChange={e=>setQuery(e.target.value)}/>
        <ul>{rows.filter(row=>row.name.toLocaleLowerCase("nb").includes(query.trim().toLocaleLowerCase("nb"))).map(row=><li key={row.id}>{row.name}
        <ArchiveActionButton tenantId={tenantId} actorId={row.id} restore onDone={async()=>{await onRestored();}}/>
      </li>)}</ul></>}
  </details>;
}
