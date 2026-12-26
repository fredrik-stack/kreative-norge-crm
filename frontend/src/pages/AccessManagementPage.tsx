import { useEffect, useLayoutEffect, useRef, useState } from "react";
import "./AccessManagementPage.css";
import {
  ApiError, getSession, getManagementContext, getManagedMemberships, saveManagedMembership,
  publishSharingAgreement, acceptSharingAgreement, revokeSharingAcceptance,
  type ManagementContext, type ManagementMembership,
} from "../api";

const roles = ["leser", "redigerer", "gruppeadmin", "superadmin"];
const emptyMember: ManagementMembership = {username: "", role: "leser", is_active: true, expected_updated_at: null};

type Member = ManagementContext["memberships"][number];
type Agreement = NonNullable<Member["agreement"]>;
type Props = {
  username: string;
  userId?: number;
  tenantId: number | null;
  onAccessChanged?: () => void;
};

export function pendingAgreement(context: ManagementContext, tenantId: number | null) {
  if (!context.enabled) return null;
  const active = context.memberships.find(m => m.tenant_id === tenantId);
  const agreement = active?.agreement;
  if (!active || !agreement || acceptedByUser(context, active.domain_id, agreement.id)) return null;
  return {tenantId, office: active.tenant_name, version: agreement.version};
}

function acceptedByUser(context: ManagementContext, domain: number, id: number) {
  return context.acceptances.some(a => !a.revoked && a.domain_id === domain && a.agreement_id === id);
}

function sameVersion(a: Agreement | null, b: Agreement | null) {
  return a?.id === b?.id && a?.version === b?.version && a?.text === b?.text && a?.effective_at === b?.effective_at;
}

export function AccessManagementPage({username, userId, tenantId, onAccessChanged}: Props) {
  const [context, setContext] = useState<ManagementContext | null>(null);
  const [error, setError] = useState("");
  const [message, setMessage] = useState("");
  const [busy, setBusy] = useState(false);
  const [showManagement, setShowManagement] = useState(false);
  const [generation, setGeneration] = useState(0);
  const saving = useRef(false);
  // Invalidate the pending account check even when switching away and back.
  const scope = useRef(0);
  useLayoutEffect(() => () => {scope.current += 1;}, [tenantId, username, userId]);
  useEffect(() => {
    let active = true;
    getManagementContext().then(value => {if (active) setContext(value);})
      .catch(() => {if (active) setError("Kunne ikke hente tilgangsstatus.");});
    return () => {active = false;};
  }, []);
  async function run(action?: () => Promise<unknown>) {
    if (saving.current) return;
    const submittedScope = scope.current;
    saving.current = true;
    setBusy(true); setError(""); setMessage("");
    try {
      if (userId !== undefined) {
        const session = await getSession();
        if (!session.authenticated || session.user?.id !== userId || session.user.username !== username) {
          setError("Kontoen er endret. Last inn Editor på nytt før du fortsetter.");
          return;
        }
      }
      if (submittedScope !== scope.current) {
        setError("Aktivt kontor er endret. Hent status på nytt før du fortsetter.");
        return;
      }
      if (action) await action();
      const updated = await getManagementContext();
      setContext(updated);
      setGeneration(n => n + 1);
      setMessage(action ? "Endringen er registrert." : "Tilgangsstatusen er oppdatert.");
      onAccessChanged?.();
    } catch (e) {
      const code = e instanceof ApiError ? (e.data as {code?: string})?.code : null;
      setError(action ? "Handlingen ble ikke bekreftet" + (code ? " (" + code + ")" : "") +
        ". Hent status på nytt før et nytt forsøk." : "Kunne ikke hente tilgangsstatus.");
    } finally { saving.current = false; setBusy(false); }
  }
  const reload = <button className="ghost-button" type="button" disabled={busy}
    onClick={() => void run()}>Hent status på nytt</button>;
  if (!context) return <section className="panel access-management-page"><h1>Tilgang og avtale</h1>
    {error ? <><p role="alert">{error}</p>{reload}</> : <p>Henter status…</p>}</section>;
  if (!context.enabled) return <section className="panel access-management-page"><h1>Tilgang og avtale</h1><p>Tilgangsforvaltning er ikke aktivert.</p></section>;

  const active = context.memberships.find(m => m.tenant_id === tenantId);
  const domains = new Map<number, Member[]>();
  if (active) domains.set(active.domain_id, []);
  for (const member of context.memberships) {
    const group = domains.get(member.domain_id) ?? [];
    group.push(member);
    domains.set(member.domain_id, group);
  }
  const disabled = busy || !!error;
  const hasManagement = context.grants.length > 0;
  const multipleRoles = context.memberships.length > 0 || context.grants.length > 1;
  return <section className="panel access-management-page">
    <header className="access-heading">
      <div><h1>Tilgang og avtale</h1>
        <div>Konto <strong>{username}</strong>{active && <> · Aktivt kontor <strong>{active.tenant_name}</strong></>}</div>
      </div>
      {reload}
    </header>
    {error && <p role="alert">{error}</p>}{message && <p role="status">{message}</p>}
    {Array.from(domains, ([domain, members]) => {
      const agreement = members[0].agreement;
      const current = active?.domain_id === domain ? active : undefined;
      const consistent = members.every(m => sameVersion(m.agreement, agreement));
      const accepted = agreement && acceptedByUser(context, domain, agreement.id);
      return <section key={domain} className="panel access-agreement">
        <h2>Delingsavtale{domains.size > 1 && " – " + members[0].tenant_name}</h2>
        <p>Gjelder for {members.map(m => m.tenant_name).join(", ")}.</p>
        {!consistent ? <p role="alert">Avtaleversjonene stemmer ikke overens. Hent status på nytt.</p>
          : !agreement ? <p>Ingen gjeldende avtale.</p>
          : <AgreementAcceptance key={[username, tenantId, agreement.id, generation].join("/")}
              agreement={agreement} accepted={!!accepted} busy={disabled} office={current?.tenant_name}
              accept={() => current ? run(() => acceptSharingAgreement(domain, current.tenant_id, agreement.id)) : Promise.resolve()}/>}
      </section>;
    })}
    {context.acceptances.filter(a => !a.revoked).map(a => <p key={a.id}>
      Egen aksept, domene {a.domain_id}, versjon {a.version}. <button className="ghost-button" type="button" disabled={disabled}
        onClick={() => void run(() => revokeSharingAcceptance(a.id))}>Tilbakekall min aksept</button>
    </p>)}
    {hasManagement && multipleRoles && <button type="button" className="ghost-button access-admin-toggle"
      disabled={busy} aria-expanded={showManagement} onClick={() => setShowManagement(v => !v)}>
      {showManagement ? "Skjul forvaltning" : "Vis medlemskap og forvaltning"}</button>}
    {(!multipleRoles || showManagement) && <>
      {context.grants.filter(g => g.action === "manage_tenant_memberships" && g.tenant_id).map(g =>
        <Memberships key={g.domain_id + "-" + g.tenant_id} domain={g.domain_id} tenant={g.tenant_id!} name={g.tenant_name || ""}
          username={username} run={run} busy={disabled} />)}
      {context.published_agreements.map(a => <details key={a.id}>
        <summary>Publisert i domene {a.domain_id}, versjon {a.version}, gjelder fra {a.effective_at}</summary>
        <p>Juridisk referanse: {a.legal_approval_reference}</p>
        {domains.get(a.domain_id)?.every(m => sameVersion(m.agreement, a))
          ? <p>Avtaleteksten står under Delingsavtale.</p>
          : <pre className="agreement-text">{a.text}</pre>}
      </details>)}
      {context.grants.filter(g => g.action === "publish_sharing_agreement").map(g =>
        <Publication key={g.domain_id} domain={g.domain_id} name={g.domain_name} run={run} busy={disabled} />)}
    </>}
  </section>;
}

function AgreementAcceptance({agreement, office, accepted, busy, accept}: {
  agreement: Agreement; office?: string; accepted: boolean; busy: boolean; accept: () => Promise<void>;
}) {
  const [confirmed, setConfirmed] = useState(false);
  return <>
    <p className="agreement-status"><strong>Versjon {agreement.version}</strong> · {accepted
      ? "Du har akseptert denne versjonen." : "Du har ikke akseptert denne versjonen."}</p>
    <pre className="agreement-text">{agreement.text}</pre>
    {!accepted && (office ? <>
      <label className="access-check"><input type="checkbox" checked={confirmed} disabled={busy}
        onChange={e => setConfirmed(e.target.checked)} />
        Jeg har lest og aksepterer denne avtaleversjonen for alle kontorene ovenfor.</label>
      <button className="primary-button" type="button" disabled={busy || !confirmed}
        onClick={() => void accept()}>Aksepter delingsavtalen</button>
    </> : <p>Velg et av disse kontorene som aktivt kontor for å akseptere avtalen.</p>)}
  </>;
}

type Runner = (action: () => Promise<unknown>) => Promise<void>;
function Memberships({domain, tenant, name, username, run, busy}: {
  domain: number; tenant: number; name: string; username: string; run: Runner; busy: boolean;
}) {
  const [rows, setRows] = useState<ManagementMembership[]>([]);
  const [draft, setDraft] = useState<ManagementMembership>(emptyMember);
  const [loaded, setLoaded] = useState(false);
  const reload = async () => {setRows(await getManagedMemberships(domain, tenant)); setLoaded(true);};
  const [failed, setFailed] = useState(false);
  useEffect(() => {
    let active = true;
    getManagedMemberships(domain, tenant).then(data => {
      if (active) { setRows(data); setLoaded(true); }
    }).catch(() => {if (active) setFailed(true);});
    return () => {active = false;};
  }, [domain, tenant]);
  return <section className="panel"><h2>Medlemskap – {name}</h2>
    <p>Rollen bestemmer hvilke handlinger medlemmet kan utføre på dette kontoret.</p>
    {failed && <p role="alert">Kunne ikke hente medlemskap.</p>}
    <button className="ghost-button" type="button" disabled={busy} onClick={() => void reload().then(() => setFailed(false)).catch(() => setFailed(true))}>Hent medlemskap på nytt</button>
    <ul>{rows.map(row => <li key={row.username}>{row.username}: {row.role}, {row.is_active ? "aktiv" : "inaktiv"} <button
      type="button" disabled={busy || row.username === username} onClick={() => setDraft(row)}>Endre medlemskap</button></li>)}</ul>
    <form onSubmit={e => {e.preventDefault(); void run(async () => {
      await saveManagedMembership(domain, tenant, draft); await reload(); setDraft(emptyMember);
    });}}>
      <label>Eksisterende brukernavn<input required value={draft.username} readOnly={draft.expected_updated_at !== null}
        onChange={e => setDraft({...draft, username: e.target.value})} /></label>
      <label>Medlemsrolle<select value={draft.role} onChange={e => setDraft({...draft, role: e.target.value})}>
        {roles.map(role => <option key={role} value={role}>{role}</option>)}</select></label>
      <label className="access-check"><input type="checkbox" checked={draft.is_active} onChange={e => setDraft({...draft, is_active: e.target.checked})} />Aktivt medlemskap</label>
      <button className="primary-button" disabled={busy || !loaded || draft.username === username}>Lagre medlemskap</button>
      <button className="ghost-button" type="button" disabled={busy} onClick={() => setDraft(emptyMember)}>Nytt medlemskap</button>
    </form>
  </section>;
}

function Publication({domain, name, run, busy}: {domain: number; name: string; run: Runner; busy: boolean}) {
  const [version, setVersion] = useState(1);
  const [text, setText] = useState("");
  const [effective, setEffective] = useState("");
  const [reference, setReference] = useState("");
  const [confirmed, setConfirmed] = useState(false);
  return <section className="panel"><h2>Publiser avtale – {name}</h2>
    <p>Publiseringsfullmakt gir ikke juridisk godkjenningsmyndighet. Versjonen er uforanderlig etter publisering.</p>
    <form onSubmit={e => {e.preventDefault(); void run(async () => {
      await publishSharingAgreement(domain, {version, text, effective_at: new Date(effective).toISOString(), legal_approval_reference: reference, approved: confirmed});
      setConfirmed(false);
    });}}>
      <label>Versjon<input type="number" min="1" required value={version} onChange={e => setVersion(Number(e.target.value))} /></label>
      <label>Godkjent avtaletekst<textarea required value={text} onChange={e => {setText(e.target.value); setConfirmed(false);}} /></label>
      <label>Gjelder fra (lokal tid)<input type="datetime-local" required value={effective} onChange={e => setEffective(e.target.value)} /></label>
      <label>Referanse til juridisk godkjenning<input required maxLength={200} value={reference} onChange={e => {setReference(e.target.value); setConfirmed(false);}} /></label>
      <label className="access-check"><input type="checkbox" required checked={confirmed} onChange={e => setConfirmed(e.target.checked)} />
        Teksten er godkjent av MUSIKKONTORET AS eller formelt bemyndiget representant.</label>
      <button className="primary-button" disabled={busy || !confirmed}>Publiser godkjent versjon</button>
    </form>
  </section>;
}
