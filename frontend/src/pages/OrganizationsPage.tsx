import { ActorArchive, ArchiveActionButton } from "../components/ActorArchive";
import {finishImageTiming,measureImageTiming} from "../imageTiming";
import type {ActorImageDraftChoice, ImageApiMode} from "../api";
import { EditorialTagsField } from "../components/EditorialTagsField";
import { InternalTagsField } from "../components/InternalTagsField";
import { ProfileSection, ProfileValidationSummary, revealInvalidProfileField } from "../components/ProfileSection";
import { useReadDialog } from "../hooks/useReadDialog";
import { LiveCropPreviewGrid, LogoPreview } from "../components/ImageCrop";
export { calculateCoverCrop } from "../components/ImageCrop";
import { ImagePickerTrigger, ProfileThumbnail } from "../components/ProfileThumbnail";
import { OverviewTags } from "../components/OverviewTags";
import { PersonOverviewModal } from "./PeoplePage";
import { ProfileFormActions } from "../components/ProfileFormActions";
import { useEffect, useMemo, useRef, useState, type Dispatch, type SetStateAction } from "react";
import { createPortal } from "react-dom";
import { useLocation } from "react-router-dom";
import { Field } from "../components/Field";
import { PhoneLink } from "../components/PhoneLink";
import { PhoneRegionSelect } from "../components/PhoneRegionSelect";
import { useEditor } from "../context/EditorContext";
import { describeEffectivePublication } from "../editorPublication";
import { filterSubcategoriesForCategory, sortedCategories as sortCategoriesByTaxonomy } from "../editorTaxonomy";
import { classificationSummary, saveLabel } from "../editor-utils";
import { useRouteSyncedSelection } from "../hooks/useRouteSyncedSelection";
import {
  ApiError,
  approveOrganizationImage,
  createDirectUrlCandidate,
  discoverOfficialImages,
  getCandidatePreview,
  getImageSearchContext,
  getLegacyImageCandidates,
  getOrganizationImageState,
  getRenditionPreview,
  processOrganizationImage,
  processUploadedOrganizationImage,
  searchBraveImages,
  completeOrganizationImage,
} from "../api";
import type {
  OrganizationImageCandidate,
  OrganizationImageSearchContext,
  OrganizationImageState,
  PersonContact,
  ProcessedOrganizationImage,
} from "../types";

export function OrganizationsPage() {
  const editor = useEditor();
  const location = useLocation();
  const { navigate, paramValue: orgId } = useRouteSyncedSelection({
    routeParam: "orgId",
    basePath: "/organizations",
    selectedId: editor.selectedOrgId,
    setSelectedId: editor.setSelectedOrgId,
    syncWhenParamMissing: false,
  });

  const inOverviewMode = !orgId;
  const orgRouteIsNew = orgId === "new";
  const orgRouteParsed = orgId && !orgRouteIsNew ? Number(orgId) : null;
  const orgRouteIsNumeric = typeof orgRouteParsed === "number" && !Number.isNaN(orgRouteParsed);
  const invalidOrgRoute =
    editor.tenantId !== null &&
    editor.tenantDataLoaded &&
    !!orgId &&
    !orgRouteIsNew &&
    (!orgRouteIsNumeric || !editor.organizations.some((org) => org.id === orgRouteParsed));

  const filterSummary = editor.overviewFilterSummary;
  const params = new URLSearchParams(location.search);
  const readModalId = (key: string) => {
    const value = params.get(key);
    return value && Number.isInteger(Number(value)) && Number(value) > 0 ? Number(value) : null;
  };
  const overviewModalOrgId = readModalId("openOrg");
  const overviewPersonId = readModalId("openPerson");
  const previousTenant = useRef(editor.tenantId);
  useEffect(() => {
    const changed = previousTenant.current !== null && previousTenant.current !== editor.tenantId;
    previousTenant.current = editor.tenantId;
    if (!changed || orgId) return;
    const next = new URLSearchParams(location.search);
    if (!next.has("openOrg") && !next.has("openPerson")) return;
    next.delete("openOrg"); next.delete("openPerson");
    navigate(next.size ? `/organizations?${next}` : "/organizations", { replace: true });
  }, [editor.tenantId, orgId, location.search, navigate]);

  useEffect(() => {
    if (editor.tenantDataLoaded && !inOverviewMode && !editor.canWrite) {
      navigate("/organizations");
    }
  }, [editor.canWrite, editor.tenantDataLoaded, inOverviewMode, navigate]);
  useEffect(() => {
    if (!orgId || !editor.tenantDataLoaded) return;
    const frame = requestAnimationFrame(() => window.scrollTo(0, 0));
    return () => cancelAnimationFrame(frame);
  }, [orgId, editor.tenantDataLoaded]);

  if (inOverviewMode) {
    return (
      <main className="editor-overview-layout">
        {editor.tenantId && editor.canWrite && <ActorArchive key={editor.tenantId}
          tenantId={editor.tenantId} onRestored={editor.reloadAfterArchive}/>}
        <OrganizationOverviewPanel
          organizations={editor.filteredOverviewOrganizations}
          navigate={navigate}
          filterSummary={filterSummary}
          modalOrgId={overviewModalOrgId}
          modalPersonId={overviewPersonId}
          onModalPersonIdChange={(nextId) => {
            if (nextId === null && location.state?.personCardParent) { navigate(-1); return; }
            const params = new URLSearchParams(location.search);
            if (nextId === null) params.delete("openPerson");
            else params.set("openPerson", String(nextId));
            const nextSearch = params.toString();
            navigate(nextSearch ? `/organizations?${nextSearch}` : "/organizations", nextId === null ? { replace: true } : { state: { personCardParent: location.key } });
          }}
          onModalOrgIdChange={(nextId) => {
            const params = new URLSearchParams(location.search);
            params.delete("openPerson");
            if (nextId === null) {
              params.delete("openOrg");
            } else {
              params.set("openOrg", String(nextId));
            }
            const nextSearch = params.toString();
            navigate(nextSearch ? `/organizations?${nextSearch}` : "/organizations");
          }}
        />
      </main>
    );
  }

  if (!editor.canWrite) {
    return null;
  }

  return (
    <main className="workspace no-sidebar">
      <>
        <OrganizationEditorPanel navigate={navigate} orgId={orgId} invalidOrgRoute={invalidOrgRoute} />
        <ProfileSection title="Forhåndsvisning" summary="Se opplysningene før publisering"><OrganizationPreviewPanel invalidOrgRoute={invalidOrgRoute} /></ProfileSection>
        {editor.tenantDataLoaded && !invalidOrgRoute ? <div className="actions profile-bottom-actions actor-profile-footer">
          <ProfileFormActions form="organization-profile-form" model="aktør" isNew={editor.selectedOrgId === "new"} state={editor.saveState} dirty={editor.organizationHasUnsavedChanges} disabled={!editor.tenantId || editor.organizationDeleting} />
          {typeof editor.selectedOrgId === "number" && editor.tenantId && <ArchiveActionButton
            key={`${editor.tenantId}:${editor.selectedOrgId}`} tenantId={editor.tenantId} actorId={editor.selectedOrgId}
            disabled={editor.organizationHasUnsavedChanges || editor.saveState==="saving" || editor.organizationDeleting}
            onDone={async()=>{await editor.reloadAfterArchive();navigate("/organizations");}}/>}
        </div> : null}
      </>
    </main>
  );
}

function OrganizationOverviewPanel(props: {
  organizations: ReturnType<typeof useEditor>["organizations"];
  navigate: (to: string) => void;
  filterSummary: string | null;
  modalOrgId: number | null;
  modalPersonId: number | null;
  onModalPersonIdChange: (id: number | null) => void;
  onModalOrgIdChange: (nextId: number | null) => void;
}) {
  const { organizations, navigate, filterSummary, modalOrgId, modalPersonId, onModalPersonIdChange, onModalOrgIdChange } = props;
  const editor = useEditor();
  // Resolve both cards from the authorized tenant data; the parent must exist.
  const activeOrganization = modalOrgId ? editor.organizations.find(organization => organization.id === modalOrgId) ?? null : null;
  const linkedPerson = activeOrganization ? editor.persons.find(person => person.id === modalPersonId) : null;
  const linkedOrganizations = linkedPerson ? editor.organizationPeople.filter(link => link.person === linkedPerson.id).flatMap(link => {
    const organization = editor.organizations.find(item => item.id === link.organization);
    return organization ? [{ id: organization.id, name: organization.name }] : [];
  }) : [];

  return (
    <section className="panel overview-panel">
      <div className="sidebar-header">
        <div>
          <p className="eyebrow small">Oversikt</p>
          <h2>Aktører</h2>
        </div>
        <span className="meta">{organizations.length} synlige</span>
      </div>
      {filterSummary ? <div className="filter-summary">{filterSummary}</div> : null}
      <div className="editor-card-grid">
        {organizations.map((organization) => {
          const overviewPills = getOverviewPills(organization).filter(pill => pill.kind !== "tag");
          return (
          <article
            key={organization.id}
            className="editor-card public-like"
            onClick={() => onModalOrgIdChange(organization.id)}
          >
            <ProfileThumbnail url={organization.preview_image_url} kind={organization.preview_image_kind} name={organization.name} />
            <div className="editor-card-body">
              <div className="editor-card-head">
                <h3><button type="button" className="card-name" onClick={(event) => { event.stopPropagation(); onModalOrgIdChange(organization.id); }}>{organization.name}</button></h3>

                <span className="meta">{organization.municipalities || "Ingen kommune"}</span>
              </div>
              <div className="meta-row">
                {overviewPills.map((pill) => (
                  <span key={pill.key} className={`mini-pill ${pill.kind}`}>{pill.label}</span>
                ))}
              </div>
              <OverviewTags tags={organization.tags} name={organization.name} onOpen={() => onModalOrgIdChange(organization.id)} />
            </div>
          </article>
        )})}
      </div>
      {organizations.length === 0 ? <div className="empty-state">Ingen aktører matcher filtreringen.</div> : null}
      {linkedPerson ? <PersonOverviewModal person={linkedPerson} linkedOrganizations={linkedOrganizations}
        onClose={() => onModalPersonIdChange(null)} onBack={() => onModalPersonIdChange(null)}
        onEdit={editor.canWrite ? () => { editor.setSelectedPersonId(linkedPerson.id); navigate(`/people/${linkedPerson.id}`); } : null}
        onOpenOrganization={onModalOrgIdChange} /> : null}
      {activeOrganization && !linkedPerson ? (
        <OrganizationOverviewModal
          organization={activeOrganization}
          onOpenPerson={onModalPersonIdChange}
          onClose={() => onModalOrgIdChange(null)}
          onEdit={
            editor.canWrite
              ? () => {
                  editor.setSelectedOrgId(activeOrganization.id);
                  navigate(`/organizations/${activeOrganization.id}`);
                }
              : null
          }
        />
      ) : null}
    </section>
  );
}

function OrganizationOverviewModal(props: {
  organization: ReturnType<typeof useEditor>["organizations"][number];
  onClose: () => void;
  onEdit: (() => void) | null;
  onOpenPerson: (id: number) => void;
}) {
  const { organization, onClose, onEdit, onOpenPerson } = props;
  const editor = useEditor();
  const externalLinks = getOrganizationLinkRows(organization);
  const contactsByPersonId = useMemo(() => {
    const grouped = new Map<number, PersonContact[]>();
    for (const person of editor.persons) {
      for (const contact of person.contacts ?? []) {
        const current = grouped.get(person.id) ?? [];
        current.push(contact);
        grouped.set(person.id, current);
      }
    }
    for (const contact of editor.personContacts) {
      if (!contact.person) continue;
      const current = (grouped.get(contact.person) ?? []).filter((item) => item.id !== contact.id);
      current.push(contact);
      grouped.set(contact.person, current);
    }
    return grouped;
  }, [editor.personContacts, editor.persons]);
  const dialogRef = useReadDialog(onClose);
  const modal = (
    <div className="modal-backdrop" role="presentation" onClick={onClose}>
      <div ref={dialogRef} className="detail-modal" role="dialog" aria-modal="true" aria-label={organization.name} tabIndex={-1} onClick={(event) => event.stopPropagation()}>
        <div className="sidebar-header modal-header">
          <div>
            <p className="eyebrow small">Aktørkort</p>
            <h2>{organization.name}</h2>
          </div>
          <button type="button" className="ghost-button" onClick={onClose}>
            Lukk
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
            <p className="muted editor-card-copy">
              {organization.description || organization.note || "Ingen beskrivelse lagt inn ennå."}
            </p>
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
              {organization.active_people && organization.active_people.length > 0 ? (
                <div className="editor-contact-list">
                  {organization.active_people.map((link) => {
                    const visibleContacts = getEditorVisibleContacts(link, editor.personsById, contactsByPersonId);
                    return (
                      <div key={link.id} className="editor-contact-card">
                        {link.person && editor.persons.some(person => person.id === link.person?.id)
                          ? <button type="button" className="table-link person-name" onClick={() => onOpenPerson(link.person!.id)}>{link.person.full_name}</button>
                          : <strong>{link.person?.full_name || "Ukjent person"}</strong>}
                        <span className="meta">
                          {[link.person?.title || null, link.person?.municipality || null].filter(Boolean).join(" · ") || "Ingen kommune"}
                        </span>
                        {visibleContacts.length > 0 ? (
                          <div className="editor-inline-links">
                            {visibleContacts.map((contact, index) => (
                              <span key={`${link.id}-${contact.type}-${index}-${contact.value}`} className="editor-contact-chip">
                                {contact.type === "EMAIL" ? (
                                  <a href={`mailto:${contact.value}`}>{contact.value}</a>
                                ) : (
                                  <PhoneLink
                                    value={contact.value}
                                    dialUri={contact.phone_dial_uri}
                                    countryCallingCodeHint={contact.phone_country_calling_code_hint}
                                  />
                                )}
                                <span className="meta">{contact.is_public ? "Offentlig" : "Intern"}</span>
                              </span>
                            ))}
                          </div>
                        ) : (
                          <span className="meta">Ingen kontaktinfo lagret</span>
                        )}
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

function OrganizationEditorPanel(props: {
  navigate: (to: string) => void;
  orgId: string | undefined;
  invalidOrgRoute: boolean;
}) {
  const { navigate, orgId, invalidOrgRoute } = props;
  const editor = useEditor();


  return (
    <section className="panel editor">
      {editor.tenantDataLoading ? (
        <div className="route-missing">
          <p className="eyebrow small">Laster</p>
          <h2>Henter aktørdata...</h2>
          <p className="muted">Vent litt mens opplysningene lastes.</p>
        </div>
      ) : invalidOrgRoute ? (
        <div className="route-missing">
          <p className="eyebrow small">Ugyldig URL</p>
          <h2>Aktør ikke funnet</h2>
          <p className="muted">
            Ingen organisasjon matcher ruten <code>/organizations/{orgId}</code>.
          </p>
          <div className="actions">
            <button type="button" className="primary-button" onClick={() => navigate("/organizations/new")}>
              Opprett ny aktør
            </button>
            {editor.organizations[0] ? (
              <button
                type="button"
                className="ghost-button"
                onClick={() => {
                  editor.setSelectedOrgId(editor.organizations[0].id);
                  navigate(`/organizations/${editor.organizations[0].id}`);
                }}
              >
                Gå til første aktør
              </button>
            ) : null}
          </div>
        </div>
      ) : (
        <>
          {editor.saveState === "error" ? <div className="inline-banner warn">Lagring ikke bekreftet. Kontroller feilmeldingen og lagret resultat før du prøver igjen.</div> : null}
          <form id="organization-profile-form" onSubmit={editor.onSubmit} onInvalidCapture={revealInvalidProfileField} className="editor-form profile-form"><fieldset className="profile-fields" disabled={editor.saveState === "saving" || editor.organizationDeleting}>
            <div className="editor-header profile-header">
              <div className="profile-heading">
                <button type="button" className="profile-back" onClick={() => navigate("/organizations")}>← Til aktøroversikt</button>
                <p className="eyebrow small">{editor.selectedOrgId === "new" ? "Ny aktør" : `Aktør #${editor.selectedOrgId}`}</p>
                <h2>{editor.draft.name || "Ny aktør"}</h2>
                <p className="meta profile-scope">{editor.canDraftImage ? "Godkjent bildevalg lagres sammen med aktøren." : "Bilde og personkoblinger lagres separat."}</p>
              </div>
              <ProfileFormActions
                model="aktør" isNew={editor.selectedOrgId === "new"}
                state={editor.saveState} dirty={editor.organizationHasUnsavedChanges}
                disabled={!editor.tenantId || editor.organizationDeleting}
              />
            </div>
            <ProfileValidationSummary errors={editor.organizationFieldErrors} />
            <div className="grid two">
              <Field label="Navn" name="name" error={editor.organizationFieldErrors.name} required>
                <input
                  value={editor.draft.name}
                  onChange={(e) => editor.setDraft((s) => ({ ...s, name: e.target.value }))}
                  required
                />
              </Field>
              <Field label="Org.nr" name="org_number" error={editor.organizationFieldErrors.org_number}>
                <input
                  value={editor.draft.org_number ?? ""}
                  onChange={(e) => editor.setDraft((s) => ({ ...s, org_number: e.target.value }))}
                  inputMode="numeric"
                />
              </Field>
            </div>

            <div className="grid two">
              <Field label="E-post" name="email" error={editor.organizationFieldErrors.email}>
                <input
                  type="email"
                  value={editor.draft.email ?? ""}
                  onChange={(e) => editor.setDraft((s) => ({ ...s, email: e.target.value }))}
                />
              </Field>
              <Field label="Telefon" name="phone" error={editor.organizationFieldErrors.phone}>
                <div className="contact-inline-input">
                  <PhoneRegionSelect
                    value={editor.draft.phone_region ?? ""}
                    onChange={(phoneRegion) =>
                      editor.setDraft((state) => ({ ...state, phone_region: phoneRegion || null }))
                    }
                  />
                  <input
                    aria-label="Telefon"
                    value={editor.draft.phone ?? ""}
                    onChange={(e) =>
                      editor.setDraft((state) => ({
                        ...state,
                        phone: e.target.value,
                        ...(e.target.value.trim().startsWith("+") ? { phone_region: null } : {}),
                      }))
                    }
                  />
                </div>
                <small className="meta">Velg land hvis nummeret ikke starter med +.</small>
              </Field>
            </div>

            <Field label="Kommune(r)">
              <input
                value={editor.draft.municipalities}
                onChange={(e) => editor.setDraft((s) => ({ ...s, municipalities: e.target.value }))}
                placeholder="Bodø, Tromsø"
              />
            </Field>

            <Field label="Beskrivelse">
              <textarea
                rows={3}
                value={editor.draft.description ?? ""}
                onChange={(e) => editor.setDraft((s) => ({ ...s, description: e.target.value }))}
                placeholder="En kort beskrivelse til den offentlige aktørsiden."
              />

            </Field>

            <ProfileSection title="Kategorisering og tags" summary={classificationSummary(editor.categories, editor.draft.category_ids, editor.subcategories, editor.draft.subcategory_ids, (editor.editorialTagForms.organization ? editor.editorialTagForms.organization!.sharedNames : editor.organizationTagInput), (editor.editorialTagForms.organization ? editor.editorialTagForms.organization!.internalNames : editor.organizationInternalTagInput))} errors={[editor.editorialTagForms.organization?.error ?? undefined]}>
            <CategorySelectFields
              title="Kategori og underkategori"
              description="Velg hovedkategori, deretter underkategori."
              categories={editor.categories}
              subcategories={editor.subcategories}
              selectedCategoryIds={editor.draft.category_ids}
              selectedIds={editor.draft.subcategory_ids}
              onSelect={(categoryId, subcategoryId) =>
                editor.setDraft((state) => ({
                  ...state,
                  category_ids: categoryId ? [categoryId] : [],
                  subcategory_ids: subcategoryId ? [subcategoryId] : [],
                }))
              }
            />

            <EditorialTagsField key={`${editor.tenantId}:${editor.selectedOrgId}`} tenantId={editor.tenantId!} entity="organization" entityId={typeof editor.selectedOrgId==="number"?editor.selectedOrgId:null} register={editor.registerEditorialTagForm}>
            <Field label="Tags">
              <input
                value={editor.organizationTagInput}
                onChange={(e) => editor.setOrganizationTagInput(e.target.value)}
                placeholder="f.eks. live, management, booking"
              />
              <TagSuggestions
                value={editor.organizationTagInput}
                tags={editor.tags}
                onSelect={(nextValue) => editor.setOrganizationTagInput(nextValue)}
              />
              <p className="muted" style={{ margin: "6px 0 0" }}>
                Inntil fem tags, skill med komma.
              </p>
            </Field>

            <InternalTagsField tenantId={editor.tenantId!} value={editor.organizationInternalTagInput} onChange={editor.setOrganizationInternalTagInput} disabled={editor.saveState === "saving"} error={editor.organizationFieldErrors.internal_tag_names} />
            </EditorialTagsField>
            </ProfileSection>
            <ProfileSection title="Internt notat" summary={editor.draft.note ? "Notat er lagt inn" : "Ingen notat"}>
            <Field label="Notat">
              <textarea
                rows={3}
                value={editor.draft.note ?? ""}
                onChange={(e) => editor.setDraft((s) => ({ ...s, note: e.target.value }))}
                placeholder="Kun synlig internt."
              />
            </Field>

            </ProfileSection>
            <ProfileSection title="Lenker og sosiale medier" summary={editor.draft.website_url || "Nettside og sosiale profiler"} errors={Object.entries(editor.organizationFieldErrors).filter(([key]) => key.endsWith("_url")).map(([,value]) => value)}>
            <div className="grid two">
              <Field label="Nettside" name="website_url" error={editor.organizationFieldErrors.website_url}>
                <input
                  type="url"
                  value={editor.draft.website_url ?? ""}
                  onChange={(e) => editor.setDraft((s) => ({ ...s, website_url: e.target.value }))}
                  placeholder="https://..."
                />
              </Field>
              <Field label="Facebook URL" name="facebook_url" error={editor.organizationFieldErrors.facebook_url}>
                <input
                  type="url"
                  value={editor.draft.facebook_url ?? ""}
                  onChange={(e) => editor.setDraft((s) => ({ ...s, facebook_url: e.target.value }))}
                  placeholder="https://facebook.com/..."
                />
              </Field>
            </div>

            <div className="grid two">
              <Field label="Instagram URL" name="instagram_url" error={editor.organizationFieldErrors.instagram_url}>
                <input
                  type="url"
                  value={editor.draft.instagram_url ?? ""}
                  onChange={(e) => editor.setDraft((s) => ({ ...s, instagram_url: e.target.value }))}
                  placeholder="https://instagram.com/..."
                />
              </Field>
              <Field label="TikTok URL" name="tiktok_url" error={editor.organizationFieldErrors.tiktok_url}>
                <input
                  type="url"
                  value={editor.draft.tiktok_url ?? ""}
                  onChange={(e) => editor.setDraft((s) => ({ ...s, tiktok_url: e.target.value }))}
                  placeholder="https://tiktok.com/@..."
                />
              </Field>
            </div>

            <div className="grid two">
              <Field label="LinkedIn URL" name="linkedin_url" error={editor.organizationFieldErrors.linkedin_url}>
                <input
                  type="url"
                  value={editor.draft.linkedin_url ?? ""}
                  onChange={(e) => editor.setDraft((s) => ({ ...s, linkedin_url: e.target.value }))}
                  placeholder="https://linkedin.com/..."
                />
              </Field>
            </div>

            <Field label="YouTube URL" name="youtube_url" error={editor.organizationFieldErrors.youtube_url}>
              <input
                type="url"
                value={editor.draft.youtube_url ?? ""}
                onChange={(e) => editor.setDraft((s) => ({ ...s, youtube_url: e.target.value }))}
                placeholder="https://youtube.com/..."
              />
            </Field>

            </ProfileSection>
            <div className="toggle-grid">
              <label className="toggle-card">
                <input
                  type="checkbox"
                  checked={editor.draft.is_published}
                  onChange={(e) => editor.setDraft((s) => ({ ...s, is_published: e.target.checked }))}
                />
                <div>
                  <strong>Publiser aktør</strong>
                  <p>Vis aktøren offentlig.</p>
                </div>
              </label>

              <label className="toggle-card">
                <input
                  type="checkbox"
                  checked={editor.draft.publish_phone}
                  onChange={(e) => editor.setDraft((s) => ({ ...s, publish_phone: e.target.checked }))}
                />
                <div>
                  <strong>Publiser telefon</strong>
                  <p>Vis telefon når aktøren er offentlig.</p>
                </div>
              </label>
            </div>

          </fieldset></form>

          {typeof editor.selectedOrgId === "number" && editor.selectedOrganization?.image_asset_feature_enabled ? (
            <div className="profile-image-entry">
              <ImagePickerTrigger url={editor.selectedOrganization?.preview_image_url} kind={editor.selectedOrganization?.preview_image_kind} name={editor.selectedOrganization?.name ?? ""} />
              <ProfileSection key={`${editor.tenantId}:${editor.selectedOrgId}`} title="Endre bilde" summary="Velg og godkjenn bilde">
            <OrganizationImagePanel
              key={`${editor.tenantId}:${editor.selectedOrgId}`}
              tenantId={editor.tenantId!}
              organizationId={editor.selectedOrgId}
              organizationName={editor.selectedOrganization.name}
              onImageChanged={(url, kind) => editor.updateOrganizationImagePreview(editor.tenantId!, editor.selectedOrgId as number, url, kind)}
            />
              </ProfileSection>
            </div>
          ) : null}

          {editor.canDraftImage && editor.newActorImage.id ? (
            <ActorImageDraftPicker
              tenantId={editor.tenantId!}
              name={editor.draft.name}
              website={editor.draft.website_url ?? ""}
              municipalities={editor.draft.municipalities}
              value={editor.newActorImage}
              onChange={editor.setNewActorImage}
              onBusy={editor.setNewActorImageBusy}
              disabled={editor.saveState === "saving"}
            />
          ) : null}
          <OrganizationLinksPanel navigate={navigate} />
        </>
      )}
    </section>
  );
}

export type ActorImageForm = { id: string; choice?: ActorImageDraftChoice; preview?: string };

export function ActorImageDraftPicker({ tenantId, name, website = "", municipalities = "", value, onChange, onBusy, disabled, managed }: {
  tenantId: number;
  name: string;
  website?: string;
  municipalities?: string;
  value: ActorImageForm;
  onChange: Dispatch<SetStateAction<ActorImageForm>>;
  onBusy: (busy: boolean) => void;
  disabled: boolean;
  managed?: boolean;
}) {
  return <div className="profile-image-entry">
    <ImagePickerTrigger url={value.preview} name={name || "Ny aktør"} />
    <ProfileSection key={value.id} title="Aktørbilde (valgfritt)"
      summary={value.choice ? "Godkjent. Lagre aktøren for å knytte til bildet." : "Velg og godkjenn bilde før lagring"}>
      <OrganizationImagePanel
        tenantId={tenantId}
        organizationId={0}
        organizationName={name}
        apiMode={{ managed, draft_id: value.id, name: name.trim(), website_url: website.trim(), municipalities }}
        disabled={disabled}
        onBusyChange={onBusy}
        onDraftApproved={(choice, preview) => onChange(current =>
          current.id === choice.draft_id ? { ...current, choice, preview } : current)}
        approvedPreview={value.preview}
      />
      <button type="button" className="ghost-button" disabled={disabled}
        onClick={() => onChange({ id: crypto.randomUUID() })}>Fortsett uten bilde</button>
    </ProfileSection>
  </div>;
}

type ImageVariant = "square";
const MIN_COVER_ZOOM = 0.1;
const DEFAULT_COVER_ZOOM = 1;
const MAX_COVER_ZOOM = 3;
const MAX_CANDIDATE_PREVIEW_CONCURRENCY = 4;

type ImageSourcePanel = "brave" | "url" | "upload" | null;
type ImageFlowOperation = "generic" | "brave" | "direct_url" | "upload";
type CandidatePreviewTask = {
  candidateRef: string;
  generation: number;
  candidateSetVersion: number;
};

const QUERY_SOURCE_LABELS: Record<string, string> = {
  organization_name: "aktørnavn",
  municipality: "kommune",
  category: "kategori",
  person: "tilknyttet person",
  manual_edit: "redigert av redaktør",
};

function imageFlowError(error: unknown, operation: ImageFlowOperation = "generic"): string {
  if (error instanceof ApiError && error.status === 413) {
    return "Bildet er for stort. Velg en fil på maks 15 MB.";
  }

  const code = error instanceof ApiError && error.data && typeof error.data === "object" && "code" in error.data
    ? String((error.data as { code: unknown }).code)
    : "";

  if (
    operation === "direct_url"
    && ["content_type", "html_instead_of_image", "image_mismatch", "html_mismatch"].includes(code)
  ) {
    return "Lenken peker ikke direkte til et støttet bilde.";
  }
  if (["provider_not_configured", "brave_not_configured", "missing_provider_key"].includes(code)) {
    return "Bildesøk er ikke konfigurert i dette miljøet.";
  }
  if (["provider_unavailable", "provider_timeout", "provider_rate_limited", "rate_limited"].includes(code)) {
    return "Bildesøket er midlertidig utilgjengelig. Prøv igjen senere.";
  }

  switch (code) {
    case "draft_unavailable":
      return "Midlertidig bildelagring er utilgjengelig. Lagre gjerne aktøren uten bilde og legg til bildet etterpå.";
    case "invalid_zoom":
    case "invalid_crop_recipe":
      return "Utsnittet er ugyldig. Tilbakestill utsnittet og prøv igjen.";
    case "invalid_url":
    case "credentials_forbidden":
    case "private_host":
    case "metadata_host":
    case "private_address":
    case "https_downgrade":
    case "invalid_redirect":
    case "too_many_redirects":
      return "Bilde-URL-en er ugyldig eller kan ikke brukes.";
    case "content_type":
    case "image_mismatch":
    case "html_mismatch":
      return "Bildekilden returnerte ikke et støttet bilde.";
    case "unsupported_svg":
      return "SVG kan ikke konverteres trygt her. Last opp en PNG-utgave eller velg et annet bilde.";
    case "unsupported_format":
    case "mime_mismatch":
    case "decoder_format_mismatch":
      return "Bildeformatet støttes ikke. Bruk JPEG, PNG eller WebP.";
    case "animated_not_supported":
    case "preview_animated":
      return "Animerte bilder støttes ikke. Velg et statisk JPEG-, PNG- eller WebP-bilde.";
    case "file_too_large":
    case "response_too_large":
    case "preview_size_limit":
      return "Bildet er for stort. Velg en fil på maks 15 MB.";
    case "pixel_limit":
    case "preview_pixel_limit":
      return "Bildet har for mange bildepunkter. Velg et mindre bilde.";
    case "dns_failed":
    case "peer_mismatch":
    case "http_error":
    case "invalid_length":
    case "connection_failed":
      return "Bildekilden kunne ikke hentes. Kontroller lenken og prøv igjen.";
    case "timeout":
      return operation === "brave"
        ? "Bildesøket svarte ikke i tide. Prøv igjen."
        : "Bildekilden svarte ikke i tide. Prøv igjen.";
    case "decode_failed":
    case "preview_decode":
    case "empty_upload":
    case "empty_response":
    case "corrupt_icc_profile":
    case "icc_conversion_failed":
      return "Bildet er skadet eller kan ikke leses.";
    case "expired_ref":
    case "invalid_ref":
    case "wrong_scope":
      return "Bildeforslaget er utløpt eller ugyldig. Hent forslagene på nytt.";
    case "revision_conflict":
      return "Bildevalget er endret av en annen redaktør. Last inn siden på nytt og prøv igjen.";
    case "permission_denied":
      return "Du har ikke tilgang til denne bildehandlingen.";
    default:
      return "Bildehandlingen kunne ikke fullføres. Prøv igjen eller hent kandidatene på nytt.";
  }
}

function defaultSearchMunicipality(context: OrganizationImageSearchContext): string | null {
  return context.municipalities.length === 1 && context.query_sources.includes("municipality")
    ? context.municipalities[0]
    : null;
}

function searchBaseQuery(context: OrganizationImageSearchContext): string {
  const municipality = defaultSearchMunicipality(context);
  const suffix = municipality ? ` ${municipality}` : "";
  return suffix && context.suggested_query.endsWith(suffix)
    ? context.suggested_query.slice(0, -suffix.length)
    : context.suggested_query;
}

function buildRefinedSearchQuery(
  context: OrganizationImageSearchContext,
  municipality: string | null,
  categoryId: number | null,
  personId: number | null,
): string {
  const category = context.categories.find((item) => item.id === categoryId)?.name ?? null;
  const person = context.people.find((item) => item.id === personId)?.name ?? null;
  return [searchBaseQuery(context), municipality, category, person].filter(Boolean).join(" ");
}

function candidateSourceDetails(candidate: OrganizationImageCandidate): string {
  const values = [candidate.source_publisher, candidate.source_domain]
    .map((value) => value?.trim() ?? "")
    .filter(Boolean);
  const uniqueValues = values.filter(
    (value, index) => values.findIndex((item) => item.toLocaleLowerCase() === value.toLocaleLowerCase()) === index,
  );
  return uniqueValues.join(" · ") || "Ukjent kilde";
}

export function OrganizationImagePanel(props: {
  apiMode?: ImageApiMode;
  onDraftApproved?: (choice: ActorImageDraftChoice, preview: string) => void;
  approvedPreview?: string;
  disabled?: boolean;
  onBusyChange?: (busy: boolean) => void;
  tenantId: number;
  organizationId: number;
  organizationName: string;
  onImageChanged?: (url: string | null, kind?: "asset" | "system_fallback" | "legacy") => void;
}) {
  const { tenantId, organizationId, organizationName, apiMode = "legacy" } = props;
  const draft = typeof apiMode === "object" ? apiMode : null;
  const scopeKey = typeof apiMode === "object" ? apiMode.draft_id : apiMode;
  const objectUrls = useRef<string[]>([]);
  const scopeGeneration = useRef(0);
  const candidateSetVersion = useRef(0);
  const candidateRefs = useRef(new Set<string>());
  const candidatePreviewQueue = useRef<CandidatePreviewTask[]>([]);
  const candidatePreviewWorkers = useRef(0);
  const selectedPreviewRequest = useRef(0);
  const searchRequest = useRef(0);
  const fallbackRequest = useRef<number | null>(null);
  const workRef = useRef<HTMLDivElement | null>(null);
  const [sourceStatus, setSourceStatus] = useState("");
  const [compactResults, setCompactResults] = useState(true);
  const [foldResults, setFoldResults] = useState(false);
  const uploadInputRef = useRef<HTMLInputElement | null>(null);
  const resultsRef = useRef<HTMLDivElement | null>(null);
  const dragDepth = useRef(0);
  const [dragActive, setDragActive] = useState(false);
  const [resultScroll, setResultScroll] = useState<{ index: number } | null>(null);
  const [selectedTagIds, setSelectedTagIds] = useState<number[]>([]);
  const [tagQueryBase, setTagQueryBase] = useState("");
  const [candidates, setCandidates] = useState<OrganizationImageCandidate[]>([]);
  const [braveVisibleCount, setBraveVisibleCount] = useState(0);
  const BRAVE_PAGE_SIZE = 12;
  const [legacyCandidates, setLegacyCandidates] = useState<OrganizationImageCandidate[]>([]);
  const [candidatePreviews, setCandidatePreviews] = useState<Record<string, string | null>>({});
  const [candidateOriginalPreviews, setCandidateOriginalPreviews] = useState<Record<string, string>>({});
  const [selectedRef, setSelectedRef] = useState<string | null>(null);
  const [selectedOriginalLoading, setSelectedOriginalLoading] = useState(false);
  const [uploadFile, setUploadFile] = useState<File | null>(null);
  const [uploadPreview, setUploadPreview] = useState<string | null>(null);
  const [uploadSelected, setUploadSelected] = useState(false);
  const [imageKind, setImageKind] = useState<"photo" | "logo">("photo");
  const [focusX, setFocusX] = useState(0.5);
  const [focusY, setFocusY] = useState(0.5);
  const [zoom, setZoom] = useState(DEFAULT_COVER_ZOOM);
  const [processed, setProcessed] = useState<ProcessedOrganizationImage | null>(null);
  const [processedPreviews, setProcessedPreviews] = useState<Partial<Record<ImageVariant, string>>>({});
  const [activeExpanded, setActiveExpanded] = useState(false);
  const [activePreviews, setActivePreviews] = useState<Partial<Record<ImageVariant, string>>>({});
  const [loadedImageState, setImageState] = useState<OrganizationImageState | null>(null);
  const municipalities = (draft?.municipalities ?? "").split(",").map(value => value.trim().replace(/\s+/g, " ")).filter(Boolean);
  const singlePlace = new Set(municipalities.map(name => name.toLocaleLowerCase("nb"))).size === 1;
  const imageState = loadedImageState && draft ? {
    ...loadedImageState,
    website_registered: Boolean(draft.website_url),
    brave_default_query: [draft.name.replace(/\s+/g, " "), singlePlace ? municipalities[0] : ""].filter(Boolean).join(" "),
  } : loadedImageState;
  const [altText, setAltText] = useState("");
  const [publicCredit, setPublicCredit] = useState("");
  const [rightsConfirmed, setRightsConfirmed] = useState(false);
  const [sourcePanel, setSourcePanel] = useState<ImageSourcePanel>(null);
  const [searchContext, setSearchContext] = useState<OrganizationImageSearchContext | null>(null);
  const [searchQuery, setSearchQuery] = useState("");
  const [searchQueryEdited, setSearchQueryEdited] = useState(false);
  const [selectedMunicipality, setSelectedMunicipality] = useState<string | null>(null);
  const [municipalityExplicit, setMunicipalityExplicit] = useState(false);
  const [selectedCategoryId, setSelectedCategoryId] = useState<number | null>(null);
  const [selectedPersonId, setSelectedPersonId] = useState<number | null>(null);
  const [lastSearch, setLastSearch] = useState<{ query: string; sources: string[] } | null>(null);
  const [directImageUrl, setDirectImageUrl] = useState("");
  const [busy, setBusy] = useState<
    "state" | "discover" | "search-context" | "brave" | "url" | "process" | "approve" | "publish" | "fallback" | null
  >(null);
  const needsDraftDecision = Boolean(draft && (processed || uploadSelected || selectedRef));
  useEffect(() => {
    props.onBusyChange?.((busy !== null && (!draft || busy !== "state")) || needsDraftDecision);
  }, [busy, props.onBusyChange, needsDraftDecision, scopeKey]);
  useEffect(()=>()=>props.onBusyChange?.(false),[props.onBusyChange]);
  const [error, setError] = useState<string | null>(null);

  function rememberObjectUrl(blob: Blob, generation: number, expectedCandidateSetVersion?: number): string {
    const url = URL.createObjectURL(blob);
    if (
      scopeGeneration.current !== generation
      || (typeof expectedCandidateSetVersion === "number" && candidateSetVersion.current !== expectedCandidateSetVersion)
    ) {
      URL.revokeObjectURL(url);
      return "";
    }
    objectUrls.current.push(url);
    return url;
  }

  function revokePreviewUrls(
    urls: Partial<Record<ImageVariant, string>> | Record<string, string | null>,
  ) {
    const revoked = new Set(Object.values(urls).filter(Boolean));
    revoked.forEach((url) => { if (url?.startsWith("blob:")) URL.revokeObjectURL(url); });
    objectUrls.current = objectUrls.current.filter((url) => !revoked.has(url));
  }

  function pumpCandidatePreviewQueue() {
    while (
      candidatePreviewWorkers.current < MAX_CANDIDATE_PREVIEW_CONCURRENCY
      && candidatePreviewQueue.current.length > 0
    ) {
      const task = candidatePreviewQueue.current.shift()!;
      candidatePreviewWorkers.current += 1;
      getCandidatePreview(tenantId, organizationId, task.candidateRef, {}, apiMode)
        .then((blob) => {
          const url = rememberObjectUrl(blob, task.generation, task.candidateSetVersion);
          if (!url) return;
          setCandidatePreviews((current) => ({ ...current, [task.candidateRef]: url }));
        })
        .catch(() => {
          if (
            scopeGeneration.current === task.generation
            && candidateSetVersion.current === task.candidateSetVersion
          ) {
            setCandidatePreviews((current) => ({ ...current, [task.candidateRef]: null }));
          }
        })
        .finally(() => {
          if (task.generation !== scopeGeneration.current) return;
          candidatePreviewWorkers.current -= 1;
          pumpCandidatePreviewQueue();
        });
    }
  }

  function enqueueCandidatePreviews(nextCandidates: OrganizationImageCandidate[], generation: number) {
    const version = candidateSetVersion.current;
    candidatePreviewQueue.current.push(
      ...nextCandidates.map((candidate) => ({
        candidateRef: candidate.candidate_ref,
        generation,
        candidateSetVersion: version,
      })),
    );
    pumpCandidatePreviewQueue();
  }

  function clearSelectedCandidate() {
    selectedPreviewRequest.current += 1;
    setSelectedRef(null);
    setUploadSelected(false);
    setSelectedOriginalLoading(false);
  }

  function replaceCandidates(nextCandidates: OrganizationImageCandidate[], generation: number, braveLimit = 0) {
    candidateSetVersion.current += 1;
    candidatePreviewQueue.current = [];
    candidateRefs.current = new Set(nextCandidates.map((candidate) => candidate.candidate_ref));
    revokePreviewUrls(candidatePreviews);
    revokePreviewUrls(candidateOriginalPreviews);
    setCandidatePreviews({});
    setCandidateOriginalPreviews({});
    setCandidates(nextCandidates);
    setBraveVisibleCount(Math.min(braveLimit, nextCandidates.length));
    setLastSearch(null);
    clearSelectedCandidate();
    enqueueCandidatePreviews(braveLimit ? nextCandidates.slice(0, braveLimit) : nextCandidates, generation);
  }

  const braveCandidates = candidates.filter(candidate => candidate.provider === "brave_image_search");
  const visibleBraveRefs = new Set(braveCandidates.slice(0, braveVisibleCount).map(candidate => candidate.candidate_ref));
  const orderedCandidates = lastSearch
    ? [...braveCandidates.filter(candidate => visibleBraveRefs.has(candidate.candidate_ref)), ...candidates.filter(candidate => candidate.provider !== "brave_image_search")]
    : candidates.filter(candidate => candidate.provider !== "brave_image_search" || visibleBraveRefs.has(candidate.candidate_ref));
  const usefulCandidates = orderedCandidates.filter(item => candidatePreviews[item.candidate_ref] !== null);
  const visibleCandidates = compactResults
    ? usefulCandidates.filter((item, index) => item.source_type === "pasted_url" ||
        index === usefulCandidates.findIndex(other => other.suggested_kind === item.suggested_kind))
    : orderedCandidates;
  const braveResultIndices = new Map(braveCandidates.map((candidate, index) => [candidate.candidate_ref, index]));

  function replaceBraveCandidates(next: OrganizationImageCandidate[], generation: number) {
    candidateSetVersion.current += 1;
    candidatePreviewQueue.current = [];
    const oldRefs = new Set(braveCandidates.map(candidate => candidate.candidate_ref));
    const retained = candidates.filter(candidate => !oldRefs.has(candidate.candidate_ref));
    const keepPreviews = (previews: Record<string, string | null>) => {
      const old = Object.fromEntries(Object.entries(previews).filter(([ref]) => oldRefs.has(ref)));
      revokePreviewUrls(old);
      return Object.fromEntries(Object.entries(previews).filter(([ref]) => !oldRefs.has(ref)));
    };
    setCandidatePreviews(keepPreviews(candidatePreviews));
    setCandidateOriginalPreviews(keepPreviews(candidateOriginalPreviews) as Record<string, string>);
    candidateRefs.current = new Set([...retained, ...next].map(candidate => candidate.candidate_ref));
    setCandidates([...retained, ...next]);
    setBraveVisibleCount(Math.min(BRAVE_PAGE_SIZE, next.length));
    clearSelectedCandidate();
    enqueueCandidatePreviews([...retained.filter(candidate => candidatePreviews[candidate.candidate_ref] === undefined), ...next.slice(0, BRAVE_PAGE_SIZE)], generation);
  }

  function showMoreBraveResults() {
    const nextCount = Math.min(braveVisibleCount + BRAVE_PAGE_SIZE, braveCandidates.length);
    enqueueCandidatePreviews(braveCandidates.slice(braveVisibleCount, nextCount), scopeGeneration.current);
    setCompactResults(false);
    setBraveVisibleCount(nextCount);
    setResultScroll({index: braveVisibleCount});
  }

  async function loadPreviews(
    previewRef: string,
    generation: number,
  ): Promise<Partial<Record<ImageVariant, string>>> {
    const square = rememberObjectUrl(
      await getRenditionPreview(tenantId, organizationId, previewRef, "square", apiMode),
      generation,
    );
    return scopeGeneration.current === generation ? {square} : {};
  }

  async function loadState(generation: number) {
    const state = await getOrganizationImageState(tenantId, organizationId, apiMode);
    if (scopeGeneration.current !== generation) return;
    setImageState(state);
    if (state.public_image?.enabled) props.onImageChanged?.(
      state.editor_preview_image_url !== undefined ? state.editor_preview_image_url : state.public_image.image?.square.url ?? null,
      state.editor_preview_image_kind ?? state.public_image.kind,
    );
    if (state.active_selection) {
      setAltText(state.active_selection.alt_text);
      setPublicCredit(state.active_selection.public_credit);
      // The full-size preview is loaded on expansion.
      if (imageState?.active_selection?.revision !== state.active_selection.revision) {
        revokePreviewUrls(activePreviews); setActivePreviews({});
      }
    } else {
      revokePreviewUrls(activePreviews);
      setActivePreviews({});
      setAltText("");
      setPublicCredit("");
    }
    return state;
  }

  useEffect(() => {
    if (!activeExpanded || !imageState?.active_selection?.rendition_preview_ref) return;
    const generation = scopeGeneration.current;
    let cancelled = false;
    void loadPreviews(imageState.active_selection.rendition_preview_ref, generation).then(previews => {
      if (!cancelled && scopeGeneration.current === generation) setActivePreviews(previews);
      else revokePreviewUrls(previews);
    }).catch(() => { /* Advisory preview only; the current image state stays visible. */ });
    return () => { cancelled = true; };
    // Full previews are fetched only when details are open or their revision changes.
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [activeExpanded, imageState?.active_selection?.revision, tenantId, organizationId]);

  function invalidateProcessing() {
    setRightsConfirmed(false);
    revokePreviewUrls(processedPreviews);
    setProcessed(null);
    setProcessedPreviews({});
  }

  useEffect(() => {
    const generation = scopeGeneration.current + 1;
    scopeGeneration.current = generation;
    candidateSetVersion.current += 1;
    selectedPreviewRequest.current += 1;
    candidateRefs.current = new Set();
    candidatePreviewWorkers.current = 0;
    candidatePreviewQueue.current = [];
    setCandidates([]);
    setBraveVisibleCount(0);
    setLegacyCandidates([]);
    setCandidatePreviews({});
    setCandidateOriginalPreviews({});
    setSelectedRef(null);
    setSelectedOriginalLoading(false);
    setUploadFile(null);
    setUploadPreview(null);
    setUploadSelected(false);
    setImageKind("photo");
    setFocusX(0.5);
    setFocusY(0.5);
    setZoom(DEFAULT_COVER_ZOOM);
    setProcessed(null);
    setProcessedPreviews({});
    setActivePreviews({});
    setRightsConfirmed(false);
    setImageState(null);
    setAltText("");
    setPublicCredit("");
    setActiveExpanded(false);
    searchRequest.current++;
    fallbackRequest.current = null;
    setSourceStatus("");
    setCompactResults(true);
    setFoldResults(false);
    setSourcePanel(null);
    setDragActive(false); dragDepth.current = 0;
    setResultScroll(null); setSelectedTagIds([]); setTagQueryBase("");
    setSearchContext(null);
    setSearchQuery("");
    setSearchQueryEdited(false);
    setSelectedMunicipality(null);
    setMunicipalityExplicit(false);
    setSelectedCategoryId(null);
    setSelectedPersonId(null);
    setLastSearch(null);
    setDirectImageUrl("");
    let cancelled = false;
    setBusy("state");
    setError(null);
    Promise.all([
      loadState(generation),
      getLegacyImageCandidates(tenantId, organizationId, apiMode).then((items) => {
        if (scopeGeneration.current !== generation) return;
        setLegacyCandidates(items);
        items.forEach((candidate) => candidateRefs.current.add(candidate.candidate_ref));
      }),
    ])
      .catch((nextError) => {
        if (!cancelled && scopeGeneration.current === generation) setError(imageFlowError(nextError));
      })
      .finally(() => {
        if (!cancelled && scopeGeneration.current === generation) setBusy(null);
      });
    return () => {
      cancelled = true;
      scopeGeneration.current += 1;
      objectUrls.current.forEach((url) => URL.revokeObjectURL(url));
      objectUrls.current = [];
    };
    // Organization identity is the lifecycle boundary for all transient refs and blobs.
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [tenantId, organizationId, scopeKey]);

  useEffect(() => {
    if (typeof apiMode !== "object") return;
    searchRequest.current += 1;
    fallbackRequest.current = null;
    setSearchContext(null);
    setSourcePanel(current => current === "brave" ? null : current);
    setSourceStatus("");
    setBusy(current => current === "discover" || current === "brave" || current === "search-context" ? null : current);
    // Only the fields used in a search can invalidate its result.
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [draft?.name, draft?.municipalities, draft?.website_url]);

  useEffect(() => {
    if (!resultScroll) return;
    const target = resultsRef.current?.querySelector<HTMLElement>(`[data-brave-result-index="${resultScroll.index}"]`) ?? resultsRef.current;
    target?.scrollIntoView?.({block: "start", behavior: "auto"});
    target?.focus({preventScroll: true});
  }, [resultScroll]);

  // Website failures never grant access. The server checks the account again
  // before accepting the exact, unedited suggestion from its context endpoint.
  async function fallbackSearch(request: number, reason: string) {
    const generation = scopeGeneration.current;
    const current = () => request === searchRequest.current && generation === scopeGeneration.current;
    if (!current()) return;
    fallbackRequest.current = null;
    if (!imageState?.brave_search_enabled) {
      setSourceStatus(reason + " Brave er utilgjengelig. Bruk en egen fil eller bildelenke.");
      return;
    }
    setBusy("brave");
    setSourceStatus(reason + " Søker med Brave …");
    try {
      const context = await getImageSearchContext(tenantId, organizationId, apiMode);
      if (!current()) return;
      if (imageState.brave_default_query && context.suggested_query !== imageState.brave_default_query) {
        setSourceStatus("Navn eller kommune er endret. Åpne et nytt søk og kontroller søketeksten.");
        setSearchContext(null);
        return;
      }
      applySearchContext(context);
      const result = await searchBraveImages(tenantId, organizationId, {
        query: context.suggested_query,
        municipality: defaultSearchMunicipality(context),
        category_id: null, person_id: null, query_edited: false,
      }, apiMode);
      if (!current()) return;
      replaceCandidates(result.candidates, generation, BRAVE_PAGE_SIZE);
      setLastSearch({query: result.search_query, sources: result.query_sources});
      setSourceStatus(result.candidates.length ? `Brave · «${result.search_query}»` : "Brave fant ingen egnede treff.");
    } catch (nextError) {
      if (current()) {
        setSourceStatus("Brave er utilgjengelig. Bruk en egen fil eller bildelenke.");
        setError(imageFlowError(nextError, "brave"));
      }
    } finally {
      if (current()) setBusy(null);
    }
  }

  async function onDiscover() {
    const generation = scopeGeneration.current;
    const request = ++searchRequest.current;
    fallbackRequest.current = null;
    setSourcePanel(null);
    setFoldResults(false);
    setCompactResults(true);
    setBusy("discover");
    setError(null);
    setSourceStatus("");
    invalidateProcessing();
    if (imageState?.website_registered === false) {
      replaceCandidates([], generation);
      setBusy(null);
      await fallbackSearch(request, "Ingen nettside registrert.");
      return;
    }
    try {
      const discovered = await discoverOfficialImages(tenantId, organizationId, apiMode);
      if (scopeGeneration.current !== generation || request !== searchRequest.current) return;
      replaceCandidates(discovered, generation);
      if (!discovered.length) {
        await fallbackSearch(request, "Nettsiden ga ingen egnede treff.");
      } else {
        fallbackRequest.current = request;
        setSourceStatus("Forslag fra nettsiden");
      }
    } catch (nextError) {
      if (scopeGeneration.current !== generation || request !== searchRequest.current) return;
      if (nextError instanceof ApiError && nextError.status === 400) {
        replaceCandidates([], generation);
        await fallbackSearch(request, imageFlowError(nextError));
      } else {
        setError(imageFlowError(nextError));
      }
    } finally {
      if (scopeGeneration.current === generation && request === searchRequest.current) setBusy(null);
    }
  }

  useEffect(() => {
    const request = fallbackRequest.current;
    if (request !== null && !busy && candidates.length && candidates.every(item => candidatePreviews[item.candidate_ref] === null)) {
      void fallbackSearch(request, "Nettsiden avviste henting av bildene.");
    }
  }, [busy, candidates, candidatePreviews]);

  useEffect(() => {
    if (!uploadSelected || !uploadFile) return;
    // Native file dialogs return focus to the file input after its change event.
    const frame = requestAnimationFrame(() => {
      workRef.current?.focus({preventScroll: true});
      workRef.current?.scrollIntoView?.({block: "start"});
    });
    return () => cancelAnimationFrame(frame);
  }, [uploadSelected, uploadFile]);

  function applySearchContext(context: OrganizationImageSearchContext) {
    setSelectedTagIds([]); setTagQueryBase("");
    setSearchContext(context);
    setSearchQuery(context.suggested_query);
    setSearchQueryEdited(false);
    setSelectedMunicipality(defaultSearchMunicipality(context));
    setMunicipalityExplicit(false);
    setSelectedCategoryId(null);
    setSelectedPersonId(null);
  }

  async function onOpenBraveSearch() {
    const request = ++searchRequest.current;
    fallbackRequest.current = null;
    setSourcePanel("brave");
    if (searchContext) return;
    const generation = scopeGeneration.current;
    setBusy("search-context");
    setError(null);
    try {
      const context = await getImageSearchContext(tenantId, organizationId, apiMode);
      if (request !== searchRequest.current || scopeGeneration.current !== generation) return;
      applySearchContext(context);
    } catch (nextError) {
      if (request === searchRequest.current && scopeGeneration.current === generation) setError(imageFlowError(nextError, "brave"));
    } finally {
      if (request === searchRequest.current && scopeGeneration.current === generation) setBusy(null);
    }
  }

  function resetSearchSuggestion() {
    if (searchContext) applySearchContext(searchContext);
  }

  function updateMunicipality(value: string) {
    if (!searchContext) return;
    const nextValue = selectedMunicipality === value && municipalityExplicit ? null : value;
    setSelectedMunicipality(nextValue);
    setMunicipalityExplicit(nextValue !== null);
    updateRefinedQuery(nextValue, selectedCategoryId, selectedPersonId);
  }

  function updateCategory(categoryId: number) {
    if (!searchContext) return;
    const nextId = selectedCategoryId === categoryId ? null : categoryId;
    setSelectedCategoryId(nextId);
    updateRefinedQuery(selectedMunicipality, nextId, selectedPersonId);
  }

  function updatePerson(personId: number) {
    if (!searchContext) return;
    const nextId = selectedPersonId === personId ? null : personId;
    setSelectedPersonId(nextId);
    updateRefinedQuery(selectedMunicipality, selectedCategoryId, nextId);
  }

  function updateRefinedQuery(municipality: string | null, category: number | null, person: number | null) {
    if (!searchContext) return;
    const base = buildRefinedSearchQuery(searchContext, municipality, category, person);
    setTagQueryBase(base);
    const names = (searchContext.tags ?? []).filter(tag => selectedTagIds.includes(tag.id)).map(tag => tag.name);
    setSearchQuery([base, ...names].join(" "));
    setSearchQueryEdited(names.length > 0);
  }

  function updateTag(id: number) {
    if (!searchContext) return;
    const base = selectedTagIds.length ? tagQueryBase : searchQuery;
    const ids = selectedTagIds.includes(id) ? selectedTagIds.filter(value => value !== id) : [...selectedTagIds, id];
    const names = (searchContext.tags ?? []).filter(tag => ids.includes(tag.id)).map(tag => tag.name);
    setTagQueryBase(base); setSelectedTagIds(ids);
    setSearchQuery([base, ...names].join(" ")); setSearchQueryEdited(true);
  }

  async function onBraveSearch() {
    if (!searchContext || !searchQuery.trim()) return;
    const generation = scopeGeneration.current;
    const request = ++searchRequest.current;
    fallbackRequest.current = null;
    setSourceStatus("");
    setCompactResults(false);
    setFoldResults(false);
    setBusy("brave");
    setError(null);
    invalidateProcessing();
    try {
      const result = await searchBraveImages(tenantId, organizationId, {
        query: searchQuery,
        municipality: searchQueryEdited ? null : selectedMunicipality,
        category_id: searchQueryEdited ? null : selectedCategoryId,
        person_id: searchQueryEdited ? null : selectedPersonId,
        query_edited: searchQueryEdited,
      }, apiMode);
      if (request !== searchRequest.current || scopeGeneration.current !== generation) return;
      setLastSearch({ query: result.search_query, sources: result.query_sources });
      replaceBraveCandidates(result.candidates, generation);
      setResultScroll({index: 0});
      clearSelectedCandidate();
    } catch (nextError) {
      if (request === searchRequest.current && scopeGeneration.current === generation) setError(imageFlowError(nextError, "brave"));
    } finally {
      if (request === searchRequest.current && scopeGeneration.current === generation) setBusy(null);
    }
  }

  async function onDirectUrlCandidate() {
    if (!directImageUrl.trim()) return;
    fallbackRequest.current = null;
    setFoldResults(false);
    const generation = scopeGeneration.current;
    setBusy("url");
    setError(null);
    invalidateProcessing();
    try {
      const candidate = await createDirectUrlCandidate(tenantId, organizationId, directImageUrl.trim(), apiMode);
      if (scopeGeneration.current !== generation) return;
      const previewBlob = await getCandidatePreview(
        tenantId,
        organizationId,
        candidate.candidate_ref,
        { original: true },
       apiMode);
      const previewUrl = rememberObjectUrl(previewBlob, generation, candidateSetVersion.current);
      if (scopeGeneration.current !== generation || !previewUrl) return;
      if (!candidateRefs.current.has(candidate.candidate_ref)) {
        candidateRefs.current.add(candidate.candidate_ref);
        setCandidates((current) => [...current, candidate]);
      }
      setCandidatePreviews((current) => ({ ...current, [candidate.candidate_ref]: previewUrl }));
      setCandidateOriginalPreviews((current) => ({ ...current, [candidate.candidate_ref]: previewUrl }));
      clearSelectedCandidate();
    } catch (nextError) {
      if (scopeGeneration.current === generation) setError(imageFlowError(nextError, "direct_url"));
    } finally {
      if (scopeGeneration.current === generation) setBusy(null);
    }
  }

  const uploadLocked = busy !== null && busy !== "brave" && busy !== "discover";
  function onUploadFile(nextFile: File | null) {
    if (uploadLocked || !nextFile) return;
    if (!(["image/jpeg", "image/png", "image/webp"].includes(nextFile.type)
      || (!nextFile.type && /\.(jpe?g|png|webp)$/i.test(nextFile.name)))) {
      setError("Velg et bilde i JPEG, PNG eller WebP. SVG må først eksporteres til PNG."); return;
    }
    if (nextFile.size > 15 * 1024 * 1024) {
      setError("Bildet er for stort. Maksimal filstørrelse er 15 MB."); return;
    }
    setError(null);
    ++searchRequest.current;
    fallbackRequest.current = null;
    setBusy(null);
    setResultScroll(null);
    setFoldResults(true);
    setSourceStatus("");
    setImageKind("photo");
    if (uploadPreview) revokePreviewUrls({upload: uploadPreview});
    setUploadFile(nextFile); clearSelectedCandidate(); invalidateProcessing();
    setFocusX(0.5); setFocusY(0.5); setZoom(DEFAULT_COVER_ZOOM);
    setUploadPreview(rememberObjectUrl(nextFile, scopeGeneration.current));
    setUploadSelected(true);
  }

  function onUploadDrop(event: React.DragEvent<HTMLDivElement>) {
    event.preventDefault(); event.stopPropagation(); dragDepth.current = 0; setDragActive(false);
    if (uploadLocked) return;
    const files = Array.from(event.dataTransfer.files);
    if (files.length !== 1) { setError("Slipp ett bilde om gangen."); return; }
    onUploadFile(files[0]);
  }

  async function selectRemoteCandidate(candidateRef: string) {
    const generation = scopeGeneration.current;
    const version = candidateSetVersion.current;
    const request = selectedPreviewRequest.current + 1;
    selectedPreviewRequest.current = request;
    fallbackRequest.current = null;
    setImageKind(candidates.find(item => item.candidate_ref === candidateRef)?.suggested_kind ?? "photo");
    setSelectedRef(candidateRef);
    setUploadSelected(false);
    setError(null);
    setFocusX(0.5);
    setFocusY(0.5);
    setZoom(DEFAULT_COVER_ZOOM);
    invalidateProcessing();
    if (candidateOriginalPreviews[candidateRef]) {
      setSelectedOriginalLoading(false);
      return;
    }
    setSelectedOriginalLoading(true);
    try {
      const blob = await getCandidatePreview(tenantId, organizationId, candidateRef, { original: true }, apiMode);
      if (
        scopeGeneration.current !== generation
        || candidateSetVersion.current !== version
        || selectedPreviewRequest.current !== request
      ) return;
      const url = rememberObjectUrl(blob, generation, version);
      if (!url || selectedPreviewRequest.current !== request) return;
      setCandidateOriginalPreviews((current) => ({ ...current, [candidateRef]: url }));
    } catch (nextError) {
      if (
        scopeGeneration.current === generation
        && candidateSetVersion.current === version
        && selectedPreviewRequest.current === request
      ) {
        const candidate = [...legacyCandidates, ...candidates].find((item) => item.candidate_ref === candidateRef);
        setError(imageFlowError(nextError, candidate?.source_type === "pasted_url" ? "direct_url" : "generic"));
      }
    } finally {
      if (selectedPreviewRequest.current === request) setSelectedOriginalLoading(false);
    }
  }

  function selectUploadCandidate() {
    if (!uploadFile) return;
    selectedPreviewRequest.current += 1;
    setSelectedRef(null);
    setFoldResults(true);
    setUploadSelected(true);
    setSelectedOriginalLoading(false);
    setFocusX(0.5);
    setFocusY(0.5);
    setZoom(DEFAULT_COVER_ZOOM);
    invalidateProcessing();
  }

  function updateFocus(axis: "x" | "y", value: number) {
    if (axis === "x") setFocusX(value);
    else setFocusY(value);
    invalidateProcessing();
  }

  function updateZoom(value: number) {
    setZoom(value);
    invalidateProcessing();
  }

  function resetCropRecipe() {
    setFocusX(0.5);
    setFocusY(0.5);
    setZoom(DEFAULT_COVER_ZOOM);
    invalidateProcessing();
  }

  async function onProcess() {
    if (
      !(uploadSelected && uploadFile)
      && (!selectedRef || !candidateOriginalPreviews[selectedRef])
    ) return;
    const generation = scopeGeneration.current;
    setBusy("process");
    setError(null);
    try {
      const processingPayload = {
        image_kind: imageKind,
        ...(imageKind === "photo" ? { focus_x: focusX, focus_y: focusY, zoom } : {}),
      };
      const result = uploadSelected && uploadFile
        ? await processUploadedOrganizationImage(tenantId, organizationId, {
            file: uploadFile,
            ...processingPayload,
          }, apiMode)
        : await processOrganizationImage(tenantId, organizationId, {
            candidate_ref: selectedRef!,
            ...processingPayload,
          }, apiMode);
      if (scopeGeneration.current !== generation) return;
      const previews = result.status === "draft"
        ? { square: result.draft_preview }
        : await loadPreviews(result.rendition_preview_ref, generation);
      if (scopeGeneration.current !== generation) return;
      revokePreviewUrls(processedPreviews);
      setProcessed(result);
      setRightsConfirmed(false);
      setProcessedPreviews(previews);
    } catch (nextError) {
      if (scopeGeneration.current === generation) {
        setError(imageFlowError(nextError, uploadSelected ? "upload" : "generic"));
      }
    } finally {
      if (scopeGeneration.current === generation) setBusy(null);
    }
  }

  async function onApprove() {
    if (!processed || !imageState || !rightsConfirmed) return;
    if (draft) {
      if (processed.status !== "draft") return;
      props.onDraftApproved?.({
        draft_id: draft.draft_id,
        approval_ref: processed.approval_ref,
        rights_confirmed: true,
        alt_text: altText.trim(),
        public_credit: publicCredit.trim(),
      }, processed.draft_preview);
      invalidateProcessing();
      clearSelectedCandidate();
      return;
    }
    const timingStart=performance.now();
    const generation = scopeGeneration.current;
    setBusy("approve");
    setError(null);
    try {
      const approval = await measureImageTiming("approval",()=>approveOrganizationImage(tenantId, organizationId, {
        approval_ref: processed.approval_ref,
        expected_revision: imageState.expected_revision,
        alt_text: altText.trim(),
        public_credit: publicCredit.trim(),
        rights_confirmed: true,
      }, apiMode));
      if (scopeGeneration.current !== generation) return;
      // Approval is a committed request before external release work begins.
      invalidateProcessing();
      if (imageState.public_image?.enabled) {
        await measureImageTiming("completion",()=>completeOrganizationImage(tenantId, organizationId, approval.revision, apiMode));
      }
      if (scopeGeneration.current !== generation) return;
      await measureImageTiming("state",()=>loadState(generation));
    } catch (nextError) {
      if (scopeGeneration.current === generation) {
        setError(imageFlowError(nextError));
        try {
          const fresh = await measureImageTiming("state",()=>loadState(generation));
          if (scopeGeneration.current === generation && fresh?.image_use?.pending) invalidateProcessing();
        } catch { /* keep the original failure; never replay the approval */ }
      }
    } finally {
      finishImageTiming("perceived_total",timingStart);
      if (scopeGeneration.current === generation) setBusy(null);
    }
  }

  const selectedPreviewUrl = uploadSelected
    ? uploadPreview
    : selectedRef
      ? candidateOriginalPreviews[selectedRef] ?? null
      : null;

  async function onCompleteImage() {
    if (!imageState?.active_selection || !imageState.image_use?.pending) return;
    const generation = scopeGeneration.current;
    setBusy("approve"); setError(null);
    try {
      await completeOrganizationImage(tenantId, organizationId, imageState.expected_revision, apiMode);
      if (scopeGeneration.current !== generation) return;
      await loadState(generation);
    } catch (nextError) {
      if (scopeGeneration.current === generation) {
        setError(imageFlowError(nextError));
        try { await loadState(generation); } catch { /* no automatic write retry */ }
      }
    } finally {
      if (scopeGeneration.current === generation) setBusy(null);
    }
  }
  const hasSelectedCandidate = Boolean(
    (uploadSelected && uploadFile)
    || (selectedRef && candidateOriginalPreviews[selectedRef]),
  );
  const currentQuerySources = searchQueryEdited
    ? ["manual_edit"]
    : [
        "organization_name",
        ...(selectedMunicipality ? ["municipality"] : []),
        ...(selectedCategoryId ? ["category"] : []),
        ...(selectedPersonId ? ["person"] : []),
      ];
  const unusedQuerySources = [
    ...(searchContext?.municipalities.length && !selectedMunicipality ? ["kommune"] : []),
    ...(!selectedCategoryId ? ["kategorier"] : []),
    ...(!selectedTagIds.length ? ["tags"] : []),
    ...(!selectedPersonId ? ["personer"] : []),
  ];

  const panel = (
    <section className="organization-image-panel" aria-labelledby="organization-image-heading">
      <div className="sidebar-header">
        <div>
          <p className="eyebrow small">Aktørens bilde</p>
          <h2 id="organization-image-heading" tabIndex={-1}>Aktørbilde</h2>
        </div>

      </div>
      <p className="muted">
        {imageState?.website_registered === false ? "Ingen nettside registrert. " : "Vi ser først på aktørens nettside. "}
        {imageState?.brave_search_enabled && (imageState.brave_default_query
          ? `Ved behov søker vi med Brave etter «${imageState.brave_default_query}».`
          : "Ved behov søker vi i Brave med lagret navn og eventuell entydig kommune.")}
      </p>
      {error ? <div className="inline-banner warn" role="alert">{error}</div> : null}
      {draft && !draft.name ? <p className="muted">Fyll ut navn før bildesøk. Du kan også laste opp en fil eller lime inn en bildelenke.</p> : null}
      {props.approvedPreview ? (
        <div className="image-active-state" role="status">
          <strong>Bildevalget er godkjent</strong>
          <p>Lagre aktøren innen 30 minutter etter behandling. Fullfør deretter bildebekreftelsen for å gjøre bildet klart til offentlig bruk.</p>
          <ImagePreviewGrid urls={{ square: props.approvedPreview }} label="Godkjent utsnitt" />
        </div>
      ) : imageState?.active_selection ? (
        <details open={activeExpanded} className="image-active-state image-current-picture" onToggle={event => setActiveExpanded(event.currentTarget.open)}>
          <summary><strong>{imageState.active_selection.kind === "asset" ? "Godkjent aktørbilde" : "Standardbilde valgt"}</strong>
          <span className="meta">Revisjon {imageState.active_selection.revision}</span></summary>
          <span className="meta">{imageState.active_selection.alt_text || "Ingen alt-tekst"}</span>
          <ImagePreviewGrid urls={activePreviews} label="Forhåndsvisning av aktivt bilde" />
        </details>
      ) : busy !== "state" ? (
        <div className="empty-state compact">Ingen aktivt valgt bilde ennå.</div>
      ) : null}


        <div className="image-source-section">
          <div className="image-source-actions" aria-label="Alternative bildekilder">
        <button type="button" className="ghost-button" onClick={onDiscover} disabled={busy !== null || Boolean(draft && !draft.name)}>
          {busy === "discover" ? "Finner bilder..." : "Finn bilder"}
        </button>
            <button type="button" className="ghost-button" aria-pressed={sourcePanel === "brave"} disabled={busy !== null || !imageState?.brave_search_enabled || Boolean(draft && !draft.name)} onClick={onOpenBraveSearch}>
              Søk etter flere bilder
            </button>
            <button type="button" className="ghost-button" aria-pressed={sourcePanel === "url"} disabled={busy !== null} onClick={() => { fallbackRequest.current = null; setSourcePanel("url"); }}>
              Lim inn bilde-URL
            </button>
            <button type="button" className="ghost-button" aria-pressed={sourcePanel === "upload"} disabled={uploadLocked} onClick={() => setSourcePanel("upload")}>
              Last opp bilde
            </button>
          </div>
          {!imageState?.brave_search_enabled ? <p className="muted">Bildesøk er ikke aktivert for denne kontoen. Nettside, bilde-URL og upload kan fortsatt brukes.</p> : null}
          <p className="muted">
            Velg kilde, tilpass bildet og bekreft rettighetene før bruk.
          </p>

          {sourcePanel === "brave" ? (
            <div className="image-source-panel" aria-label="Bildesøk">
              {searchContext ? (
                <>
                  <Field label={searchQueryEdited ? "Søk" : "Forslått søk"}>
                    <input
                      onKeyDown={event => { if (event.key === "Enter") { event.preventDefault(); if (busy === null) void onBraveSearch(); } }}
                      value={searchQuery}
                      disabled={busy !== null}
                      onChange={(event) => {
                        setSearchQuery(event.target.value);
                        setSelectedTagIds([]); setTagQueryBase("");
                        setSearchQueryEdited(true);
                        setSelectedMunicipality(null);
                        setMunicipalityExplicit(false);
                        setSelectedCategoryId(null);
                        setSelectedPersonId(null);
                      }}
                    />
                  </Field>
                  <div className="image-choice-row" aria-label="Alternative søkeforslag">
                    {(searchContext.query_suggestions ?? []).map(suggestion => (
                      <button type="button" className="ghost-button" key={suggestion.label} disabled={busy !== null}
                        title={suggestion.query} aria-label={`${suggestion.label}: ${suggestion.query}`}
                        onClick={() => {
                          setSelectedTagIds([]); setTagQueryBase("");
                          setSearchQuery(suggestion.query); setSearchQueryEdited(true);
                          setSelectedMunicipality(null); setMunicipalityExplicit(false);
                          setSelectedCategoryId(null); setSelectedPersonId(null);
                        }}>{suggestion.label}</button>
                    ))}
                  </div>


                  <details className="image-search-options">
                    <summary>Søkevalg: sted, kategori, tags og person</summary>
                    <div className="image-refinement-grid">
                  {searchContext.municipalities.length > 1 ? (
                    <fieldset className="image-refinement-group">
                      <legend>Refiner med sted</legend>
                      <div className="image-choice-row">
                        {searchContext.municipalities.map((municipality) => (
                          <button
                            key={municipality}
                            type="button"
                            className="ghost-button"
                            aria-pressed={municipalityExplicit && selectedMunicipality === municipality}
                            disabled={busy !== null}
                            onClick={() => updateMunicipality(municipality)}
                          >
                            {municipality}
                          </button>
                        ))}
                      </div>
                    </fieldset>
                  ) : null}

                  {searchContext.categories.length > 0 ? (
                    <fieldset className="image-refinement-group">
                      <legend>Legg til kategori</legend>
                      <div className="image-choice-row">
                        {searchContext.categories.map((category) => (
                          <button
                            key={category.id}
                            type="button"
                            className="ghost-button"
                            aria-pressed={selectedCategoryId === category.id}
                            disabled={busy !== null}
                            onClick={() => updateCategory(category.id)}
                          >
                            {category.name}
                          </button>
                        ))}
                      </div>
                    </fieldset>
                  ) : null}

                  {searchContext.people.length > 0 ? (
                    <fieldset className="image-refinement-group">
                      <legend>Søk med tilknyttet person</legend>
                      <div className="image-choice-row">
                        {searchContext.people.map((person) => (
                          <button
                            key={person.id}
                            type="button"
                            className="ghost-button"
                            aria-pressed={selectedPersonId === person.id}
                            disabled={busy !== null}
                            onClick={() => updatePerson(person.id)}
                          >
                            {person.name}
                          </button>
                        ))}
                      </div>
                    </fieldset>
                  ) : null}

                  {(searchContext.tags ?? []).length ? (
                    <fieldset className="image-refinement-group">
                      <legend>Legg til tags i søket</legend>
                      <div className="image-choice-row">
                        {(searchContext.tags ?? []).map(tag => <button key={tag.id} type="button" className="ghost-button"
                          aria-pressed={selectedTagIds.includes(tag.id)} disabled={busy !== null} onClick={() => updateTag(tag.id)}>{tag.name}</button>)}
                      </div>
                    </fieldset>
                  ) : null}
                    </div>
                  <div className="image-query-explanation">
                    <span><strong>Basert på:</strong> {currentQuerySources.map((source) => QUERY_SOURCE_LABELS[source] ?? source).join(" + ")}</span>
                    <span className="meta"><strong>Ikke brukt:</strong> {unusedQuerySources.join(", ")}</span>
                  </div>
                  </details>
                  <div className="image-source-actions">
                    <button type="button" className="primary-button" disabled={!searchQuery.trim() || busy !== null} onClick={onBraveSearch}>
                      {busy === "brave" ? "Søker..." : "Nytt søk"}
                    </button>
                    <button type="button" className="ghost-button" disabled={busy !== null} onClick={resetSearchSuggestion}>
                      Tilbakestill til forslag
                    </button>
                  </div>
                  {lastSearch ? (
                    <div className="image-query-result" aria-live="polite">
                      <span><strong>Søk:</strong> «{lastSearch.query}»</span>
                      <span className="meta"><strong>Basert på:</strong> {lastSearch.sources.map((source) => QUERY_SOURCE_LABELS[source] ?? source).join(" + ")}</span>
                    </div>
                  ) : null}
                  <p className="muted">Kontroller at du har lov til å bruke bildet før du godkjenner.</p>
                </>
              ) : (
                <div className="empty-state compact">{busy === "search-context" ? "Laster søkeforslag..." : "Søkeforslaget kunne ikke lastes."}</div>
              )}
            </div>
          ) : null}

          {sourcePanel === "url" ? (
            <div className="image-source-panel" aria-label="Direkte bilde-URL">
              <Field label="Direkte bilde-URL">
                <input
                  type="url"
                  value={directImageUrl}
                  disabled={busy !== null}
                  placeholder="https://eksempel.no/bilde.jpg"
                  onChange={(event) => setDirectImageUrl(event.target.value)}
                />
              </Field>
              <button type="button" className="primary-button" disabled={!directImageUrl.trim() || busy !== null} onClick={onDirectUrlCandidate}>
                {busy === "url" ? "Henter bilde..." : "Hent bilde"}
              </button>
            </div>
          ) : null}

          {sourcePanel === "upload" ? (
            <div className="image-source-panel" aria-label="Last opp bilde">
              <input
                ref={uploadInputRef}
                className="visually-hidden-input"
                aria-label="Velg JPEG-, PNG- eller WebP-bilde"
                type="file"
                accept="image/jpeg,image/png,image/webp,.jpg,.jpeg,.png,.webp"
                disabled={uploadLocked}
                onChange={(event) => { onUploadFile(event.target.files?.[0] ?? null); event.target.value = ""; }}
              />
              <div className={`image-upload-zone ${dragActive ? "is-dragging" : ""}`} role="group" aria-label="Opplastingsområde"
                onDragEnter={event => { event.preventDefault(); if (!uploadLocked) { dragDepth.current += 1; setDragActive(true); } }}
                onDragOver={event => { event.preventDefault(); event.dataTransfer.dropEffect = !uploadLocked ? "copy" : "none"; }}
                onDragLeave={event => { event.preventDefault(); dragDepth.current = Math.max(0, dragDepth.current - 1); if (!dragDepth.current) setDragActive(false); }}
                onDrop={onUploadDrop}>
                <strong>Dra og slipp et bilde her</strong>
                <div className="file-picker-field">
                <button type="button" className="ghost-button" disabled={uploadLocked} onClick={() => uploadInputRef.current?.click()}>
                  Velg fil
                </button>
                <span className="meta">{uploadFile?.name || "Ingen fil valgt"}</span>
              </div>
                </div>
              <p className="meta">JPEG, PNG eller WebP · maks 15 MB</p>
            </div>
          ) : null}
        </div>

      <div className="image-results" ref={resultsRef} tabIndex={-1} aria-label="Bilderesultater">
      {sourceStatus && <p role="status" className="meta">{sourceStatus}</p>}
      {uploadFile && (candidates.length > 0 || legacyCandidates.length > 0) && <button type="button" className="ghost-button"
        aria-expanded={!foldResults} onClick={()=>setFoldResults(!foldResults)}>
        {foldResults ? "Tilbake til søkeresultatene" : "Skjul søkeresultatene"}
      </button>}
      {candidates.length > 0 || uploadFile ? (
        <div className="image-candidate-grid">
          {!foldResults && visibleCandidates.map((candidate) => (
            <button
              type="button"
              key={candidate.candidate_ref}
              data-brave-result-index={braveResultIndices.get(candidate.candidate_ref)}
              className={`image-candidate-card ${selectedRef === candidate.candidate_ref ? "active" : ""}`}
              disabled={busy !== null}
              onClick={() => { void selectRemoteCandidate(candidate.candidate_ref); }}
            >
              {candidatePreviews[candidate.candidate_ref] ? (
                <img src={candidatePreviews[candidate.candidate_ref]!} alt="" />
              ) : candidatePreviews[candidate.candidate_ref] === null ? (
                <span className="empty-state compact">Preview utilgjengelig</span>
              ) : (
                <span className="empty-state compact">Laster preview...</span>
              )}
              {candidate.suggested_kind && <strong>{candidate.suggested_kind === "logo" ? "Logoforslag" : "Fotoforslag"}</strong>}
              <span>{candidate.source_label}</span>
              {candidate.source_title ? <span>{candidate.source_title}</span> : null}
              <span className="meta">{candidateSourceDetails(candidate)}</span>
              <span className="meta">
                {candidate.width && candidate.height ? `${candidate.width} × ${candidate.height}` : "Ukjente dimensjoner"}
              </span>
              <span>{selectedRef === candidate.candidate_ref ? "Valgt bilde" : "Velg bilde"}</span>
            </button>
          ))}
          {uploadFile ? (
            <button
              type="button"
              className={`image-candidate-card ${uploadSelected ? "active" : ""}`}
              disabled={busy !== null}
              onClick={selectUploadCandidate}
            >
              {uploadPreview ? <img src={uploadPreview} alt="" /> : <span className="empty-state compact">Preview utilgjengelig</span>}
              <strong>Lastet opp</strong>
              <span>{uploadFile.name}</span>
              <span className="meta">{Math.max(1, Math.round(uploadFile.size / 1024))} kB</span>
              <span>{uploadSelected ? "Valgt bilde" : "Velg bilde"}</span>
            </button>
          ) : null}
        </div>
      ) : null}
      {!foldResults && compactResults && usefulCandidates.length > visibleCandidates.length && (
        <button type="button" className="ghost-button" onClick={() => setCompactResults(false)}>Vis flere bilder</button>
      )}
      {!foldResults && compactResults && lastSearch && !usefulCandidates.length && braveCandidates.length > 0 && (
        <p role="status">Brave ga ingen tilgjengelige forhåndsvisninger. Prøv et nytt søk eller last opp en fil.</p>
      )}
      {!foldResults && lastSearch && (!compactResults || usefulCandidates.length === visibleCandidates.length) ? (
        <div className="image-source-section" aria-label="Flere søkeresultater" aria-live="polite">
          <p>Viser {Math.min(braveVisibleCount, braveCandidates.length)} av {braveCandidates.length} treff fra dette søket.</p>
          {braveVisibleCount < braveCandidates.length ? (
            <button type="button" className="ghost-button" disabled={busy !== null} onClick={showMoreBraveResults}>Vis flere bilder</button>
          ) : <p className="muted">{braveCandidates.length ? "Ingen flere treff i dette resultatsettet. Endre søket for å prøve noe annet." : "Ingen treff. Prøv et annet søkeforslag eller rediger søket."}</p>}
          <p className="meta">«Vis flere» viser flere av de hentede treffene. «Nytt søk» erstatter forrige bildesøk.</p>
        </div>
      ) : null}

      </div>

      {!foldResults && legacyCandidates.length > 0 ? (
        <div className="image-source-section" aria-label="Tidligere lagrede bilder">
          <strong>Tidligere lagrede bilder</strong>
          <p className="muted">
            Tidligere bilder er forslag. Velg og godkjenn før bruk.
          </p>
          <div className="image-candidate-grid">
            {legacyCandidates.map((candidate) => (
              <button
                type="button"
                key={candidate.candidate_ref}
                className={`image-candidate-card ${selectedRef === candidate.candidate_ref ? "active" : ""}`}
                disabled={busy !== null}
                onClick={() => { void selectRemoteCandidate(candidate.candidate_ref); }}
              >
                {candidateOriginalPreviews[candidate.candidate_ref] ? (
                  <img src={candidateOriginalPreviews[candidate.candidate_ref]} alt="" />
                ) : (
                  <span className="empty-state compact">Åpne for å se bildet</span>
                )}
                {candidate.suggested_kind && <strong>{candidate.suggested_kind === "logo" ? "Logoforslag" : "Fotoforslag"}</strong>}
              <span>{candidate.source_label}</span>
                <span className="meta">{candidate.source_domain ?? "Ukjent kilde"}</span>
                <span>{selectedRef === candidate.candidate_ref ? "Valgt bilde" : "Forhåndsvis og velg"}</span>
              </button>
            ))}
          </div>
        </div>
      ) : null}

      {selectedRef && selectedOriginalLoading ? (
        <div className="empty-state compact" role="status">Henter originalbilde for live crop...</div>
      ) : null}

      {hasSelectedCandidate ? (
        <div className="image-processing-controls" ref={workRef} tabIndex={-1} aria-label="Tilpass valgt bilde">
          <div className="image-processing-layout">
            <Field label="Bildetype">
              <select
                value={imageKind}
                disabled={busy !== null}
                onChange={(event) => {
                  setImageKind(event.target.value as "photo" | "logo");
                  invalidateProcessing();
                }}
              >
                <option value="photo">Foto</option>
                <option value="logo">Logo</option>
              </select>
            </Field>
            {imageKind === "photo" ? (
              <div className="image-focus-and-preview">
                <p className="muted">Juster utsnittet med fokus og zoom. Under 100 % vises hvit bakgrunn rundt bildet.</p>
                <div className="image-focus-controls">
                  <fieldset className="image-focus-group">
                    <legend>Horisontalt</legend>
                    <div className="image-choice-row">
                      {([0, 0.5, 1] as const).map((value, index) => (
                        <button
                          key={value}
                          type="button"
                          className="ghost-button"
                          aria-pressed={focusX === value}
                          disabled={busy !== null}
                          onClick={() => updateFocus("x", value)}
                        >
                          {(["Venstre", "Midt", "Høyre"] as const)[index]}
                        </button>
                      ))}
                    </div>
                  </fieldset>
                  <fieldset className="image-focus-group">
                    <legend>Vertikalt</legend>
                    <div className="image-choice-row">
                      {([0, 0.5, 1] as const).map((value, index) => (
                        <button
                          key={value}
                          type="button"
                          className="ghost-button"
                          aria-pressed={focusY === value}
                          disabled={busy !== null}
                          onClick={() => updateFocus("y", value)}
                        >
                          {(["Topp", "Midt", "Bunn"] as const)[index]}
                        </button>
                      ))}
                    </div>
                  </fieldset>
                </div>
                <details className="image-fine-crop-controls">
                  <summary>Finjuster utsnitt</summary>
                  <div className="image-slider-grid">
                    <label>
                      <span>Horisontal plassering: {Math.round(focusX * 100)} %</span>
                      <input
                        type="range"
                        min="0"
                        max="1"
                        step="0.01"
                        value={focusX}
                        disabled={busy !== null}
                        aria-label="Horisontal plassering"
                        onChange={(event) => updateFocus("x", Number(event.target.value))}
                      />
                    </label>
                    <label>
                      <span>Vertikal plassering: {Math.round(focusY * 100)} %</span>
                      <input
                        type="range"
                        min="0"
                        max="1"
                        step="0.01"
                        value={focusY}
                        disabled={busy !== null}
                        aria-label="Vertikal plassering"
                        onChange={(event) => updateFocus("y", Number(event.target.value))}
                      />
                    </label>
                    <label>
                      <span>Zoom: {Math.round(zoom * 100)} %</span>
                      <input
                        type="range"
                        min={MIN_COVER_ZOOM}
                        max={MAX_COVER_ZOOM}
                        step="0.01"
                        value={zoom}
                        disabled={busy !== null}
                        aria-label="Zoom"
                        onChange={(event) => updateZoom(Number(event.target.value))}
                      />
                    </label>
                  </div>
                  <button type="button" className="ghost-button" disabled={busy !== null} onClick={resetCropRecipe}>
                    Tilbakestill utsnitt
                  </button>
                </details>
                <LiveCropPreviewGrid url={selectedPreviewUrl} focusX={focusX} focusY={focusY} zoom={zoom} />
                <p className="muted">Forhåndsvisningen viser utsnittet du har valgt.</p>
              </div>
            ) : (
              <div className="image-logo-preview-block">
                <p className="muted">Logo vises uten beskjæring.</p>
                {selectedPreviewUrl ? <LogoPreview url={selectedPreviewUrl} /> : null}
              </div>
            )}
          </div>
          <button type="button" className="primary-button" onClick={onProcess} disabled={busy !== null}>
            {busy === "process" ? "Prosesserer..." : "Prosesser valgt bilde"}
          </button>
        </div>
      ) : null}

      {processed ? (
        <div className="image-approval-panel">
          <ImagePreviewGrid urls={processedPreviews} label="Bearbeidet utsnitt" />
          {processed.warnings.filter(warning => warning !== "untagged_assumed_srgb").length > 0 ? (
            <div className="inline-banner warn">Tekniske varsler: {processed.warnings.filter(warning => warning !== "untagged_assumed_srgb").join(", ")}</div>
          ) : null}
          <Field label="Alt-tekst (valgfritt)">
            <input maxLength={500} value={altText} onChange={(event) => setAltText(event.target.value)} placeholder={`Beskriv bildet av ${organizationName}`} />
            <span className="meta">Anbefalt for tilgjengelighet.</span>
          </Field>
          <Field label="Offentlig kreditering (valgfritt)">
            <input value={publicCredit} onChange={(event) => setPublicCredit(event.target.value)} />
            <span className="meta">Oppgi kreditering dersom tillatelsen krever det.</span>
          </Field>
          <label className="checkbox-row">
            <input type="checkbox" checked={rightsConfirmed} onChange={event => setRightsConfirmed(event.target.checked)} />
            {imageState?.approval_text || "Jeg bekrefter at bildet kan publiseres, og at nødvendige rettigheter og kreditering er avklart."}
          </label>
          <p className="muted">Et søketreff gir ikke publiseringsrett. Det bekreftede bildet brukes for aktøren og følger med når aktøren vises offentlig.</p>
          <button type="button" className="primary-button" onClick={onApprove} disabled={busy !== null || !rightsConfirmed}>
            {busy === "approve"
              ? "Godkjenner..."
              : draft ? "Godkjenn bildevalget"
              : imageState?.active_selection
                ? "Bekreft og erstatt bildet"
                : "Bekreft og bruk bildet"}
          </button>
        </div>
      ) : null}
      {busy === "approve" && !processed && !imageState?.image_use?.pending ? <p role="status">Lagrer og klargjør bildet...</p> : null}
      {imageState?.image_use?.pending && !processed ? (
        <div className="image-active-state" role="status">
          <p>Bildet er godkjent. Klargjøringen må fullføres før hele bildevalget er ferdig.</p>
          <button type="button" className="primary-button" disabled={busy !== null} onClick={onCompleteImage}>
            {busy === "approve" ? "Fullfører..." : "Fullfør bildebekreftelsen"}
          </button>
        </div>
      ) : imageState?.image_use?.ready ? (
        <p className="muted" role="status">{imageState.public_image.reason === "organization_unpublished"
          ? "Bildet er bekreftet. Det blir offentlig når du publiserer aktøren."
          : "Bildet er bekreftet og brukes for aktøren i Editor CRM og PUBLIC."}</p>
      ) : null}

    </section>
  );
  return apiMode !== "legacy" ? <fieldset disabled={props.disabled} style={{border:0,padding:0,margin:0,minWidth:0}}>{panel}</fieldset> : panel;
}

function ImagePreviewGrid(props: {
  urls: Partial<Record<ImageVariant, string>>;
  label: string;
}) {
  return (
    <div className="image-preview-grid" aria-label={props.label}>
      <figure>
        {props.urls.square ? <img src={props.urls.square} alt={props.label + ": square"} /> : <div className="empty-state compact">Laster...</div>}
        <figcaption>Kvadrat</figcaption>
      </figure>
    </div>
  );
}

function OrganizationLinksPanel({ navigate }: { navigate: (to: string) => void }) {
  const editor = useEditor();
  const [linkQuery, setLinkQuery] = useState("");
  const filteredAvailablePersons = useMemo(() => {
    const normalizedQuery = linkQuery.trim().toLowerCase();
    if (!normalizedQuery) return [];
    return editor.availablePersonsForLink
      .filter((person) =>
        [person.full_name, person.email ?? "", person.phone ?? "", person.municipality ?? ""]
          .join(" ")
          .toLowerCase()
          .includes(normalizedQuery),
      )
      .slice(0, 12);
  }, [editor.availablePersonsForLink, linkQuery]);
  return (
    <div className="link-section">
      <div className="sidebar-header">
        <h2>Personkoblinger</h2>
        <span className="meta">{editor.selectedOrganizationLinks.length} koblinger</span>
      </div>

      {typeof editor.selectedOrgId === "number" ? (
        <>
          <div className="link-list">
            {editor.selectedOrganizationLinks.map((link) => {
              const person = editor.personsById.get(link.person);
              const effectivePublication = describeEffectivePublication({
                linkStatus: link.status,
                publishPerson: link.publish_person,
                contacts: getPersonContacts(person, editor.personContacts),
              });
              return (
                <div key={link.id} className="link-row">
                  <div>
                    <div className="link-person">{person?.full_name ?? `Person #${link.person}`}</div>
                    <div className="meta">{person?.municipality || "Ingen kommune"} · ID {link.person}</div>
                    <div className={`publication-status ${effectivePublication.tone}`}>
                      {effectivePublication.message}
                    </div>
                  </div>

                  <div className="link-controls">
                    <select
                      value={link.status}
                      onChange={(e) =>
                        editor.updateLink(link.id, { status: e.target.value as "ACTIVE" | "INACTIVE" })
                      }
                    >
                      <option value="ACTIVE">Aktiv</option>
                      <option value="INACTIVE">Inaktiv</option>
                    </select>

                    <label className="inline-check compact">
                      <input
                        type="checkbox"
                        checked={link.publish_person}
                        onChange={(e) => editor.updateLink(link.id, { publish_person: e.target.checked })}
                      />
                      <span>Vis person offentlig</span>
                    </label>

                    <button
                      type="button"
                      className="ghost-button"
                      onClick={() => {
                        editor.setSelectedPersonId(link.person);
                        navigate(`/people/${link.person}`);
                      }}
                    >
                      Rediger
                    </button>

                    <button
                      type="button"
                      className="link-delete"
                      onClick={() => {
                        const personName = person?.full_name ?? `Person #${link.person}`;
                        if (window.confirm(`Fjerne koblingen mellom organisasjonen og ${personName}?`)) {
                          editor.removeLink(link.id);
                        }
                      }}
                    >
                      Fjern
                    </button>
                  </div>
                </div>
              );
            })}
            {editor.selectedOrganizationLinks.length === 0 ? (
              <div className="empty-state">Ingen personer koblet til denne organisasjonen.</div>
            ) : null}
          </div>
          <p className="meta">Endringer i personkoblinger lagres med én gang.</p>
          <ProfileSection title="Knytt eksisterende person" summary="Velg en person som finnes fra før">
          <form className="link-create searchable-link-create" onSubmit={editor.onCreateLink}>
            <div className="link-search-panel">
              <input
                type="search"
                className="search-input link-search-input"
                value={linkQuery}
                onChange={(event) => setLinkQuery(event.target.value)}
                placeholder="Søk etter person å knytte til aktøren"
                disabled={editor.availablePersonsForLink.length === 0}
              />
              {editor.availablePersonsForLink.length === 0 ? (
                <div className="empty-state compact">Alle personer er allerede koblet til denne aktøren.</div>
              ) : !linkQuery.trim() ? (
                <div className="empty-state compact">Søk etter navn, sted eller kontaktinfo.</div>
              ) : (
                <div className="link-search-results">
                  {filteredAvailablePersons.length > 0 ? (
                    filteredAvailablePersons.map((person) => {
                      const selected = editor.linkPersonId === person.id;
                      return (
                        <button
                          key={person.id}
                          type="button"
                          className={`link-search-result ${selected ? "active" : ""}`}
                          onClick={() => editor.setLinkPersonId(person.id)}
                        >
                          <strong>{person.full_name}</strong>
                          <span className="meta">
                            {[person.municipality, person.email, person.phone].filter(Boolean).join(" · ") || "Ingen kontaktinfo"}
                          </span>
                        </button>
                      );
                    })
                  ) : (
                    <div className="empty-state compact">Ingen personer matcher søket.</div>
                  )}
                </div>
              )}
            </div>
            <select
              value={editor.linkStatus}
              onChange={(e) => editor.setLinkStatus(e.target.value as "ACTIVE" | "INACTIVE")}
            >
              <option value="ACTIVE">Aktiv</option>
              <option value="INACTIVE">Inaktiv</option>
            </select>

            <label className="inline-check">
              <input
                type="checkbox"
                checked={editor.linkPublishPerson}
                onChange={(e) => editor.setLinkPublishPerson(e.target.checked)}
              />
              <span>Vis eksisterende person som kontaktperson offentlig</span>
            </label>

            <button
              type="submit"
              className="ghost-button"
              disabled={!editor.linkPersonId || editor.availablePersonsForLink.length === 0}
            >
              Knytt eksisterende person
            </button>
          </form>

          </ProfileSection>
          <ProfileSection title="Opprett kontaktperson" summary="Opprett og knytt til aktøren" errors={Object.values(editor.linkedPersonFieldErrors)}>
          <div className="link-section">
            <div className="sidebar-header">
              <h2>Ny kontaktperson</h2>
              {editor.linkedPersonSaveState !== "idle" ? <span className={`save-pill ${editor.linkedPersonSaveState}`} role="status">{saveLabel(editor.linkedPersonSaveState)}</span> : null}
            </div>
            <p className="muted">
              Personen knyttes til denne aktøren når du oppretter den.
            </p>
            <form className="editor-form" onInvalidCapture={revealInvalidProfileField} onSubmit={editor.onCreateLinkedPerson}>
              <div className="grid two">
                <Field label="Fullt navn" required name="full_name" error={editor.linkedPersonFieldErrors.full_name}>
                  <input
                    value={editor.linkedPersonDraft.full_name}
                    onChange={(e) => editor.setLinkedPersonDraft((s) => ({ ...s, full_name: e.target.value }))}
                    required
                  />
                </Field>
                <Field label="Tittel">
                  <input
                    value={editor.linkedPersonDraft.title}
                    onChange={(e) => editor.setLinkedPersonDraft((s) => ({ ...s, title: e.target.value }))}
                    placeholder="f.eks. daglig leder, booking eller produsent"
                  />
                </Field>
              </div>

              <div className="grid two">
                <Field label="Kommune">
                  <input
                    value={editor.linkedPersonDraft.municipality}
                    onChange={(e) => editor.setLinkedPersonDraft((s) => ({ ...s, municipality: e.target.value }))}
                  />
                </Field>
              </div>

              <div className="grid two">
                <Field label="E-post" name="email" error={editor.linkedPersonFieldErrors.email}>
                  <input
                    type="email"
                    value={editor.linkedPersonDraft.email}
                    onChange={(e) => editor.setLinkedPersonDraft((s) => ({ ...s, email: e.target.value }))}
                  />
                </Field>
                <Field label="Telefon" name="phone" error={editor.linkedPersonFieldErrors.phone}>
                  <div className="contact-inline-input">
                    <PhoneRegionSelect
                      value={editor.linkedPersonDraft.phone_region ?? ""}
                      onChange={(phoneRegion) =>
                        editor.setLinkedPersonDraft((state) => ({
                          ...state,
                          phone_region: phoneRegion || null,
                        }))
                      }
                    />
                  <input
                      aria-label="Telefon"
                      value={editor.linkedPersonDraft.phone}
                      onChange={(e) =>
                        editor.setLinkedPersonDraft((state) => ({
                          ...state,
                          phone: e.target.value,
                          ...(e.target.value.trim().startsWith("+") ? { phone_region: null } : {}),
                        }))
                      }
                    />
                  </div>
                </Field>
              </div>

              <div className="grid two">
                <label className="toggle-card">
                  <input
                    type="checkbox"
                    checked={editor.linkedPersonDraft.publish_email}
                    onChange={(e) => editor.setLinkedPersonDraft((s) => ({ ...s, publish_email: e.target.checked }))}
                  />
                  <div>
                    <strong>Gjør denne e-postadressen offentlig</strong>
                    <p>Vises i PUBLIC når personen også er publisert som kontaktperson.</p>
                  </div>
                </label>
                <label className="toggle-card">
                  <input
                    type="checkbox"
                    checked={editor.linkedPersonDraft.publish_phone}
                    onChange={(e) => editor.setLinkedPersonDraft((s) => ({ ...s, publish_phone: e.target.checked }))}
                  />
                  <div>
                    <strong>Gjør dette telefonnummeret offentlig</strong>
                    <p>Vises i PUBLIC når personen også er publisert som kontaktperson.</p>
                  </div>
                </label>
              </div>

              <div className="grid two">
                <label className="toggle-card">
                  <input
                    type="checkbox"
                    checked={editor.linkedPersonDraft.publish_person}
                    onChange={(e) => editor.setLinkedPersonDraft((s) => ({ ...s, publish_person: e.target.checked }))}
                  />
                  <div>
                    <strong>Vis ny person som kontaktperson offentlig</strong>
                    <p>Styrer om navn og eventuell tittel vises på denne aktørsiden.</p>
                  </div>
                </label>
                <Field label="Status på kobling">
                  <select
                    value={editor.linkedPersonDraft.status}
                    onChange={(e) =>
                      editor.setLinkedPersonDraft((s) => ({ ...s, status: e.target.value as "ACTIVE" | "INACTIVE" }))
                    }
                  >
                    <option value="ACTIVE">Aktiv</option>
                    <option value="INACTIVE">Inaktiv</option>
                  </select>
                </Field>
              </div>

              <div className="actions">
                <button
                  type="submit"
                  className="primary-button"
                  disabled={!editor.linkedPersonDraft.full_name.trim() || editor.linkedPersonSaveState === "saving"}
                >
                  Opprett og knytt kontaktperson
                </button>
              </div>
            </form>
          </div>

          </ProfileSection>

        </>
      ) : (
        <div className="empty-state">Opprett aktøren først. Deretter kan du knytte til personer eller opprette en ny kontaktperson.</div>
      )}
    </div>
  );
}

function OrganizationPreviewPanel({ invalidOrgRoute }: { invalidOrgRoute: boolean }) {
  const editor = useEditor();
  return (
    <section className="panel preview">
      {editor.tenantDataLoading ? (
        <div className="route-missing">
          <p className="eyebrow small">Laster</p>
          <h2>Preview lastes...</h2>
          <p className="muted">Forhåndsvisning kommer når opplysningene er lastet.</p>
        </div>
      ) : invalidOrgRoute ? (
        <div className="route-missing">
          <p className="eyebrow small">Preview utilgjengelig</p>
          <h2>Ingen aktør valgt</h2>
          <p className="muted">Velg en aktør for å se forhåndsvisningen.</p>
        </div>
      ) : (
        <>
          <div className="sidebar-header">
            <h2>Public Preview (legacy)</h2>
            <div className="actions">
              <span className={`dot ${editor.draft.is_published ? "green" : "gray"}`} />
              <button
                type="button"
                className="ghost-button"
                onClick={editor.onRefreshOrganizationPreview}
                disabled={typeof editor.selectedOrgId !== "number" || editor.previewRefreshState === "saving"}
              >
                {editor.previewRefreshState === "saving" ? "Henter preview..." : "Oppdater preview"}
              </button>
            </div>
          </div>

          <div className="preview-card">
            {editor.selectedOrganization?.preview_image_url ? (
              <img
                src={editor.selectedOrganization.preview_image_url}
                alt={editor.draft.name || "Preview"}
                style={{ width: "min(100%, 180px)", aspectRatio: "1", height: "auto", objectFit: "contain", borderRadius: 10, marginBottom: 12 }}
              />
            ) : null}
            <h3>{editor.draft.name || "Ikke navngitt aktør"}</h3>
            <dl>
              <div>
                <dt>Org.nr</dt>
                <dd>{editor.draft.org_number || "Ikke satt"}</dd>
              </div>
              <div>
                <dt>Kommune(r)</dt>
                <dd>{editor.draft.municipalities || "Ikke satt"}</dd>
              </div>
              <div>
                <dt>Offentlig beskrivelse</dt>
                <dd>{editor.draft.description || "Ikke satt"}</dd>
              </div>
              <div>
                <dt>E-post</dt>
                <dd>{editor.draft.email || "Ikke satt"}</dd>
              </div>
              <div>
                <dt>Offentlig telefon</dt>
                <dd>{editor.draft.publish_phone ? editor.draft.phone || "Ikke satt" : "Skjult"}</dd>
              </div>
              <div>
                <dt>Status</dt>
                <dd>{editor.draft.is_published ? "Publisert" : "Ikke publisert"}</dd>
              </div>
              <div>
                <dt>Nettside</dt>
                <dd>{editor.draft.website_url || "Ikke satt"}</dd>
              </div>
              <div>
                <dt>Tittel fra nettsiden</dt>
                <dd>{editor.selectedOrganization?.og_title || "Ikke hentet"}</dd>
              </div>
              <div>
                <dt>Beskrivelse fra nettsiden</dt>
                <dd>{editor.selectedOrganization?.og_description || "Ikke hentet"}</dd>
              </div>
              <div>
                <dt>Bilde fra nettsiden</dt>
                <dd>{editor.selectedOrganization?.auto_thumbnail_url || "Ikke valgt"}</dd>
              </div>
              <div>
                <dt>Sist hentet</dt>
                <dd>{editor.selectedOrganization?.og_last_fetched_at ? formatDateTime(editor.selectedOrganization.og_last_fetched_at) : "Aldri"}</dd>
              </div>
              <div>
                <dt>Tags</dt>
                <dd>{selectedNames(editor.tags, editor.draft.tag_ids) || "Ingen valgt"}</dd>
              </div>
              <div>
                <dt>Kategori</dt>
                <dd>{selectedNames(editor.categories, editor.draft.category_ids) || "Ingen valgt"}</dd>
              </div>
              <div>
                <dt>Underkategori</dt>
                <dd>{selectedSubcategoryNames(editor.subcategories, editor.draft.subcategory_ids) || "Ingen valgt"}</dd>
              </div>
            </dl>
            {editor.selectedOrganization?.active_people?.length ? (
              <div className="people-preview">
                <h4>Kontaktpersoner</h4>
                <ul>
                  {editor.selectedOrganization.active_people.map((link) => (
                    <li key={link.id}>
                      <span>{link.person?.full_name ?? "Ukjent person"}</span>
                      <small>
                        {link.publish_person ? "Publiseres" : "Skjult"} · {link.status}
                      </small>
                    </li>
                  ))}
                </ul>
              </div>
            ) : (
              <p className="muted">Ingen aktive personer tilgjengelig i valgt organisasjon.</p>
            )}
          </div>
        </>
      )}
    </section>
  );
}

function formatDateTime(iso: string): string {
  return new Date(iso).toLocaleString("nb-NO", {
    year: "numeric",
    month: "2-digit",
    day: "2-digit",
    hour: "2-digit",
    minute: "2-digit",
  });
}

function CategorySelectFields(props: {
  title: string;
  description: string;
  categories: Array<{ id: number; name: string; slug: string }>;
  subcategories: Array<{ id: number; name: string; slug: string; category: { id: number; name: string; slug: string } }>;
  selectedCategoryIds: number[];
  selectedIds: number[];
  onSelect: (categoryId: number | null, subcategoryId: number | null) => void;
}) {
  const { title, description, categories, subcategories, selectedCategoryIds, selectedIds, onSelect } = props;
  const selectedSubcategoryId = selectedIds[0] ?? null;
  const selectedSubcategory =
    selectedSubcategoryId !== null ? subcategories.find((item) => item.id === selectedSubcategoryId) ?? null : null;
  const selectedCategoryId = selectedCategoryIds[0] ?? selectedSubcategory?.category.id ?? null;
  const selectedCategory = selectedCategoryId !== null ? categories.find((item) => item.id === selectedCategoryId) ?? null : null;

  const sortedCategories = sortCategoriesByTaxonomy(categories);

  const availableSubcategories =
    selectedCategory === null ? [] : filterSubcategoriesForCategory(subcategories, selectedCategory.slug);

  return (
    <div className="link-section">
      <div className="sidebar-header">
        <h2>{title}</h2>
        <span className="meta">{selectedSubcategory ? selectedSubcategory.name : "Ingen valgt"}</span>
      </div>
      <p className="muted">{description}</p>
      <div className="grid two">
        <Field label="Hovedkategori">
          <select
            value={selectedCategoryId ?? ""}
            onChange={(e) => {
              const nextCategoryId = e.target.value ? Number(e.target.value) : null;
              onSelect(nextCategoryId, null);
            }}
          >
            <option value="">Velg hovedkategori</option>
            {sortedCategories.map((category) => (
              <option key={category.id} value={category.id}>
                {category.name}
              </option>
            ))}
          </select>
        </Field>
        <Field label="Underkategori">
          <select
            value={selectedSubcategoryId ?? ""}
            onChange={(e) => onSelect(selectedCategoryId, e.target.value ? Number(e.target.value) : null)}
            disabled={selectedCategoryId === null}
          >
            <option value="">
              {selectedCategoryId === null
                ? "Velg hovedkategori først"
                : availableSubcategories.length === 0
                  ? "Ingen underkategorier"
                  : "Ingen underkategori"}
            </option>
            {availableSubcategories.map((item) => (
              <option key={item.id} value={item.id}>
                {item.name}
              </option>
            ))}
          </select>
        </Field>
      </div>
    </div>
  );
}


function selectedNames(options: Array<{ id: number; name: string }>, ids: number[]): string {
  return options
    .filter((item) => ids.includes(item.id))
    .map((item) => item.name)
    .join(", ");
}

function selectedSubcategoryNames(options: Array<{ id: number; name: string; category: { name: string } }>, ids: number[]): string {
  return options
    .filter((item) => ids.includes(item.id))
    .map((item) => `${item.category.name}: ${item.name}`)
    .join(", ");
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

function getOverviewPills(organization: {
  categories: Array<{ id: number; name: string }>;
  subcategories: Array<{ id: number; name: string }>;
  tags: Array<{ id: number; name: string }>;
}) {
  const pills = [
    ...organization.categories.map((category) => ({
      key: `category-${category.id}`,
      label: category.name.toUpperCase(),
      kind: "category" as const,
    })),
    ...organization.subcategories.map((subcategory) => ({
      key: `subcategory-${subcategory.id}`,
      label: subcategory.name,
      kind: "subcategory" as const,
    })),
    ...organization.tags.map((tag) => ({
      key: `tag-${tag.id}`,
      label: tag.name,
      kind: "tag" as const,
    })),
  ];
  if (pills.length <= 5) return pills;
  return [...pills.slice(0, 4), { key: "more", label: `+${pills.length - 4}`, kind: "tag" as const }];
}

function getEditorVisibleContacts(
  link: NonNullable<ReturnType<typeof useEditor>["organizations"][number]["active_people"]>[number],
  personsById: ReturnType<typeof useEditor>["personsById"],
  contactsByPersonId: Map<number, PersonContact[]>,
) {
  const personId = link.person?.id;
  if (!personId) return [];
  const person = personsById.get(personId);
  const personContacts = contactsByPersonId.get(personId) ?? [];
  const explicitContacts = personContacts
    .filter((contact) => contact.value)
    .sort((left, right) => Number(Boolean(right.is_primary)) - Number(Boolean(left.is_primary)));
  if (explicitContacts.length > 0) return explicitContacts;

  const fallbackContacts = [
    ...(person?.email
      ? [{ type: "EMAIL" as const, value: person.email, phone_dial_uri: null, phone_country_calling_code_hint: null, is_primary: true }]
      : []),
    ...(person?.phone
      ? [
          {
            type: "PHONE" as const,
            value: person.phone,
            phone_dial_uri: person.phone_dial_uri,
            phone_country_calling_code_hint: person.phone_country_calling_code_hint,
            is_primary: true,
          },
        ]
      : []),
    ...((link.person?.public_contacts ?? []).map((contact) => ({
      type: contact.type,
      value: contact.value,
      phone_dial_uri: contact.phone_dial_uri,
      phone_country_calling_code_hint: contact.phone_country_calling_code_hint,
      is_primary: contact.is_primary,
    }))),
  ];
  const unique = new Map<string, PersonContact>();
  for (const contact of fallbackContacts) {
    if (!contact.value) continue;
    unique.set(`${contact.type}-${contact.value}`, {
      id: 0,
      type: contact.type as "EMAIL" | "PHONE",
      value: contact.value,
      phone_region_used: null,
      phone_dial_uri: contact.phone_dial_uri,
      phone_country_calling_code_hint: contact.phone_country_calling_code_hint ?? null,
      is_primary: Boolean(contact.is_primary),
      is_public: Boolean("is_public" in contact && contact.is_public),
      created_at: "",
    });
  }
  return [...unique.values()];
}

function getPersonContacts(
  person: ReturnType<typeof useEditor>["persons"][number] | undefined,
  loadedContacts: PersonContact[],
): PersonContact[] {
  if (!person) return [];
  const unique = new Map<number, PersonContact>();
  for (const contact of person.contacts ?? []) unique.set(contact.id, contact);
  for (const contact of loadedContacts) {
    if (contact.person === person.id) unique.set(contact.id, contact);
  }
  return [...unique.values()];
}

function TagSuggestions(props: {
  value: string;
  tags: Array<{ id: number; name: string }>;
  onSelect: (nextValue: string) => void;
}) {
  const { value, tags, onSelect } = props;
  const suggestions = getTagSuggestions(value, tags);
  if (suggestions.length === 0) return null;

  return (
    <div className="tag-suggestions" role="listbox" aria-label="Eksisterende tags">
      {suggestions.map((tag) => (
        <button
          key={tag.id}
          type="button"
          className="mini-pill tag suggestion-chip"
          onClick={() => onSelect(applyTagSuggestion(value, tag.name))}
        >
          {tag.name}
        </button>
      ))}
    </div>
  );
}

function getTagSuggestions(value: string, tags: Array<{ id: number; name: string }>) {
  const parsed = value.split(",");
  const activeTerm = (parsed[parsed.length - 1] ?? "").trim().toLocaleLowerCase("nb");
  const chosen = new Set(
    parsed
      .slice(0, -1)
      .map((item) => item.trim().toLocaleLowerCase("nb"))
      .filter(Boolean),
  );
  if (!activeTerm) return [];
  return tags
    .filter((tag) => !chosen.has(tag.name.toLocaleLowerCase("nb")))
    .filter((tag) => tag.name.toLocaleLowerCase("nb").includes(activeTerm))
    .slice(0, 6);
}

function applyTagSuggestion(currentValue: string, tagName: string) {
  const parts = currentValue
    .split(",")
    .map((item) => item.trim())
    .filter(Boolean);
  if (parts.length === 0) return tagName;
  parts[parts.length - 1] = tagName;
  return parts.join(", ");
}

function matchesOrganizationFilters(input: {
  organization: {
    name: string;
    org_number: string | null;
    email: string | null;
    phone: string | null;
    municipalities: string;
    note: string | null;
    description: string | null;
    tags: Array<{ slug: string; name: string }>;
    categories: Array<{ slug: string; name: string }>;
    subcategories: Array<{ slug: string; name: string }>;
  };
  query: string;
  categorySlug: string;
  subcategorySlug: string;
  tagSlug: string;
  personNames: string[];
}) {
  const { organization, query, categorySlug, subcategorySlug, tagSlug, personNames } = input;
  const normalizedQuery = query.trim().toLowerCase();
  if (categorySlug && !organization.categories.some((category) => category.slug === categorySlug)) {
    return false;
  }
  if (subcategorySlug && !organization.subcategories.some((subcategory) => subcategory.slug === subcategorySlug)) {
    return false;
  }
  if (tagSlug && !organization.tags.some((tag) => tag.slug === tagSlug)) {
    return false;
  }
  if (!normalizedQuery) return true;

  const haystack = [
    organization.name,
    organization.org_number ?? "",
    organization.email ?? "",
    organization.phone ?? "",
    organization.municipalities ?? "",
    organization.note ?? "",
    organization.description ?? "",
    ...organization.tags.map((tag) => tag.name),
    ...organization.categories.map((category) => category.name),
    ...organization.subcategories.map((subcategory) => subcategory.name),
    ...personNames,
  ]
    .join(" ")
    .toLowerCase();

  return haystack.includes(normalizedQuery);
}

function describeEditorFilterState(input: {
  query: string;
  categorySlug: string;
  subcategorySlug: string;
  tagSlug: string;
  entityLabel: string;
}) {
  const { query, categorySlug, subcategorySlug, tagSlug, entityLabel } = input;
  const parts: string[] = [];
  if (query.trim()) parts.push(`søk "${query.trim()}"`);
  if (categorySlug) parts.push(`hovedkategori ${humanizeSlug(categorySlug)}`);
  if (subcategorySlug) parts.push(`underkategori ${humanizeSlug(subcategorySlug)}`);
  if (tagSlug) parts.push(`tag ${humanizeSlug(tagSlug)}`);
  if (parts.length === 0) return null;
  return `Viser ${entityLabel} filtrert på ${parts.join(", ")}.`;
}

function humanizeSlug(value: string) {
  return value.replace(/-/g, " ");
}
