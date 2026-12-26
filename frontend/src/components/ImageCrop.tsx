import {useState} from "react";

export function LogoPreview({url}: {url: string}) {
  return <div className="image-logo-frame">
    <img className="image-logo-preview" src={url} alt="Forhåndsvisning av hele logoen" />
  </div>;
}

export function LiveCropPreviewGrid(props: {
  url: string | null;
  focusX: number;
  focusY: number;
  zoom: number;
}) {
  const [loaded, setLoaded] = useState<{url:string; size:readonly [number,number]}>();
  const sourceSize = loaded && loaded.url === props.url ? loaded.size : null;
  const geometry = sourceSize
    ? calculateCoverCrop(sourceSize, [512, 512], props.focusX, props.focusY, props.zoom)
    : null;
  return (
    <div className="image-live-crop-grid" aria-label="Live crop-preview">
      <figure>
          <div className="image-live-crop-frame square">
            {props.url ? (
              <img
                key={props.url}
                src={props.url}
                alt="Live crop-preview: square"
                onLoad={({currentTarget}) => setLoaded({
                  url: currentTarget.getAttribute("src") ?? "",
                  size: [currentTarget.naturalWidth, currentTarget.naturalHeight],
                })}
                style={geometry ? {
                  width: `${(sourceSize![0] / geometry.width) * 100}%`,
                  height: `${(sourceSize![1] / geometry.height) * 100}%`,
                  left: `${(-geometry.left / geometry.width) * 100}%`,
                  top: `${(-geometry.top / geometry.height) * 100}%`,
                } : undefined}
              />
            ) : (
              <div className="empty-state compact">Laster preview...</div>
            )}
          </div>
          <figcaption>Kvadrat</figcaption>
        </figure>
    </div>
  );
}

function roundHalfEven(value: number): number {
  const floor = Math.floor(value);
  const fraction = value - floor;
  if (fraction < 0.5) return floor;
  if (fraction > 0.5) return floor + 1;
  return floor % 2 === 0 ? floor : floor + 1;
}

export function calculateCoverCrop(
  source: readonly [number, number],
  target: readonly [number, number],
  focusX: number,
  focusY: number,
  zoom: number,
) {
  const sourceRatio = source[0] / source[1];
  const targetRatio = target[0] / target[1];
  let width: number;
  let height: number;
  if (sourceRatio > targetRatio) {
    height = Math.max(1, roundHalfEven(source[1] / zoom));
    width = Math.max(1, roundHalfEven(height * targetRatio));
  } else {
    width = Math.max(1, roundHalfEven(source[0] / zoom));
    height = Math.max(1, roundHalfEven(width / targetRatio));
  }
  const position = (size: number, crop: number, alignment: number) => crop > size
    ? roundHalfEven((size - crop) * alignment) || 0
    : Math.min(Math.max(0, roundHalfEven(alignment * size - crop / 2)), size - crop);
  const left = position(source[0], width, focusX);
  const top = position(source[1], height, focusY);
  return { left, top, width, height };
}
