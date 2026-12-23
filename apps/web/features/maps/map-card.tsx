"use client";

import dynamic from "next/dynamic";
import { useEffect, useRef, useState } from "react";

import type { MapView } from "@/lib/chat-api";

// The map library is large and needs a browser, so it is only loaded when a map is shown.
const MapCanvas = dynamic(() => import("./map-canvas"), { ssr: false });

function lengthText(metres: number): string {
  return metres < 995 ? `${Math.round(metres / 10) * 10} m` : `${(metres / 1000).toFixed(1)} km`;
}

const LINK = "underline hover:text-ink";

/** Shows a map with a numbered list. The list says everything the map does, for people who can't see it. */
export function MapCard({ map }: { map: MapView }) {
  const { title, places, total, radius_m, road } = map;
  const [selected, setSelected] = useState<string | null>(null);
  const [frame, isNear] = useIsNearScreen();

  return (
    <section aria-label={title} className="mt-6 overflow-hidden rounded-lg border border-line text-base">
      <header className="px-4 py-3">
        <h3 className="font-bold">{title}</h3>
        <p className="text-soft">{summary(map)}</p>
      </header>

      <div ref={frame} className="h-72 bg-tint sm:h-96">
        {isNear && <MapCanvas map={map} selected={selected} onSelect={setSelected} />}
      </div>

      {radius_m !== null && places.length > 0 && (
        <ol className="max-h-64 overflow-y-auto border-t border-line py-1">
          {places.map((place, index) => (
            <li key={place.id}>
              <button
                type="button"
                aria-pressed={selected === place.id}
                onClick={() => setSelected(place.id)}
                className="flex w-full gap-3 px-4 py-2 text-left -outline-offset-2 hover:bg-tint aria-pressed:bg-tint"
              >
                <span className="w-6 shrink-0 text-right text-soft">{index + 1}</span>
                <span className="grow wrap-anywhere">
                  {place.name}
                  {place.address && <span className="block text-soft">{place.address}</span>}
                </span>
                <span className="shrink-0 text-soft">{lengthText(place.distance_m)}</span>
              </button>
            </li>
          ))}
        </ol>
      )}

      {radius_m === null && (
        <p className="flex flex-wrap gap-x-5 gap-y-1 border-t border-line px-4 py-2.5 text-soft">
          <a href={googleMapsUrl(map)} target="_blank" rel="noreferrer" className={LINK}>
            Check live traffic in Google Maps
          </a>
          {road && (
            <span>
              Route by FOSSGIS.{" "}
              <a
                href="https://www.openstreetmap.org/fixthemap"
                target="_blank"
                rel="noreferrer"
                className={LINK}
              >
                Fix the map
              </a>
            </span>
          )}
        </p>
      )}

      {total > places.length && (
        <p className="border-t border-line px-4 py-2.5 text-soft">
          Showing the {places.length} closest of {total}.
        </p>
      )}
    </section>
  );
}

/** Opens the same trip in Google Maps, which knows the traffic. This needs no key. */
function googleMapsUrl({ origin, places: [end] }: MapView): string {
  const trip = new URLSearchParams({
    api: "1",
    origin: `${origin.lat},${origin.lon}`,
    destination: `${end.lat},${end.lon}`,
    travelmode: "driving",
  });
  return `https://www.google.com/maps/dir/?${trip}`;
}

function summary({ origin, places, total, radius_m, road }: MapView): string {
  if (radius_m === null) {
    const straight = `${lengthText(places[0].distance_m)} in a straight line`;
    if (!road) return `${straight}. The road distance isn't available right now.`;
    return `${lengthText(road.distance_m)} by car, about ${road.minutes} min without traffic (${straight})`;
  }
  if (total === 0) return `Nothing found near ${origin.name}`;
  return `${total} found, measured in a straight line from ${origin.name}`;
}

/** Browsers only allow a few live maps at once, so each one exists only while it is near the screen. */
function useIsNearScreen() {
  const ref = useRef<HTMLDivElement>(null);
  const [isNear, setIsNear] = useState(false);

  useEffect(() => {
    if (!ref.current) return;
    const observer = new IntersectionObserver(
      (entries) => setIsNear(entries[entries.length - 1].isIntersecting),
      { rootMargin: "300px" },
    );
    observer.observe(ref.current);
    return () => observer.disconnect();
  }, []);

  return [ref, isNear] as const;
}
