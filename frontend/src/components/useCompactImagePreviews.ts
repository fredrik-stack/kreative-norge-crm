import {useEffect, useState} from "react";

type Preview = {suggested_kind?: "photo" | "logo" | null};
type Sample = {width:number; height:number; pixels:Uint8ClampedArray};

// Two CDN URLs can show the same logo, with one mislabeled as a photograph.
// Compare only already decoded private previews, locally and for this list.
// The expanded results keep every source and manual selections always win.
export function useCompactImagePreviews<T extends Preview>(
  items:T[], reference:(item:T)=>string, selected?:string|null,
) {
  const [samples,setSamples] = useState<Record<string,Sample>>({});
  const refs = JSON.stringify(items.map(reference));
  useEffect(()=>{
    const active = new Set<string>(JSON.parse(refs));
    setSamples(current=>Object.keys(current).every(key=>active.has(key)) ? current :
      Object.fromEntries(Object.entries(current).filter(([key])=>active.has(key))));
  },[refs]);

  function loaded(item:T, image:HTMLImageElement) {
    const key = reference(item);
    if (!item.suggested_kind || samples[key] || !image.naturalWidth || !image.naturalHeight) return;
    try {
      const canvas = document.createElement("canvas");
      canvas.width = canvas.height = 48;
      const context = canvas.getContext("2d");
      if (!context) return;
      context.drawImage(image,0,0,48,48);
      const sample = {width:image.naturalWidth,height:image.naturalHeight,pixels:context.getImageData(0,0,48,48).data};
      setSamples(current=>({...current,[key]:sample}));
    } catch { /* Browsers can disable canvas reads. Keep all choices in that case. */ }
  }

  const result:T[] = [];
  for (const item of items) {
    if (!item.suggested_kind && result.length) continue;
    if (result.some(other=>other.suggested_kind===item.suggested_kind)) continue;
    const sample = samples[reference(item)];
    if (sample && result.some(other=>{
      const previous = samples[reference(other)];
      return previous?.width===sample.width && previous.height===sample.height
        && previous.pixels.every((value,index)=>value===sample.pixels[index]);
    })) continue;
    result.push(item);
  }
  return {loaded, compact:items.filter(item=>reference(item)===selected || result.includes(item))};
}
