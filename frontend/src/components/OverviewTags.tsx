import { useLayoutEffect, useRef, useState } from "react";

const names = { tag: "tags", "internal-tag": "interne tags", category: "hovedkategorier", subcategory: "underkategorier" };

/** Each type has its own slot and overflow count. A single tag type can use the whole remaining area. */
export function OverviewTags({ tags, name, onOpen, kind = "tag" }: {
  kind?: keyof typeof names;
  tags: Array<{ id: number; name: string }>;
  name: string;
  onOpen?: () => void;
}) {
  const areaRef = useRef<HTMLDivElement>(null);
  const probeRef = useRef<HTMLDivElement>(null);
  const [{ visible, firstMaxWidth }, setFit] = useState<{ visible: number; firstMaxWidth?: number }>({ visible: tags.length });
  useLayoutEffect(() => {
    const area = areaRef.current, probe = probeRef.current;
    if (!area || !probe) return;
    let cancelled = false;
    const measure = () => {
      if (cancelled) return;
      // Flex items wrap at the fractional content edge. clientWidth rounds up
      // on half pixels, which could send the counter onto a hidden row.
      const { width, height } = area.getBoundingClientRect();
      if (!width || !height) return;
      const gap = parseFloat(getComputedStyle(area).gap) || 0;
      const sizes = Array.from(probe.querySelectorAll<HTMLElement>(".card-tag-probe")).map(el => el.getBoundingClientRect());
      const counter = probe.querySelector<HTMLElement>(".tag-count-probe")!;
      const fits = (count: number) => {
        const items = sizes.slice(0, count);
        if (count < tags.length) {
          counter.textContent = `+${tags.length - count}`;
          items.push(counter.getBoundingClientRect());
        }
        let x = 0, y = 0, rowHeight = 0;
        for (const item of items) {
          if (x > 0 && x + item.width > width) { y += rowHeight + gap; x = 0; rowHeight = 0; }
          rowHeight = Math.max(rowHeight, item.height);
          if (y + rowHeight > height) return false;
          x += item.width + gap;
        }
        return true;
      };
      let count = tags.length;
      while (count > 0 && !fits(count)) count--;
      let firstMaxWidth: number | undefined;
      if (count === 0 && tags.length > 1) {
        counter.textContent = `+${tags.length - 1}`;
        const available = width - counter.getBoundingClientRect().width - gap;
        if (available >= (onOpen ? 24 : 12) && sizes[0].height <= height) {
          count = 1;
          firstMaxWidth = available;
        }
      }
      setFit(current => current.visible === count && current.firstMaxWidth === firstMaxWidth ? current : { visible: count, firstMaxWidth });
    };
    measure();
    if (typeof ResizeObserver === "undefined") return;
    const observer = new ResizeObserver(measure);
    observer.observe(area);
    void document.fonts?.ready.then(measure);
    return () => { cancelled = true; observer.disconnect(); };
  }, [tags, kind, !!onOpen]);
  if (!tags.length) return null;
  const label = (text: string) => kind === "category" ? text.toLocaleUpperCase("nb") : text;
  const taxonomy = kind === "category" || kind === "subcategory";
  return <div className={`${taxonomy ? "card-categories" : "card-tags"} card-fit card-fit-${kind}`} ref={areaRef}>
    {tags.slice(0, visible).map(tag => <span key={tag.id} className={`mini-pill ${kind}`} style={firstMaxWidth ? { maxWidth: firstMaxWidth } : undefined} title={tag.name}>{label(tag.name)}</span>)}
    {visible < tags.length ? !onOpen ? <span className="tag-count">+{tags.length - visible}</span> : <button type="button" className="tag-count" aria-label={`Vis ${tags.length - visible} flere ${names[kind]} for ${name}`} onClick={event => { event.stopPropagation(); onOpen(); }}>+{tags.length - visible}</button> : null}
    <div className="card-tags-probe" ref={probeRef} aria-hidden="true">
      {tags.map(tag => <span className="card-tag-probe" key={tag.id}>{label(tag.name)}</span>)}
      {onOpen ? <button type="button" tabIndex={-1} disabled className="tag-count-probe">+{tags.length}</button> : <span className="tag-count-probe">+{tags.length}</span>}
    </div>
  </div>;
}
