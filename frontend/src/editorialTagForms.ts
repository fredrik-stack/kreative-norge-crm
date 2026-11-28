export type EditorialEntity = "organization" | "person";
export type EditorialTagForm = {
  mode: "shared" | "blocked";
  dirty: boolean;
  saving: boolean;
  summary: string;
  sharedNames: string;
  internalNames: string;
  error: string|null;
  save: () => Promise<boolean>;
  discard: () => void;
  sharedDirty?: boolean;
  profilePatch?: {shared_ids:number[];internal_names:string[]};
  afterCommit?: () => Promise<void>;
};
