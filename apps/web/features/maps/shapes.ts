export type Position = [longitude: number, latitude: number];

const METRES_PER_DEGREE = 111_195;

/** A circle on a map is drawn as a shape with many short sides. */
export function circle([lon, lat]: Position, radius: number) {
  const points = Array.from({ length: 65 }, (_, i): Position => {
    const angle = (i / 64) * 2 * Math.PI;
    const north = (radius * Math.sin(angle)) / METRES_PER_DEGREE;
    // Lines of longitude get closer together away from the equator.
    const east =
      (radius * Math.cos(angle)) / (METRES_PER_DEGREE * Math.cos((lat * Math.PI) / 180));
    return [lon + east, lat + north];
  });
  return {
    type: "Feature" as const,
    properties: {},
    geometry: { type: "Polygon" as const, coordinates: [points] },
  };
}

export function path(points: Position[]) {
  return {
    type: "Feature" as const,
    properties: {},
    geometry: { type: "LineString" as const, coordinates: points },
  };
}

export function line(start: Position, places: { lon: number; lat: number }[]) {
  return path([start, ...places.map(({ lon, lat }): Position => [lon, lat])]);
}
