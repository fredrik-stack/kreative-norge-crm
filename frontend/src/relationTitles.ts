import type { OrganizationPerson } from "./types";

export type RelationFields = Pick<OrganizationPerson, "title" | "role">;
export type RelationChange = {
  id: number;
  organization: number;
  previous_title: string | null;
  previous_role: string | null;
  title?: string;
  role?: string;
  confirmed_public: boolean;
};

export function relationText(link: RelationFields, legacy?: string | null) {
  return [link.title ?? legacy, link.role].filter(Boolean).join(" · ");
}

export function appliedTitle(link: OrganizationPerson, change: RelationChange) {
  return {
    ...link,
    title: change.title === undefined ? link.title : change.title.trim(),
    role: change.role === undefined ? link.role : change.role.trim(),
  };
}
