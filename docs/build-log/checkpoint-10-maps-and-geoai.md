# Checkpoint 10: Maps and GeoAI

**Goal:** ask about places in plain words, and get a checked answer with a map.
**Status:** built and tested by Claude (needs pushing to go live)

## Step 1: Choose the data
- **What:** 1,382 places in Lucknow from OpenStreetMap, in `apps/api/data/places/lucknow.json`.
- **Why our own copy:** The free public search servers limit or discourage use by apps like this. A local copy is also faster, free and always available.
- **To add a city:** run `scripts/import_city.py` once by hand. The app loads new files when it starts.

## Step 2: Search by distance
**Files:** `apps/api/app/places/`

| Part | Job |
|---|---|
| `names.py` | Finds the place someone means, such as "Bada Imambara", "KGMU" or "airport" |
| `store.py` | Finds places inside a circle, closest first |
| `geometry.py` | Measures distance over a round Earth |

- Online, PostGIS does the search with a spatial index. On the laptop, SQLite does it with our own formula.

## Step 3: Give the agent two tools
**File:** `apps/api/app/agents/map_tools.py`

- `find_places` finds one category near a place. `measure_distance` measures between two places.
- **Why the model never does the maths:** It chooses the tool and explains the result. The database counts and measures.
- For hospitals, police and similar places, the agent is told to say "call first" and to mention 112.

## Step 4: Draw the map
**Files:** `apps/web/features/maps/`

- MapLibre draws the map and OpenFreeMap provides the background. Both are free and need no key.
- The map code is downloaded only when an answer has a map.
- Browsers allow only a few live maps, so each one exists only while it is near the screen.
- The numbered list holds the same places as the map, for people who can't see or use it.

## Step 5: Add the distance by car
**File:** `apps/api/app/places/roads.py`

- **Why:** Ismail pointed out that a straight line doesn't tell you how far the drive is. Charbagh to the airport is 8.7 km in a straight line but 12.2 km by road.
- **What:** `measure_distance` also asks the free FOSSGIS routing server for the way by car, and the map draws it.
- **Its rules:** at most one request per second, a name for the app, a credit and a "fix the map" link. All users share one queue, and known trips are remembered until a restart.
- **If the server is down:** the answer keeps the straight line and says that the road distance is missing.
- **Traffic:** the minutes don't include it, so the card links to the same trip in Google Maps.

## Step 6: Test
| Check | Result |
|---|---|
| Backend tests | 160 passed |
| PostGIS and SQLite, 180 searches on real data | 45 lists differed slightly. With a round Earth in PostGIS, none did |
| Spatial index | Used by PostGIS |
| Live questions with Gemini | 6 of 6 answers matched the tool results, including "that place is outside Lucknow" |
| Browser with a fake server and real map tiles | Dark, light, popups, refresh, phone width and no WebGL worked |

- **A mistake found by checking a number:** "airport" first matched the metro station with the same name, so the distance was 8.6 km instead of 8.7 km. Words such as "airport" and "railway station" now choose the kind of place.

- **A copying mistake by the model:** the tool said 739 m and the model wrote 749 m. Distances are now rounded, the model is told to copy them exactly, and the map card always shows the tool's own number.

## Known limits
- The full rules of the routing server are in German and could not be read automatically. Read them before using the app commercially.
- Only Lucknow, and only what volunteers added to OpenStreetMap. Some places are missing or old.
- Lists of nearby places use straight lines. Only a measurement between two places uses roads.
- "Charbagh station" finds the metro station. "Charbagh railway station" finds the train station.
- PostGIS was tested on a local server, not on Neon itself.

## What I did and learned (Ismail)

