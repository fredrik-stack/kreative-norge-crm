import type {ReactNode} from "react";

export function ImportTip({children, title}: {children:ReactNode; title?:string}) {
  return <div className="import-tip">
    <span aria-hidden="true">💡</span>
    <div><strong>{title ?? "Tips"}</strong> {children}</div>
  </div>;
}
