import { useEffect, useRef } from "react";
import { useLocation, useNavigate } from "react-router-dom";

type Kind = "openPerson" | "openOrg";

export function useCardNavigation(path: "/people" | "/organizations", tenantId: number | null, dialogReady = true) {
  const location = useLocation();
  const navigate = useNavigate();
  const returnFocus = useRef(new Map<string, { selector: string; top: number }>());
  const inScope = !location.state?.cardTenant || location.state.cardTenant === tenantId;

  function cardUrl(kind: Kind, id: number | null) {
    const params = new URLSearchParams(location.search);
    // Preserve the actor when linking to its contact from Aktører. A direct
    // link can then return to that actor even without same-tab history.
    if (path === "/people" || kind === "openOrg") {
      params.delete("openOrg");
      params.delete("openPerson");
    }
    if (id === null) params.delete(kind);
    else params.set(kind, String(id));
    return params.size ? path + "?" + params : path;
  }

  function openCard(kind: Kind, id: number) {
    const parent = document.activeElement?.closest<HTMLElement>(".detail-modal");
    if (parent) returnFocus.current.set(location.key, {
      selector: `[data-card="${kind}-${id}"]`, top: parent.scrollTop,
    });
    navigate(cardUrl(kind, id), { state: { cardParent: location.key, cardTenant: tenantId } });
  }

  function closeCard(kind: Kind) {
    if (location.state?.cardParent && inScope) navigate(-1);
    else navigate(cardUrl(kind, null), { replace: true });
  }

  useEffect(() => {
    const saved = returnFocus.current.get(location.key);
    if (!saved || !inScope || !dialogReady) return;
    // Restore after the replacement dialog mounts and initializes its focus trap.
    const frame = requestAnimationFrame(() => {
      const modal = document.querySelector<HTMLElement>(".detail-modal");
      if (modal) {
        modal.scrollTop = saved.top;
        modal.querySelector<HTMLElement>(saved.selector)?.focus({ preventScroll: true });
      }
      returnFocus.current.delete(location.key);
    });
    return () => cancelAnimationFrame(frame);
  }, [location.key, inScope, dialogReady]);

  return { openCard, closeCard, inScope };
}
