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

type Pill = {id:number;name:string};
type Fit = {x:number;y:number;width:number;index:number;group:number;count?:number};

/** Both tag kinds share the same lines. Reserve their first chips and real counters
 * before adding extras. Only shorten a first chip if full labels cannot fit. */
export function MixedTags({tags,internal,onOpen,name}: {tags:Pill[];internal:Pill[];onOpen?:()=>void;name?:string}) {
  const area=useRef<HTMLDivElement>(null);
  const [positions,setPositions]=useState<Fit[]>([]);
  useLayoutEffect(()=>{
    const box=area.current;
    if(!box)return;
    let alive=true;
    function measure(){
      if(!alive||!box)return;
      const {width,height}=box.getBoundingClientRect();
      if(!width||!height)return;
      const groups=[tags,internal];
      const metrics=Array.from(box.querySelectorAll<HTMLElement>(".card-tags-probe")).map(probe=>{
        const widths=(selector:string)=>Array.from(probe.querySelectorAll(selector),el=>el.getBoundingClientRect().width);
        return {labels:widths(".mini-pill"),counts:widths(".tag-count-probe")};
      });
      const step=26;
      function pack(amounts:number[],cap=Infinity){
        const next:Fit[]=[];
        let x=0,y=0;
        for(const [group,n] of amounts.entries()){
          const {labels,counts}=metrics[group];
          for(let i=0;i<n+(n<labels.length?1:0);i++){
            const remaining=i===n?labels.length-n:0;
            const w=remaining?counts[remaining-1]:Math.min(labels[i],width,cap);
            if(x&&x+w>width){x=0;y+=step;}
            if(y+22>height||w>width)return null;
            next.push({group,index:i,x,y,width:w,count:remaining});
            x+=w+4;
          }
        }
        return next;
      }
      const amounts=groups.map(items=>Number(items.length>0));
      let best=pack(amounts);
      if(!best){
        // Find the largest common limit. A short label keeps its actual width.
        let low=0,high=width;
        for(let i=0;i<14;i++){
          const mid=(low+high)/2;
          const attempt=pack(amounts,mid);
          if(attempt){low=mid;best=attempt;}else high=mid;
        }
      }else{
        // Include the last chip if it can replace a wider +N.
        const limit=Math.floor((height+4)/step)*Math.ceil(width/14);
        let score=amounts[0]+amounts[1];
        for(let a=amounts[0];a<=Math.min(limit,tags.length);a++){
          for(let b=amounts[1];b<=Math.min(limit-a,internal.length);b++){
            if(a+b<=score)continue;
            const attempt=pack([a,b]);
            if(attempt){best=attempt;score=a+b;}
          }
        }
      }
      setPositions(best??[]);
    }
    measure();
    const observer=typeof ResizeObserver==="undefined"?null:new ResizeObserver(measure);
    observer?.observe(box);
    void document.fonts?.ready.then(measure);
    document.fonts?.addEventListener?.("loadingdone",measure);
    return ()=>{alive=false;observer?.disconnect();document.fonts?.removeEventListener?.("loadingdone",measure);};
  },[tags,internal]);
  if(!tags.length&&!internal.length)return null;
  return <div className="actor-tag-types mixed-tags" ref={area}>
    {[tags,internal].map((items,group)=>{
      const kind=group?"internal-tag":"tag";
      return <div key={kind} className={items.length?"card-tags card-fit card-fit-"+kind:"empty-fit"}>
        {positions.filter(p=>p.group===group).map(p=>{
          const style={left:p.x,top:p.y,width:p.width};
          const item=items[p.index];
          return p.count && onOpen ? <button key="count" type="button" className="tag-count" style={style}
            aria-label={p.count+" flere "+names[kind]+" for "+name} onClick={event=>{event.stopPropagation();onOpen();}}>+{p.count}</button>
            : p.count ? <span key="count" className="tag-count" style={style} aria-label={p.count+" flere "+names[kind]}>+{p.count}</span>
            :item&&<span className={"mini-pill "+kind} key={item.id} style={style} title={item.name}>{item.name}</span>;
        })}
        <div className="card-tags-probe" aria-hidden="true">
          {items.map((t,i)=><span className={"mini-pill "+kind} key={i}>{t.name}</span>)}
          {items.map((_,i)=>onOpen?<button key={"n"+i} type="button" tabIndex={-1} disabled className="tag-count-probe">+{i+1}</button>:<span className="tag-count-probe" key={"n"+i}>+{i+1}</span>)}
        </div>
      </div>;
    })}
  </div>;
}
