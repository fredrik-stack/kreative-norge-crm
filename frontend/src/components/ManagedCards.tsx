import { useEffect, useState } from "react";
import { createPortal } from "react-dom";
import { Link, useLocation } from "react-router-dom";
import { getManagedProfiles, type ManagedProfileRow, type ManagedCardRelation } from "../api";
import type { EditorialEntity } from "../editorialTagForms";
import { useCardNavigation } from "../hooks/useCardNavigation";
import { useReadDialog } from "../hooks/useReadDialog";
import { CardText } from "./OrganizationOverviewModal";
import { ContactChannels } from "./ContactChannels";
import {PhoneLink} from "./PhoneLink";
import { ProfileThumbnail } from "./ProfileThumbnail";
import { OverviewTags } from "./OverviewTags";
import "../managedCards.css";

type Open = ReturnType<typeof useCardNavigation>["openCard"];

function role(edge: ManagedCardRelation) {
  return [edge.title, edge.role, edge.status === "INACTIVE" ? "Inaktiv" : null].filter(Boolean).join(" · ");
}

function visible(edge: ManagedCardRelation) {
  return edge.actor_published && edge.status === "ACTIVE" && edge.publish_person;
}

export function AssignedChannels({ person, edge }: { person: ManagedProfileRow; edge: ManagedCardRelation }) {
  if (!person.contacts) return null;
  const preferred = edge.preferred_email_ids ?? [];
  return <ContactChannels showVisibility channels={person.contacts.map(channel => ({
    preference: channel.type === "EMAIL" ? preferred.indexOf(channel.id) : -1,
    ...channel, is_public: visible(edge) && edge.public_contact_ids.includes(channel.id),
  }))}/>;
}

function Relations({ person, openCard }: { person: ManagedProfileRow; openCard: Open }) {
  return person.relations?.map(edge => <div key={edge.organization_id} className="assigned-edge">
    <button className="table-link" type="button" data-card={`openOrg-${edge.organization_id}`}
      onClick={() => openCard("openOrg", edge.organization_id)}>{edge.organization_name}</button>
    {role(edge) && <span>{role(edge)}</span>}
    <span className="meta">{visible(edge) ? "Vises på aktørsiden" : "Kun intern"}</span>
  </div>);
}

function AllTags({ row }: { row: ManagedProfileRow }) {
  return <div className="meta-row">
    {row.categories?.map(t => <span key={`c-${t.id}`} className="mini-pill category">{t.name.toLocaleUpperCase("nb")}</span>)}
    {row.subcategories?.map(t => <span key={`s-${t.id}`} className="mini-pill subcategory">{t.name}</span>)}
    {row.tags.map(t => <span key={`t-${t.id}`} className="mini-pill tag">{t.name}</span>)}
    {row.internal_tags.map(t => <span key={`i-${t.id}`} className="mini-pill internal-tag">{t.name}</span>)}
  </div>;
}

function ActorContacts({ id, people, openCard }: { id: number; people: ManagedProfileRow[]; openCard: Open }) {
  const contacts = people.flatMap(person => {
    const edge = person.relations?.find(item => item.organization_id === id && item.status === "ACTIVE");
    if (!edge) return [];
    return [<div key={person.id} className="editor-contact-card">
      <button className="table-link person-name" type="button" data-card={`openPerson-${person.id}`}
        onClick={() => openCard("openPerson", person.id)}>{person.full_name}</button>
      <span className="meta">{[role(edge), visible(edge) ? null : "Kun intern"].filter(Boolean).join(" · ")}</span>
      <AssignedChannels person={person} edge={edge}/>
    </div>];
  });
  return <section className="editor-detail-section">
    <h4>Kontaktpersoner</h4>
    {contacts.length ? <div className="editor-contact-list">{contacts}</div> : <p className="meta">Ingen aktive kontaktpersoner i dette kontoret.</p>}
  </section>;
}

function Dialog({ row, actor, people, busy, failed, canWrite, close, openCard }: {
  row?: ManagedProfileRow; actor: boolean; people?: ManagedProfileRow[];
  busy: boolean; failed: boolean; canWrite: boolean; close: () => void; openCard: Open;
}) {
  const ref = useReadDialog(close);
  const name = row?.name ?? row?.full_name ?? (actor ? "Aktørkort" : "Personkort");
  const links = row ? linkFields.flatMap(([key,label])=>{
    const href=row[key];
    return href && /^https?:\/\//i.test(href) ? [{href,label}] : [];
  }) : [];
  return createPortal(<div className="modal-backdrop" onClick={close}>
    <div className="detail-modal assigned-dialog" ref={ref} tabIndex={-1} role="dialog" aria-label={name}
      aria-modal="true" onClick={event => event.stopPropagation()}>
      <div className="sidebar-header modal-header">
        <div><p className="eyebrow small">{actor ? "Aktørkort" : "Personkort"}</p><h2>{name}</h2></div>
        <button className="ghost-button close-card" type="button" aria-label="Lukk kort" onClick={close}>×</button>
      </div>
      {busy ? <p role="status">Henter kort …</p> : failed || !row ? <p role="alert">Kortet er ikke tilgjengelig i dette kontoret.</p> :
        <div className="editor-card modal-card modal-shell">
          <ProfileThumbnail name={name} kind={row.image?.kind} url={row.image?.square.url} className="modal-thumb"/>
          <div className="editor-card-body">
            <div className="editor-card-head">
              <span className="meta">{row.place_names?.join(" · ")||row.place_text}</span>
              {actor && <span className={`save-pill ${row.is_published ? "saved" : "idle"}`}>{row.is_published ? "Publisert" : "Kun intern"}</span>}
            </div>
            <AllTags row={row}/>
            <div className="actor-text-fields">
              {actor && <CardText label="Beskrivelse" value={row.description ?? null}/>}
              <CardText label="Internt notat" value={row.note}/>
            </div>
            {actor ? <>
              <div className="editor-detail-grid">
                <div><span className="meta">E-post</span>{row.email?<a href={"mailto:"+row.email}>{row.email}</a>:"—"}</div>
                <div><span className="meta">Telefon · {row.publish_phone?"Offentlig":"Intern"}</span>
                  <PhoneLink value={row.phone} dialUri={row.phone_dial_uri} countryCallingCodeHint={row.phone_country_calling_code_hint}/></div>
                <div><span className="meta">Org.nr</span><strong>{row.org_number || "—"}</strong></div>
              </div>
              {links.length>0 && <div className="editor-detail-section"><h4>Lenker</h4>
                <div className="editor-link-list">{links.map(({href,label})=><a key={label} href={href} rel="noreferrer" target="_blank">{label}</a>)}</div>
              </div>}
              {people && <ActorContacts id={row.id} people={people} openCard={openCard}/>}
            </> : <>
              {row.contacts && <ContactChannels channels={row.contacts}/>}
              <Relations person={row} openCard={openCard}/>
            </>}
            <div className="actions modal-footer">
              <button className="ghost-button compact-button" type="button" onClick={close}>Lukk</button>
              {canWrite && <Link className="primary-button compact-button" to={`/${actor ? "organizations" : "people"}/${row.id}`}>Rediger</Link>}
            </div>
          </div>
        </div>}
    </div>
  </div>, document.body);
}

export const linkFields = [
  ["website_url","Nettside"],["facebook_url","Facebook"],["instagram_url","Instagram"],
  ["tiktok_url","TikTok"],["linkedin_url","LinkedIn"],["youtube_url","YouTube"],
] as const;

function PeopleResults({rows,openCard}:{rows:ManagedProfileRow[];openCard:Open}) {
  return <div className="overview-table-wrap person-results">
    <table className="overview-table">
      <caption className="sr-only">Personer som matcher søk og filtre</caption>
      <thead><tr><th>Navn og tittel</th><th>Aktører</th><th>Kontakt</th><th>Sted</th><th>Kategorier og tags</th></tr></thead>
      <tbody>{rows.map(person=><tr key={person.id}>
        <td data-label="Navn og tittel"><button type="button" className="table-link person-name"
          onClick={()=>openCard("openPerson",person.id)}>{person.full_name}</button></td>
        <td data-label="Aktører">{person.relations?.length ? <div className="table-linked-items">
          {person.relations.map(edge=><div key={edge.id}>
            <button className="table-link secondary" type="button" data-card={`openOrg-${edge.organization_id}`}
              onClick={()=>openCard("openOrg",edge.organization_id)}>{edge.organization_name}</button>
            <span className="result-secondary">{[edge.title,edge.role].filter(Boolean).join(" · ")}</span>
          </div>)}
        </div>:<span className="meta">Ingen aktørtilknytning</span>}</td>
        <td data-label="Kontakt"><div className="result-contact"><ContactChannels channels={person.contacts??[]}/></div></td>
        <td data-label="Sted">{person.place_text||"—"}</td>
        <td data-label="Kategorier og tags"><div className="result-taxonomy"><AllTags row={person}/></div></td>
      </tr>)}</tbody>
    </table>
  </div>;
}

export function ManagedCards({ rows, visibleRows, tenantId, entity, canWrite, contactJourney, ready, constrained }: {
  rows: ManagedProfileRow[]; visibleRows: ManagedProfileRow[]; tenantId: number;
  entity: EditorialEntity; canWrite: boolean; contactJourney: boolean; ready: boolean; constrained:boolean;
}) {
  const actorList = entity === "organization";
  const path = actorList ? "/organizations" : "/people";
  const location = useLocation();
  const params = new URLSearchParams(location.search);
  const kind = params.has("openPerson") ? "openPerson" : "openOrg";
  const requested = Number(params.get(kind));
  const actor = kind === "openOrg";
  const needOther = Boolean(requested && (actor !== actorList || (actor && contactJourney)));
  const [other, setOther] = useState<{key: string; rows?: ManagedProfileRow[]}>();
  const key = location.key;
  const current = other?.key === key ? other : undefined;
  const { openCard, closeCard, inScope } = useCardNavigation(path, tenantId, ready && (!needOther || !!current));
  const id = inScope ? requested : 0;
  useEffect(() => {
    if (!needOther || !inScope) return;
    let active = true;
    getManagedProfiles(tenantId, actorList ? "person" : "organization").then(data => {
      if (active) setOther({ key, rows: data });
    }).catch(() => { if (active) setOther({ key }); });
    return () => { active = false; };
  }, [tenantId, actorList, needOther, inScope, key]);
  const record = (actor === actorList ? rows : current?.rows)?.find(r => r.id === id);
  return <>
    {!ready ? <p role="status">Henter profiler …</p> : !actorList && !constrained ?
      <div className="search-entry"><span className="search-entry-icon" aria-hidden="true">⌕</span><h3>Finn en person</h3>
        <p>Søk etter navn, kontaktinfo, aktør eller sted, eller velg et filter ovenfor.</p></div>
      : !visibleRows.length ? <div role="status" className="empty-state">Ingen treff i dette kontoret.</div>
      : !actorList ? <PeopleResults rows={visibleRows} openCard={openCard}/> :
      <div className="editor-card-grid">{visibleRows.map(row => {
        const name = row.name ?? "";
        const open = () => openCard("openOrg",row.id);
        return <article className="editor-card public-like" key={row.id} onClick={event=>{
          event.currentTarget.querySelector("button")?.focus({preventScroll:true});
          open();
        }}>
          <ProfileThumbnail url={row.image?.square.url} kind={row.image?.kind} name={name}/>
          <div className="editor-card-body">
            <div className="editor-card-head">
              <h3><button type="button" className="card-name">{name}</button></h3>
              <span className="meta">{row.place_text || "Ingen kommune"}</span>
            </div>
            <div className="meta-row">
              <OverviewTags name={name} tags={row.categories ?? []} kind="category"/>
              <OverviewTags name={name} tags={row.subcategories ?? []} kind="subcategory"/>
            </div>
            <div className="actor-tag-types">
              <OverviewTags name={name} tags={row.tags}/>
              <OverviewTags name={name} tags={row.internal_tags} kind="internal-tag"/>
            </div>
          </div>
        </article>;
      })}</div>}
    {id > 0 && <Dialog key={key} row={record} actor={actor} openCard={openCard} close={() => closeCard(kind)}
      canWrite={canWrite} people={contactJourney ? (actorList ? current?.rows : rows) : undefined}
      busy={!ready || (needOther && !current)} failed={needOther && !!current && !current.rows}/>}
  </>;
}
