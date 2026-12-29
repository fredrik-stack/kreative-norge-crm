import { ActorArchive } from "./components/ActorArchive";
import { useLayoutEffect, useRef } from "react";
import { editorSearchText } from "./editorTagFilter";
import {ManagedProfilesPage,type ManagedForm} from "./pages/ManagedProfilesPage";
import {getImportV2Context} from "./api";
import {PlaceProfilePage} from "./pages/PlaceProfilePage";
import {getPlaceContext,type PlaceContext} from "./api";
import {ContactProfilePage} from "./pages/ContactProfilePage";
import { AccessManagementPage, pendingAgreement } from "./pages/AccessManagementPage";
import { getManagementContext } from "./api";
import type { AuthSession } from "./api";
import { lazy, Suspense, useEffect, useMemo, useState } from "react";
import {
  Link,
  NavLink,
  Navigate,
  Route,
  RouterProvider,
  Routes,
  createBrowserRouter,
  useLocation,
  useMatch,
  useNavigate,
  useNavigationType,
} from "react-router-dom";
import { AuthGate } from "./components/AuthGate";
import { EditorIcon } from "./components/EditorIcon";
import { ConfirmNavigationModal } from "./components/ConfirmNavigationModal";
import { useUnsavedChangesGuard } from "./hooks/useUnsavedChangesGuard";
import { EditorProvider } from "./context/EditorContext";
import { OrganizationsPage } from "./pages/OrganizationsPage";
import { PeoplePage } from "./pages/PeoplePage";
import { ImportExportPage } from "./pages/ImportExportPage";
import { useEditorData } from "./hooks/useEditorData";
import { filterSubcategoriesForCategory, sortedCategories } from "./editorTaxonomy";

const ImportV2Page=lazy(()=>import("./pages/ImportV2Page").then(module=>({default:module.ImportV2Page})));

export default function App() {
  const router = useMemo(() => createBrowserRouter([{ path: "*", element: <AppShell /> }]), []);
  return <RouterProvider router={router} future={{ v7_startTransition: true }} />;
}

function AppShell() {
  return <AuthGate>{({ username, user, onLogout }) => <EditorShell username={username} user={user} onLogout={onLogout} />}</AuthGate>;
}

function EditorShell({ username, user, onLogout }: { username: string; user: AuthSession["user"]; onLogout: () => void }) {
  const [accessRevision, setAccessRevision] = useState(0);
  const editor = useEditorData(accessRevision);
  const [managedForm,setManagedForm]=useState<ManagedForm|null>(null);
  const managed=editor.managedMode==="shared";
  const [managementEnabled, setManagementEnabled] = useState(false);
  const [pending, setPending] = useState<ReturnType<typeof pendingAgreement>>(null);
  useEffect(() => { let active = true;
    getManagementContext().then(value => {
      if (active) {
        setManagementEnabled(value.enabled);
        setPending(pendingAgreement(value, editor.tenantId));
      }
    }).catch(() => {if (active) setPending(null);});
    return () => {active = false;};
  }, [editor.tenantId, accessRevision]);
  const location = useLocation();
  const navigate = useNavigate();
  const [narrow,setNarrow] = useState(()=>window.innerWidth<=900);
  useEffect(()=>{
    if (!window.matchMedia) return;
    const media = window.matchMedia("(max-width: 900px)");
    const update=()=>setNarrow(media.matches);
    media.addEventListener("change",update);
    update();
    return ()=>media.removeEventListener("change",update);
  },[]);
  const section=useMatch("/:page")?.params.page?.toLowerCase() ?? "";
  const accessRoute = section==="access";
  const query=new URLSearchParams(location.search);
  // Only an assigned review can open by direct link on mobile. All authorization
  // and agreement checks still run. Other import stages remain desktop-only.
  const reviewLink=managed&&section==="import"&&query.get("step")==="review"&&
    /^[1-9]\d*$/.test(query.get("job")??"")&&!query.has("edit");
  const desktopRoute = !reviewLink&&["access","forvaltning","import","import-export","import-v2","export"].includes(section);
  // Keep mounted drafts on resize. A direct link must never start the desktop workflow.
  const visibleDesktop = useRef<string|null>(null);
  const routeKey = location.key+":"+editor.tenantId;
  const desktopPanel=useRef<HTMLDivElement>(null);
  useLayoutEffect(()=>{
    if(!desktopRoute) visibleDesktop.current=null;
    else if(!narrow) visibleDesktop.current=routeKey;
    else desktopPanel.current?.querySelectorAll<HTMLDialogElement>("dialog[open]").forEach(d=>d.close());
  },[desktopRoute,narrow,routeKey]);
  const canArchive=Boolean(editor.tenantId && editor.canWrite && (managed||editor.managedMode==="legacy"));
  const django=editor.managedMode==="legacy" && user?.can_access_admin;
  const admin=managementEnabled || canArchive || django;
  const invitation = pending?.tenantId === editor.tenantId && !accessRoute ? pending : null;
  const waitingForAgreement = invitation && editor.managedMode === "blocked";
  const mobileAgreement=narrow && pending?.tenantId===editor.tenantId && !!pending;
  const paused=narrow && (desktopRoute||mobileAgreement);
  const mountRoutes=!paused || (desktopRoute && visibleDesktop.current===routeKey);
  const [placeState,setPlaceState]=useState<{tenant:number;context:PlaceContext}|null>(null);
  useEffect(()=>{let active=true;setPlaceState(null);if(editor.tenantId)void getPlaceContext(editor.tenantId).then(context=>{if(active&&editor.tenantId)setPlaceState({tenant:editor.tenantId,context});}).catch(()=>{});return()=>{active=false;};},[editor.tenantId,accessRevision]);
  const placeEnabled=placeState?.tenant===editor.tenantId&&placeState?.context.enabled===true;
  const placeRoute=/^\/(organizations|people)\/\d+\/places$/.test(location.pathname);
  const [importTenant,setImportTenant]=useState<number|null>(null);
  useEffect(()=>{let active=true;setImportTenant(null);if(editor.tenantId)void getImportV2Context(editor.tenantId).then(c=>{if(active&&c.enabled)setImportTenant(editor.tenantId);}).catch(()=>{});return()=>{active=false;};},[editor.tenantId,accessRevision]);
  const importEnabled=(managed||editor.managedMode==="legacy")&&importTenant===editor.tenantId&&importTenant!==null;
  const canExport=editor.canImportExport||(managed&&editor.canWrite);
  const importRoute=section==="import-v2"||(managed&&section==="import");
  const importWorkspace=importEnabled&&editor.tenantId?<Suspense fallback={<p role="status">Henter Import …</p>}>
    <ImportV2Page key={`import:${editor.tenantId}`} tenantId={editor.tenantId} userId={user?.id??null} register={setManagedForm}
      reviewOnly={narrow&&reviewLink}/>
  </Suspense>:<p role="status">Import er ikke aktivert eller tilgangen er uavklart.</p>;
  const importRedirect=<Navigate replace to={{pathname:"/import",search:location.search,hash:location.hash}}/>;
  const formManaged=managed||placeRoute||importRoute;
  const profilePath=/^\/(organizations|people)\/\d+$/.test(location.pathname)?location.pathname:null;

  const isOrganizationsOverview = location.pathname === "/organizations" || location.pathname === "/";
  const isPeopleOverview = location.pathname === "/people";
  const onOverviewPage = isOrganizationsOverview || isPeopleOverview;
  const onPeoplePage = location.pathname.startsWith("/people");
  const onOrganizationsPage = location.pathname.startsWith("/organizations");
  const [overviewTagQuery, setOverviewTagQuery] = useState("");
  const [tagSearchFocused, setTagSearchFocused] = useState(false);
  const [tagChoiceIsExplicit, setTagChoiceIsExplicit] = useState(false);
  const overviewEntityLabel = isPeopleOverview ? "personer" : "aktører";
  const overviewSubs=filterSubcategoriesForCategory(editor.subcategories,editor.overviewCategorySlug);
  const overviewFilterSummary = buildEditorOverviewFilterSummary({
    entityLabel: overviewEntityLabel,
    query: editor.overviewQuery,
    categorySlug: editor.overviewCategorySlug,
    subcategorySlug: editor.overviewSubcategorySlug,
    tagLabel: editor.overviewTagLabel,
  });
  const dirtySummary = useMemo(() => {
    const items: string[] = [];
    if (onOrganizationsPage && editor.organizationHasUnsavedChanges) items.push("Aktørskjema");
    if (onPeoplePage && editor.personDraftHasUnsavedChanges) items.push("Personskjema");
    if (onPeoplePage && editor.contactDraftHasUnsavedChanges) items.push("Ny kontakt (ikke lagret)");
    return items;
  }, [
    editor.contactDraftHasUnsavedChanges,
    editor.organizationHasUnsavedChanges,
    editor.personDraftHasUnsavedChanges,
    onOrganizationsPage,
    onPeoplePage,
  ]);
  const unsavedGuard = useUnsavedChangesGuard({
    hasUnsavedChanges: formManaged ? Boolean(managedForm?.dirty) : onPeoplePage
      ? editor.peopleHasUnsavedChanges
      : onOrganizationsPage
        ? editor.organizationHasUnsavedChanges
        : editor.hasUnsavedChanges,
    tenants: editor.tenants,
    dirtySummary:formManaged?[importRoute?"Importutkast":"Profilskjema"]:dirtySummary,
    applyTenantSelection: editor.applyTenantSelection,
    saveAllPendingChanges: formManaged ? managedForm?.save??(async()=>false) : editor.saveAllPendingChanges,
    discardAllPendingChanges: formManaged ? managedForm?.discard??(()=>{}) : editor.discardAllPendingChanges,
    isSaving: Boolean(managedForm?.saving)||editor.editorialTagsSaving || editor.saveState === "saving" || editor.personSaveState === "saving" || editor.organizationDeleting,
  });

  // A blocked Link has no effect on filters until the router actually commits it.
  // A later Back to the same history entry is a normal return, not a new reset.
  const navigationType = useNavigationType();
  useEffect(() => {
    if (navigationType !== "POP" && location.state?.editorHome && location.pathname === "/organizations") {
      resetOverviewFilters();
      window.scrollTo(0, 0);
    }
  }, [location.key, navigationType]);

  useEffect(() => {
    if (!narrow && editor.tenantDataLoaded && editor.managedMode==="legacy" && !editor.canImportExport && ["import","export","import-export"].includes(section)) {
      navigate("/organizations", { replace: true });
    }
  }, [narrow,editor.managedMode, editor.canImportExport, editor.tenantDataLoaded, section, navigate]);

  useEffect(() => {
    setOverviewTagQuery("");
    setTagSearchFocused(false);
    setTagChoiceIsExplicit(false);
  }, [editor.tenantId]);

  useEffect(() => {
    if (tagChoiceIsExplicit) return;
    const raw = editorSearchText(overviewTagQuery);
    const matches = editor.overviewTagChoices.filter(tag => editorSearchText(tag.name) === raw);
    editor.setOverviewTagKey(matches.length === 1 ? matches[0].key : "");
  }, [overviewTagQuery, editor.overviewTagChoices, editor.setOverviewTagKey, tagChoiceIsExplicit]);

  const overviewTagSuggestions = useMemo(() => {
    const query = editorSearchText(overviewTagQuery);
    if (!query) return [];
    return editor.overviewTagChoices
      .filter(tag => editorSearchText(tag.name).includes(query))
      .slice(0, 8);
  }, [overviewTagQuery, editor.overviewTagChoices]);
  function resetOverviewFilters() {
    setOverviewTagQuery("");
    setTagSearchFocused(false);
    setTagChoiceIsExplicit(false);
    editor.resetOverviewFilters();
  }
  const initials = (user?.display_name || username).split(/\s+/).map(part => part[0]).slice(0, 2).join("").toUpperCase();

  return (
    <div className="app-shell editor-shell compact-editor">
      <aside className="editor-sidebar" aria-label="Editor-meny">
        <header className="editor-brand-header">
          <Link to="/organizations" state={{ editorHome: true }} className="editor-brand"><strong><svg aria-hidden="true" viewBox="0 0 190 52" preserveAspectRatio="none">
            <path d="M103 9 C48 3 3 5 3 22 C3 48 68 46 111 48 C159 50 187 46 187 32 C187 5 160 8 89 3"/>
          </svg>Editor CRM</strong></Link>
          <div className="editor-mobile-session"><span className="user-initials" aria-hidden="true">{initials}</span><button type="button" className="editor-logout-icon" aria-label="Logg ut" title="Logg ut" onClick={() => unsavedGuard.requestAction("Logg ut", onLogout)}><EditorIcon name="logout" /></button></div>
        </header>
        <nav className={`editor-nav${canExport ? "" : " read-only-nav"}${managementEnabled ? " has-access" : ""}`} aria-label="Hovednavigasjon">
          <NavLink to="/organizations" className={({isActive}) => `nav-link ${isActive ? "active" : ""}`}><EditorIcon name="actors" />Aktører</NavLink>
          <NavLink to="/people" className={({isActive}) => `nav-link ${isActive ? "active" : ""}`}><EditorIcon name="people" />Personer</NavLink>
          {!narrow && <>
          {importEnabled?<NavLink to={managed?"/import":"/import-v2"} className={({isActive})=>`nav-link ${isActive?"active":""}`}><EditorIcon name="import" />{managed?"Import":"Import 2.0"}</NavLink>:null}
          {editor.canImportExport ? (
            <NavLink to="/import" className={({isActive}) => `nav-link ${isActive || location.pathname === "/import-export" ? "active" : ""}`}><EditorIcon name="import" />Import</NavLink>
          ) : null}
          {canExport ? (
            <NavLink to="/export" className={({isActive}) => `nav-link ${isActive ? "active" : ""}`}><EditorIcon name="export" />Eksport</NavLink>
          ) : null}
          {admin && <NavLink to="/forvaltning" className={({isActive})=>isActive||accessRoute?"nav-link active":"nav-link"}><EditorIcon name="admin"/>Admin</NavLink>}
          </>}
          <button type="button" className="nav-link nav-unavailable" disabled title="Kart er ikke tilgjengelig ennå"><EditorIcon name="map" />Kart</button>
        </nav>
        <div className="editor-user-panel">
          <div className="editor-user-heading"><span className="user-initials" aria-hidden="true">{initials}</span><div><strong>{user?.display_name || username}</strong>{user?.is_superuser ? <small>Plattform-superbruker</small> : null}<small>{({superadmin:"Superadmin",gruppeadmin:"Gruppeadmin",redigerer:"Redigerer",leser:"Leser"} as Record<string,string>)[editor.currentTenantRole ?? ""] ?? "Ingen tenanttilgang"} i aktivt kontor</small></div></div>
          <label className="field-label" htmlFor="tenant-select">Aktivt Musikkontor</label>
          <select id="tenant-select" value={editor.tenantId ?? ""} onChange={event => unsavedGuard.requestTenantSelection(Number(event.target.value) || null)}>
            {editor.tenants.length === 0 ? <option value="">Ingen kontor</option> : null}
            {editor.tenants.map(tenant => <option key={tenant.id} value={tenant.id}>{tenant.name}</option>)}
          </select>
          <button type="button" className="table-link logout-button" onClick={() => unsavedGuard.requestAction("Logg ut", onLogout)}>Logg ut</button>
        </div>
      </aside>
      <div className="editor-main">
      {paused && <section className="access-invitation" role="status">
        {mobileAgreement ? "Les og godta gjeldende delingsavtale på en datamaskin før du bruker Editor på mobil."
          : "Åpne denne siden på en datamaskin for å fortsette."}
      </section>}
      {!narrow && invitation &&
        <section className="access-invitation" aria-label="Delingsavtale">
          <div><strong>Les delingsavtalen for {invitation.office}</strong>
            <p>For å bruke delte profiler må du først akseptere versjon {invitation.version} med kontoen {username}.</p>
          </div>
          <Link className="primary-button" to="/access">Se delingsavtalen</Link>
        </section>}
      {!paused && onOverviewPage && editor.managedMode==="legacy" ? <section className="overview-tools" aria-label={isPeopleOverview ? "Søk og filtrer personer" : "Søk og filtrer aktører"}>
          {onOverviewPage ? (
            <div className="hero-controls">
              <input
                className="search-input"
                type="search"
                aria-label={isPeopleOverview ? "Søk personer" : "Søk aktører"}
                placeholder={isPeopleOverview ? "Søk personer, aktører, kontaktinfo eller sted" : "Søk navn, sted, kategori eller tag"}
                value={editor.overviewQuery}
                onChange={(e) => editor.setOverviewQuery(e.target.value)}
              />
              <div className="hero-filter-grid">
                <select
                  aria-label="Hovedkategori"
                  className="overview-select"
                  value={editor.overviewCategorySlug}
                  onChange={(e) => {
                    editor.setOverviewCategorySlug(e.target.value);
                    editor.setOverviewSubcategorySlug("");
                  }}
                >
                  <option value="">Velg hovedkategori</option>
                  <option value="none">Ingen hovedkategori</option>
                  {sortedCategories(editor.categories).map((category) => (
                    <option key={category.id} value={category.slug}>
                      {category.name}
                    </option>
                  ))}
                </select>
                <select
                  className="overview-select"
                  aria-label="Underkategori"
                  value={editor.overviewSubcategorySlug}
                  onChange={(e) => editor.setOverviewSubcategorySlug(e.target.value)}
                  disabled={!overviewSubs.length}
                >
                  <option value="">
                    Velg underkategori
                  </option>
                  {overviewSubs.map((subcategory) => (
                    <option key={subcategory.id} value={subcategory.slug}>
                      {subcategory.name}
                    </option>
                  ))}
                </select>
                <div className="overview-tag-search" onBlur={event => {
                  if (!event.currentTarget.contains(event.relatedTarget)) setTagSearchFocused(false);
                }}>
                  <input
                    className="search-input"
                    value={overviewTagQuery}
                    aria-label="Søk tag"
                    disabled={!editor.tenantDataLoaded || editor.tenantDataLoading || Boolean(editor.tenantDataError)}
                    placeholder="Søk tag"
                    onFocus={() => setTagSearchFocused(true)}
                    onChange={(e) => {
                      const nextValue = e.target.value;
                      setTagSearchFocused(true);
                      setOverviewTagQuery(nextValue);
                      setTagChoiceIsExplicit(false);
                    }}
                  />
                  {tagSearchFocused && overviewTagSuggestions.length > 0 ? (
                    <div className="overview-tag-suggestions" role="listbox" aria-label="Tag-forslag">
                      {overviewTagSuggestions.map((tag) => (
                        <button
                          key={tag.key}
                          type="button"
                          className="overview-tag-suggestion"
                          onMouseDown={(event) => event.preventDefault()}
                          onClick={() => {
                            setOverviewTagQuery(tag.name);
                            setTagChoiceIsExplicit(true);
                            editor.setOverviewTagKey(tag.key);
                            setTagSearchFocused(false);
                          }}
                        >
                          <span>{tag.name}</span>
                          <span className={`mini-pill ${tag.kind === "internal" ? "internal-tag" : "tag"}`}>{tag.kind === "internal" ? "Intern tag" : "Tag"}</span>
                        </button>
                      ))}
                    </div>
                  ) : null}
                </div>
              </div>
              {overviewFilterSummary ? <div className="filter-summary">{overviewFilterSummary}</div> : null}
              <div className="hero-actions">
                {editor.canWrite ? (
                  <button
                    type="button"
                    className="primary-button"
                    onClick={() => {
                      if (isPeopleOverview) {
                        editor.startNewPerson();
                        editor.setSelectedPersonId("new");
                        navigate("/people/new");
                        return;
                      }
                      editor.setSelectedOrgId("new");
                      navigate("/organizations/new");
                    }}
                  >
                    {isPeopleOverview ? "Ny person" : "Ny aktør"}
                  </button>
                ) : null}
                <button type="button" className="ghost-button" onClick={resetOverviewFilters}>
                  Nullstill filtre
                </button>
              </div>
            </div>
          ) : null}

      </section> : null}

      {!paused && editor.error && !accessRoute && !waitingForAgreement ? <div className="banner error">{editor.error}</div> : null}

      {!paused&&placeEnabled&&profilePath&&(!managed||(onPeoplePage&&(!editor.contactJourney||!editor.canWrite)))?<Link className="ghost-button place-profile-link" to={`${profilePath}/places`}>Se og rediger steder</Link>:null}
      <EditorProvider value={editor}>
        <div ref={desktopPanel} hidden={paused} className="editor-workspace">
        {mountRoutes && !(waitingForAgreement && onOverviewPage) && <Routes>
          <Route path="/forvaltning" element={<main className="panel editor-administration">
            <h1>Admin</h1>
            {managementEnabled && <Link className="table-link" to="/access">Tilgang og avtale</Link>}
            {!paused && canArchive && editor.tenantId && <ActorArchive key={editor.tenantId} tenantId={editor.tenantId}
              onRestored={async()=>{if(!managed)await editor.reloadAfterArchive();navigate("/organizations");}}/>}
            {django && <a href="/admin/" className="table-link">Logg inn i Django</a>}
            {!admin && <p role="status">Ingen administrative valg er tilgjengelige.</p>}
          </main>}/>
          <Route path="/organizations/:orgId/places" element={placeEnabled&&editor.tenantId?<PlaceProfilePage key={`place-org:${editor.tenantId}:${location.pathname}`} tenantId={editor.tenantId} entity="organization" register={setManagedForm}/>:<p role="status">Stedshåndtering er ikke aktivert eller tilgangen er uavklart.</p>}/>
          <Route path="/people/:personId/places" element={placeEnabled&&editor.tenantId?<PlaceProfilePage key={`place-person:${editor.tenantId}:${location.pathname}`} tenantId={editor.tenantId} entity="person" register={setManagedForm}/>:<p role="status">Stedshåndtering er ikke aktivert eller tilgangen er uavklart.</p>}/>
          <Route path="/access" element={<AccessManagementPage key={username} username={username} userId={user?.id}
            tenantId={editor.tenantId} onAccessChanged={() => setAccessRevision(n => n + 1)} />} />
          <Route path="/" element={<Navigate to="/organizations" replace />} />
          <Route path="/organizations" element={editor.managedMode==="checking"||editor.managedMode==="blocked"?<p role="status">{editor.managedMode==="checking"?"Kontrollerer profiltilgang…":"Profiltilgangen er midlertidig utilgjengelig."}</p>:managed&&editor.tenantId?<ManagedProfilesPage key={`org:${editor.tenantId}`} tenantId={editor.tenantId} entity="organization" register={setManagedForm} contactJourney={editor.contactJourney}/>:<OrganizationsPage />} />
          <Route path="/organizations/:orgId" element={editor.managedMode==="checking"||editor.managedMode==="blocked"?<p role="status">{editor.managedMode==="checking"?"Kontrollerer profiltilgang…":"Profiltilgangen er midlertidig utilgjengelig."}</p>:managed&&editor.tenantId?<ManagedProfilesPage key={`org:${editor.tenantId}`} tenantId={editor.tenantId} entity="organization" register={setManagedForm} contactJourney={editor.contactJourney}/>:<OrganizationsPage />} />
          <Route path="/people" element={editor.managedMode==="checking"||editor.managedMode==="blocked"?<p role="status">{editor.managedMode==="checking"?"Kontrollerer profiltilgang…":"Profiltilgangen er midlertidig utilgjengelig."}</p>:managed&&editor.tenantId?<ManagedProfilesPage key={`person:${editor.tenantId}`} tenantId={editor.tenantId} entity="person" register={setManagedForm} contactJourney={editor.contactJourney}/>:<PeoplePage />} />
          <Route path="/people/:personId/contacts" element={managed&&editor.tenantId&&editor.contactJourney?<ContactProfilePage key={`contacts:${editor.tenantId}:${location.pathname}:${location.search}`} tenantId={editor.tenantId} register={setManagedForm}/>:<p role="status">Kontaktredigering er ikke aktivert.</p>} />
          <Route path="/organizations/:orgId/contacts/new" element={managed&&editor.tenantId&&editor.contactJourney?<ContactProfilePage key={`new-contact:${editor.tenantId}:${location.pathname}`} tenantId={editor.tenantId} register={setManagedForm}/>:<p role="status">Kontaktredigering er ikke aktivert.</p>} />
          <Route path="/people/:personId" element={editor.managedMode==="checking"||editor.managedMode==="blocked"?<p role="status">{editor.managedMode==="checking"?"Kontrollerer profiltilgang…":"Profiltilgangen er midlertidig utilgjengelig."}</p>:managed&&editor.tenantId?<ManagedProfilesPage key={`person:${editor.tenantId}`} tenantId={editor.tenantId} entity="person" register={setManagedForm} contactJourney={editor.contactJourney}/>:<PeoplePage />} />
          <Route path="/import-v2" element={managed?importRedirect:importWorkspace}/>
          <Route path="/import-export" element={managed?importRedirect:editor.canImportExport?<ImportExportPage mode="import"/>:null}/>
          <Route path="/import" element={managed?importWorkspace:editor.canImportExport?<ImportExportPage mode="import"/>:null}/>
          <Route path="/export" element={canExport?<ImportExportPage key={`export:${editor.tenantId}:${managed}`} mode="export"/>:null}/>
        </Routes>}
        </div>
      </EditorProvider>

      </div>
      <ConfirmNavigationModal {...unsavedGuard.modal} canSaveAndContinue={!paused && unsavedGuard.modal.canSaveAndContinue} />
    </div>
  );
}

function buildEditorOverviewFilterSummary(input: {
  entityLabel: string;
  query: string;
  categorySlug: string;
  subcategorySlug: string;
  tagLabel: string;
}): string | null {
  const { entityLabel, query, categorySlug, subcategorySlug, tagLabel } = input;
  const parts: string[] = [];
  if (query.trim()) parts.push(`søk "${query.trim()}"`);
  if (categorySlug==="none") parts.push("ingen hovedkategori");
  else if (categorySlug) parts.push(`hovedkategori ${humanizeSlug(categorySlug)}`);
  if (subcategorySlug) parts.push(`underkategori ${humanizeSlug(subcategorySlug)}`);
  if (tagLabel) parts.push(tagLabel);
  if (parts.length === 0) return null;
  return `Viser ${entityLabel} filtrert på ${parts.join(", ")}.`;
}

function humanizeSlug(value: string) {
  return value.replace(/-/g, " ");
}
