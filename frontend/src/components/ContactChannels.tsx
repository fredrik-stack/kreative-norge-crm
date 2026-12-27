import type { OrganizationPersonNested, Person, PersonContact } from "../types";
import { EditorIcon } from "./EditorIcon";
import { PhoneLink } from "./PhoneLink";

type Channel = {preference?:number} & Pick<PersonContact, "type" | "value" | "phone_dial_uri"> &
  Partial<Pick<PersonContact, "phone_country_calling_code_hint" | "is_primary" | "is_public">>;

/** Prefer the authorized contact rows. Older profiles can have a primary field without a corresponding row. */
export function contactChannels(person?: Person, nested?: OrganizationPersonNested["person"]): Channel[] {
  const rows: Channel[] = (person?.contacts ?? []).filter(channel => channel.value);
  if (person?.email && !rows.some(row => row.type === "EMAIL" && row.value === person.email)) {
    rows.push({ type: "EMAIL", value: person.email, phone_dial_uri: null, is_primary: true });
  }
  if (person?.phone && !rows.some(row => row.type === "PHONE" && row.value === person.phone)) {
    // The profile dial URI is computed from its primary contact row. Never
    // apply that link to a different, older phone value on the profile.
    const otherPrimary = rows.some(row => row.type === "PHONE" && row.is_primary);
    rows.push({ type: "PHONE", value: person.phone, phone_dial_uri: otherPrimary ? null : person.phone_dial_uri,
      phone_country_calling_code_hint: otherPrimary ? null : person.phone_country_calling_code_hint, is_primary: true });
  }
  for (const item of person?.contacts?.length ? [] : nested?.public_contacts ?? []) {
    if (!item.value || (item.type !== "EMAIL" && item.type !== "PHONE")) continue;
    if (rows.some(row => row.type === item.type && row.value === item.value)) continue;
    rows.push({ ...item, type: item.type, is_public: true });
  }
  return rows.sort(channelOrder);
}

function channelOrder(a: Channel, b: Channel) {
  if (a.type === "EMAIL" && b.type === "EMAIL") {
    const rank = (channel:Channel) => (channel.preference ?? -1) >= 0 ? channel.preference! : Number.MAX_SAFE_INTEGER;
    if (rank(a)!==rank(b)) return rank(a)-rank(b);
  }
  return a.type !== b.type ? (a.type === "EMAIL" ? -1 : 1)
    : Number(!!b.is_primary) - Number(!!a.is_primary);
}

export function ContactChannels({ person, nested, channels, showVisibility = false }: {
  channels?: Channel[];
  person?: Person;
  nested?: OrganizationPersonNested["person"];
  showVisibility?: boolean;
}) {
  const rows = channels ? [...channels].sort(channelOrder) : contactChannels(person, nested);
  if (!rows.length) return <span className="meta">Ingen kontaktinfo</span>;
  return <div className="contact-channels">
    {rows.map((row, index) => <span key={index} className="editor-contact-chip">
      <EditorIcon name={row.type === "EMAIL" ? "email" : "phone"} />
      {row.type === "EMAIL" ? <a href={`mailto:${row.value}`}>{row.value}</a> :
        <PhoneLink value={row.value} dialUri={row.phone_dial_uri}
          countryCallingCodeHint={row.phone_country_calling_code_hint} />}
      {showVisibility && <span className="meta">{row.is_public ? "Offentlig" : "Intern"}</span>}
    </span>)}
  </div>;
}
