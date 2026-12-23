# Theory Notes 10: Maps and GeoAI

## 1. Definitions
- **GIS:** a system that stores, searches and draws data about places.
- **GeoAI:** AI combined with location data. Here, the AI understands the question and GIS tools calculate the answer.

## 2. Core concepts
| Concept | Meaning |
|---|---|
| Latitude, longitude | North-south and east-west position, in degrees |
| Geometry types | Point (a shop), line (a road), polygon (a park) |
| GeoJSON | A JSON format for these shapes. It writes longitude first |
| SRID 4326 | The ID of the normal latitude and longitude system that GPS uses |
| Geocoding | Turning a name or address into a position |
| Vector tiles | Small squares of map data that the browser draws |

## 3. Internal working
1. The model reads "hospitals near Hazratganj" and calls `find_places`.
2. The name becomes a position.
3. The spatial index quickly removes places that are far away.
4. The exact distance is measured for the few that are left.
5. The model gets text, and the website gets positions for the map.

## 4. Terminology
- **Haversine:** the formula for distance over a round Earth.
- **Geometry and geography (PostGIS):** flat maths in the units of the data, and real metres on the Earth.
- **GiST:** the index type PostGIS uses. It groups nearby shapes into boxes.
- **Routing:** finding the best way along roads. The map becomes a graph: junctions are nodes, roads are edges, and time is the cost.
- **OSRM:** a free routing engine that prepares the road graph in advance, so answers are fast.
- **`ST_DWithin`:** "is it within this distance?" It can use the index.

## 5. Workflow
    question -> model -> find_places -> name to position -> index -> exact distance
                  ^                                                     |
                  +------- text -------------+------- map data -> website

## 6. Practical examples
- `apps/api/app/places/store.py`: the PostGIS search.
- `apps/api/app/places/geometry.py`: haversine and the quick box filter.
- `apps/web/features/maps/map-canvas.tsx`: markers, circle and themes.

## 7. Advantages and limitations
- Counts and distances come from data, so they can be checked and repeated.
- The answer is only as good as the map data.
- Straight-line distance can mislead when a river or railway is in the way.
- Names are hard: many places share one, and spellings differ.

## 8. Real-world applications
Delivery, taxis, emergency services, city planning, property search and choosing a place for a new shop.

## 9. Interview questions
1. **Why not let the model answer distances itself?** It predicts text and can invent numbers. A tool calculates them.
2. **`ST_DWithin` or `ST_Distance < x`?** `ST_DWithin`, because it can use the spatial index.
3. **Geometry or geography?** Geography gives metres anywhere. Geometry is faster and fits one small area with a suitable projection.
4. **Why can't a normal index do this well?** It sorts by one value. Location needs two dimensions together.
5. **What is a common GeoJSON mistake?** Swapping the order. It is longitude, then latitude.
6. **Why are vector tiles useful?** They are small, stay sharp when zoomed and can change theme in the browser.
7. **How would you handle 100,000 points on a map?** Group them into clusters or serve them as tiles.
8. **Why is the road distance longer than the straight line?** Roads bend, and rivers, railways and one-way streets force detours. The way back can also differ.
9. **What if an outside service fails?** Set a timeout, keep the part that still works, and say what is missing.
10. **How do you test a location feature?** Known distances, points just inside and outside the circle, and comparison with a second method.

## 10. Key takeaways
The model understands the question, the database measures, and the map shows. Never let the model guess a number that a tool can calculate.
