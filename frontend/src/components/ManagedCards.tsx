import { useEffect, useState } from "react";
import { createPortal } from "react-dom";
import { Link, useLocation } from "react-router-dom";
import { getManagedProfiles, type ManagedProfileRow, type ManagedCardRelation } from "../api";
import type { EditorialEntity } from "../editorialTagForms";
import { useCardNavigation } from "../hooks/useCardNavigation";
import { useReadDialog } from "../hooks/useReadDialog";
import { CardText } from "./OrganizationOverviewModal";
import { ContactChannels } from "./ContactChannels";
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
  return <ContactChannels showVisibility channels={person.contacts.map(channel => ({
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
    {row.categories?.map(t => <span key={`c-${t.id}`} className="mini-pill category">{t.name}</span>)}
    {row.subcategories?.map(t => <span key={`s-${t.id}`} className="mini-pill subcategory">{t.name}</span>)}
    {row.tags.map(t => <span key={`t-${t.id}`} className="mini-pill tag">{t.name}</span>)}
    {row.internal_tags.map(t => <span key={`i-${t.id}`} className="mini-pill internal-tag">{t.name} · intern</span>)}
  </div>;
}

function ActorContacts({ id, people, openCard }: { id: number; people: ManagedProfileRow[]; openCard: Open }) {
  const contacts = people.flatMap(person => {
    const edge = person.relations?.find(item => item.organization_id === id && item.status === "ACTIVE");
    if (!edge) return [];
    return [<div key={person.id} className="editor-contact-card">
      <button className="table-link person-name" type="button" data-card={`openPerson-${person.id}`}
        onClick={() => openCard("openPerson", person.id)}>{person.full_name}</button>
      <span className="meta">{[role(edge), visible(edge) ? "Vises på aktørsiden" : "Kun intern"].filter(Boolean).join(" · ")}</span>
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
  return createPortal(<div className="modal-backdrop" onClick={close}>
    <div className="detail-modal assigned-dialog" ref={ref} tabIndex={-1} role="dialog" aria-label={name}
      aria-modal="true" onClick={event => event.stopPropagation()}>
      <div className="sidebar-header modal-header">
        <div><p className="eyebrow small">{actor ? "Aktørkort" : "Personkort"}</p><h2>{name}</h2></div>
        <button className="ghost-button close-card" type="button" aria-label="Lukk" onClick={close}>×</button>
      </div>
      {busy ? <p role="status">Henter kort …</p> : failed || !row ? <p role="alert">Kortet er ikke tilgjengelig i dette kontoret.</p> :
        <div className="editor-card modal-card modal-shell">
          <ProfileThumbnail name={name} kind={row.image?.kind} url={row.image?.square.url} className="modal-thumb"/>
          <div className="editor-card-body">
            <div className="editor-card-head">
              <span className="meta">{row.place_text}</span>
              {actor && <span className={`save-pill ${row.is_published ? "saved" : "idle"}`}>{row.is_published ? "Publisert" : "Kun intern"}</span>}
            </div>
            <AllTags row={row}/>
            <div className="actor-text-fields">
              {actor && <CardText label="Beskrivelse" value={row.description ?? null}/>}
              <CardText label="Internt notat" value={row.note}/>
            </div>
            {actor ? <>
              <div className="editor-detail-grid">
                {row.org_number && <div><span className="meta">Org.nr</span><strong>{row.org_number}</strong></div>}
                {row.email && <div><span className="meta">E-post</span><a href={"mailto:"+row.email}>{row.email}</a></div>}
                {row.website_url && /^https?:\/\//i.test(row.website_url) &&
                  <a href={row.website_url} rel="noreferrer" target="_blank">Nettside</a>}
              </div>
              {people && <ActorContacts id={row.id} people={people} openCard={openCard}/>}
            </> : <>
              {row.contacts && <ContactChannels channels={row.contacts}/>}
              <Relations person={row} openCard={openCard}/>
            </>}
            <div className="actions modal-footer">
              <button className="ghost-button compact-button" type="button" onClick={close}>Tilbake</button>
              {canWrite && <Link className="primary-button compact-button" to={`/${actor ? "organizations" : "people"}/${row.id}`}>Rediger</Link>}
            </div>
          </div>
        </div>}
    </div>
  </div>, document.body);
}

export function ManagedCards({ rows, visibleRows, tenantId, entity, canWrite, contactJourney, ready }: {
  rows: ManagedProfileRow[]; visibleRows: ManagedProfileRow[]; tenantId: number;
  entity: EditorialEntity; canWrite: boolean; contactJourney: boolean; ready: boolean;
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
    <div className="editor-card-grid assigned-grid">{visibleRows.map(row => {
      const name = row.name ?? row.full_name ?? "";
      const open = () => openCard(actorList ? "openOrg" : "openPerson", row.id);
      return <article className="editor-card public-like" key={row.id}>
        <button type="button" className="assigned-thumbnail" onClick={open} aria-label={`Vis kort for ${name}`}>
          <ProfileThumbnail url={row.image?.square.url} kind={row.image?.kind} name={name}/>
          <span>Vis kort</span>
        </button>
        <div className="editor-card-body">
          <h3><Link to={`${path}/${row.id}`}>{name}</Link></h3>
          {row.place_text && <span className="meta">{row.place_text}</span>}
          <div className="meta-row">
            <OverviewTags name={name} tags={row.categories ?? []} kind="category" onOpen={open}/>
            <OverviewTags name={name} tags={row.subcategories ?? []} kind="subcategory" onOpen={open}/>
          </div>
          <div className="actor-tag-types">
            <OverviewTags name={name} tags={row.tags} onOpen={open}/>
            <OverviewTags name={name} tags={row.internal_tags} onOpen={open} kind="internal-tag"/>
          </div>
        </div>
        {!actorList && (row.contacts || row.relations) && <div className="assigned-person">
          {row.contacts && <ContactChannels channels={row.contacts}/>}
          <Relations person={row} openCard={openCard}/>
        </div>}
      </article>;
    })}</div>
    {ready && !visibleRows.length && <p role="status">Ingen treff i dette kontoret.</p>}
    {id > 0 && <Dialog key={key} row={record} actor={actor} openCard={openCard} close={() => closeCard(kind)}
      canWrite={canWrite} people={contactJourney ? (actorList ? current?.rows : rows) : undefined}
      busy={!ready || (needOther && !current)} failed={needOther && !!current && !current.rows}/>}
  </>;
}
