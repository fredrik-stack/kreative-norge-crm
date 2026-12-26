import { useEffect, useState } from "react";

export function ProfileThumbnail({ url, kind, name, className = "" }: { url?: string | null; kind?: string; name: string; className?: string }) {
  const [failed, setFailed] = useState(false);
  useEffect(() => setFailed(false), [url]);
  return url && kind !== "system_fallback" && !failed
    ? <img src={url} alt="" className={`editor-card-thumb ${className}`} onError={() => setFailed(true)} />
    : <div className={`editor-card-thumb editor-card-thumb-fallback ${className}`} role="img" aria-label={name} title={name}><span>{name}</span></div>;
}

export function ImagePickerTrigger(props: Parameters<typeof ProfileThumbnail>[0]) {
  function openPicker() {
    const heading = document.getElementById("organization-image-heading");
    const section = heading?.closest("details");
    if (section) section.open = true;
    heading?.focus({ preventScroll: true });
    heading?.scrollIntoView({ block: "start" });
  }
  return <button type="button" className="image-picker-trigger" aria-label="Velg bilde" aria-controls="organization-image-heading" onClick={openPicker}>
    <ProfileThumbnail {...props} />
    <span>Velg bilde</span>
  </button>;
}
