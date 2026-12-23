"use client";

import {
  AttributionControl,
  LngLatBounds,
  Map as LiveMap,
  Marker,
  NavigationControl,
  Popup,
  setWorkerUrl,
} from "maplibre-gl";
import "maplibre-gl/dist/maplibre-gl.css";
import { useEffect, useRef, useState } from "react";

import type { MapView } from "@/lib/chat-api";
import { circle, line, path, type Position } from "./shapes";

setWorkerUrl(new URL("maplibre-gl/dist/maplibre-gl-worker.mjs", import.meta.url).href);

const isDark = () => document.documentElement.dataset.theme === "dark";
// Free background maps from OpenFreeMap, which need no key.
const styleUrl = () => `https://tiles.openfreemap.org/styles/${isDark() ? "dark" : "positron"}`;

type Props = {
  map: MapView;
  selected: string | null;
  onSelect: (id: string) => void;
};

export default function MapCanvas({ map, selected, onSelect }: Props) {
  const box = useRef<HTMLDivElement>(null);
  const live = useRef<LiveMap | null>(null);
  const markers = useRef(new Map<string, { name: string; marker: Marker }>());
  const [isBroken, setIsBroken] = useState(false);

  useEffect(() => {
    const { origin, places, radius_m, road } = map;
    const start: Position = [origin.lon, origin.lat];
    const shape = radius_m === null ? line(start, places) : circle(start, radius_m);
    const roadShape = road ? path(road.path) : null;
    const bounds = shape.geometry.coordinates
      .flat(radius_m === null ? 0 : 1)
      .concat(road?.path ?? [])
      .reduce((all, point) => all.extend(point as Position), new LngLatBounds());

    let view: LiveMap;
    try {
      view = new LiveMap({
        container: box.current!,
        style: styleUrl(),
        bounds,
        fitBoundsOptions: { padding: 40 },
        maxZoom: 18,
        cooperativeGestures: true, // Scrolling past the map must not zoom it.
        attributionControl: false,
      });
    } catch {
      // The browser has no WebGL. The list still has every place.
      queueMicrotask(() => setIsBroken(true));
      return;
    }
    live.current = view;
    view.addControl(new AttributionControl({ compact: false }));
    view.addControl(new NavigationControl({ showCompass: false }), "top-right");

    // Changing the theme loads a new style, which removes our shape, so add it every time.
    view.on("style.load", () => {
      const color = isDark() ? "#ffffff" : "#262626";
      if (isDark()) {
        // The names on the dark map are too faint to read.
        for (const { id, type } of view.getStyle().layers) {
          if (type === "symbol") view.setPaintProperty(id, "text-color", "#b3b3b3");
        }
      }
      view.addSource("shape", { type: "geojson", data: shape });
      if (radius_m !== null) {
        view.addLayer({
          id: "area",
          type: "fill",
          source: "shape",
          paint: { "fill-color": color, "fill-opacity": 0.06 },
        });
      }
      view.addLayer({
        id: "edge",
        type: "line",
        source: "shape",
        paint: { "line-color": color, "line-width": 1.5, "line-dasharray": [3, 2] },
      });
      if (roadShape) {
        view.addSource("road", { type: "geojson", data: roadShape });
        view.addLayer({
          id: "road",
          type: "line",
          source: "road",
          layout: { "line-cap": "round", "line-join": "round" },
          paint: { "line-color": isDark() ? "#8fbcf3" : "#3333cc", "line-width": 4 },
        });
      }
    });
    const theme = new MutationObserver(() => view.setStyle(styleUrl(), { diff: false }));
    theme.observe(document.documentElement, { attributeFilter: ["data-theme"] });

    const added = markers.current;
    const addMarker = (id: string, name: string, at: Position, text: string, kind: string) => {
      const element = document.createElement("div");
      element.className = `map-marker ${kind}`;
      element.textContent = text;
      element.addEventListener("click", () => onSelect(id));
      added.set(id, { name, marker: new Marker({ element }).setLngLat(at).addTo(view) });
    };
    // Added from the farthest to the closest, so the closest ones are on top.
    places
      .map((place, index) => ({ place, number: String(index + 1) }))
      .reverse()
      .forEach(({ place, number }) =>
        addMarker(place.id, place.name, [place.lon, place.lat], radius_m === null ? "B" : number, ""),
      );
    addMarker("start", origin.name, start, radius_m === null ? "A" : "", "start");

    return () => {
      theme.disconnect();
      added.clear();
      live.current = null;
      view.remove();
    };
  }, [map, onSelect]);

  useEffect(() => {
    const found = selected ? markers.current.get(selected) : undefined;
    if (!found || !live.current) return;
    const element = found.marker.getElement();
    const at = found.marker.getLngLat();
    element.dataset.selected = "true";
    const popup = new Popup({ offset: 18, closeButton: false, closeOnClick: false })
      .setLngLat(at)
      .setText(found.name) // Names come from a public map, so never treat them as HTML.
      .addTo(live.current);
    live.current.easeTo({ center: at });

    return () => {
      delete element.dataset.selected;
      popup.remove();
    };
  }, [selected]);

  if (isBroken) {
    return <p className="p-4 text-soft">Your browser can&apos;t draw this map.</p>;
  }
  return <div ref={box} className="map h-full w-full" />;
}
