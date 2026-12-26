import { useLayoutEffect, useRef, useState } from "react";
import { createPortal } from "react-dom";
import { relationText } from "../relationTitles";
import { useReadDialog } from "../hooks/useReadDialog";
import { useEditor } from "../context/EditorContext";
import { ContactChannels } from "./ContactChannels";
import { PhoneLink } from "./PhoneLink";
import { ProfileThumbnail } from "./ProfileThumbnail";

export function CardText({ label, value }: { label: string; value: string | null }) {
  const content = useRef<HTMLParagraphElement>(null);
  const [more, setMore] = useState(false);
  const [expanded, setExpanded] = useState(false);
  useLayoutEffect(() => {
    const field = content.current;
    if (!field || expanded) return;
    const measure = () => setMore(field.scrollHeight > field.clientHeight + 1);
    measure();
    if (typeof ResizeObserver === "undefined") return;
    const observer = new ResizeObserver(measure);
    observer.observe(field);
    return () => observer.disconnect();
  }, [expanded, value]);
  if (!value?.trim()) return null;
  return <section>
    <h4>{label}</h4>
    <p ref={content} className={expanded ? "" : "folded"}>{value}</p>
    {more && <button type="button" className="table-link" aria-expanded={expanded}
      onClick={() => setExpanded(current => !current)}>{expanded ? "Vis mindre" : "Vis mer"}</button>}
  </section>;
}

export function OrganizationOverviewModal(props: {
  organization: ReturnType<typeof useEditor>["organizations"][number];
  onClose: () => void;
  onEdit: (() => void) | null;
  onOpenPerson: (id: number) => void;
}) {
  const { organization, onClose, onEdit, onOpenPerson } = props;
  const editor = useEditor();
  const externalLinks = getOrganizationLinkRows(organization);
  const active = editor.organizationPeople.filter(link => link.organization === organization.id && link.status === "ACTIVE");
  const contacts = active.map(edge => {
    const person = editor.personsById.get(edge.person);
    const nested = organization.active_people?.find(link => link.id === edge.id);
    return {id:edge.id, person, nested:nested?.person, title:relationText(edge, person?.title)};
  });
  // An older response can contain nested contacts without a separate link row.
  for (const link of organization.active_people ?? []) {
    if (editor.organizationPeople.some(edge => edge.id === link.id)) continue;
    const person = link.person && editor.personsById.get(link.person.id);
    contacts.push({id:link.id, person, nested:link.person, title:relationText(link, link.person?.title)});
  }
  const dialogRef = useReadDialog(onClose);
  const modal = (
    <div className="modal-backdrop" role="presentation" onClick={onClose}>
      <div ref={dialogRef} className="detail-modal" role="dialog" aria-modal="true" aria-label={organization.name} tabIndex={-1} onClick={(event) => event.stopPropagation()}>
        <div className="sidebar-header modal-header">
          <div>
            <p className="eyebrow small">Aktørkort</p>
            <h2>{organization.name}</h2>
          </div>
          <button type="button" className="ghost-button close-card" aria-label="Lukk" onClick={onClose}>
            <span aria-hidden="true">×</span>
          </button>
        </div>
        <div className="editor-card modal-card modal-shell">
          <ProfileThumbnail url={organization.preview_image_url} kind={organization.preview_image_kind} name={organization.name} className="modal-thumb" />
          <div className="editor-card-body">
            <div className="editor-card-head">
              <div>

                <span className="meta">{organization.municipalities || "Ingen kommune"}</span>
              </div>
              <span className={`save-pill ${organization.is_published ? "saved" : "idle"}`}>
                {organization.is_published ? "Publisert" : "Kun intern"}
              </span>
            </div>
            <div className="meta-row">
              {organization.categories.map((category) => (
                <span key={category.id} className="mini-pill category">{category.name.toUpperCase()}</span>
              ))}
              {organization.subcategories.map((subcategory) => (
                <span key={subcategory.id} className="mini-pill subcategory">{subcategory.name}</span>
              ))}
              {organization.tags.map((tag) => (
                <span key={tag.id} className="mini-pill tag">{tag.name}</span>
              ))}
              {(organization.internal_tags ?? []).map(tag => <span key={`internal:${tag.id}`} className="mini-pill internal-tag">{tag.name}</span>)}
            </div>
            <div className="actor-text-fields">
              <CardText label="Beskrivelse" value={organization.description} />
              <CardText label="Internt notat" value={organization.note} />
            </div>
            <div className="editor-detail-grid">
              <div>
                <span className="meta">E-post</span>
                {organization.email ? <a href={`mailto:${organization.email}`}>{organization.email}</a> : <strong>—</strong>}
              </div>
              <div>
                <span className="meta">Telefon · {organization.publish_phone ? "Offentlig" : "Kun intern"}</span>
                <PhoneLink
                  value={organization.phone}
                  dialUri={organization.phone_dial_uri}
                  countryCallingCodeHint={organization.phone_country_calling_code_hint}
                  empty={<strong>—</strong>}
                />
              </div>
              <div>
                <span className="meta">Org.nr</span>
                <strong>{organization.org_number || "—"}</strong>
              </div>
            </div>
            {externalLinks.length > 0 ? (
              <div className="editor-detail-section">
                <h4>Lenker</h4>
                <div className="editor-link-list">
                  {externalLinks.map((link) => (
                    <a key={`${organization.id}-${link.label}`} href={link.href} target="_blank" rel="noreferrer">
                      {link.label}
                    </a>
                  ))}
                </div>
              </div>
            ) : null}
            <div className="editor-detail-section">
              <h4>Kontaktpersoner</h4>
              {contacts.length > 0 ? (
                <div className="editor-contact-list">
                  {contacts.map((link) => {
                    return (
                      <div key={link.id} className="editor-contact-card">
                        {link.person && editor.persons.some(person => person.id === link.person?.id)
                          ? <button type="button" className="table-link person-name" data-card={`openPerson-${link.person.id}`} onClick={() => onOpenPerson(link.person!.id)}>{link.person.full_name}</button>
                          : <strong>{link.nested?.full_name || "Ukjent person"}</strong>}
                        <span className="meta">
                          {[link.title, link.person?.municipality || link.nested?.municipality].filter(Boolean).join(" · ") || "Ingen kommune"}
                        </span>
                        <ContactChannels person={link.person} nested={link.nested} showVisibility />
                      </div>
                    );
                  })}
                </div>
              ) : (
                <div className="empty-state compact">Ingen kontaktpersoner knyttet til aktøren.</div>
              )}
            </div>
            <div className="actions modal-footer">
              <button type="button" className="ghost-button compact-button" onClick={onClose}>
                Lukk
              </button>
              {onEdit ? (
                <button type="button" className="primary-button compact-button" onClick={onEdit}>
                  Rediger
                </button>
              ) : null}
            </div>
          </div>
        </div>
      </div>
    </div>
  );
  return createPortal(modal, document.body);
}

function getOrganizationLinkRows(organization: {
  website_url: string | null;
  instagram_url: string | null;
  tiktok_url: string | null;
  linkedin_url: string | null;
  facebook_url: string | null;
  youtube_url: string | null;
}) {
  return [
    { label: "Nettside", href: organization.website_url },
    { label: "Instagram", href: organization.instagram_url },
    { label: "TikTok", href: organization.tiktok_url },
    { label: "LinkedIn", href: organization.linkedin_url },
    { label: "Facebook", href: organization.facebook_url },
    { label: "YouTube", href: organization.youtube_url },
  ].filter((link): link is { label: string; href: string } => Boolean(link.href));
}
