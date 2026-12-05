# Solwatt projects map

An interactive map of a solar company's installations: **https://cijos.github.io/solwatt-projects/**

The list of sites is one text file. Each line has the plant's capacity and a location in any common format. Every time the file changes, a GitHub Action turns the list into map points and republishes the page. No server, database or API key is involved.

## Tech stack

| Layer | Choice |
|---|---|
| Map | Leaflet 1.9 with Leaflet.markercluster 1.5 |
| Map tiles | OpenStreetMap (streets), Esri World Imagery (satellite), OpenTopoMap (terrain), Esri Light Gray: all usable without an API key |
| Page | One static HTML file with vanilla JavaScript and CSS |
| Data pipeline | Python 3.12 standard library only (`urllib`, `re`, `json`), no packages |
| Build and hosting | GitHub Actions → GitHub Pages |

## Architecture

```mermaid
flowchart TB
  E(["Editor"]) -- "edit links.txt<br/>(GitHub web or git)" --> R["GitHub repo"]
  R -- "push" --> A["GitHub Action"]
  subgraph A["GitHub Action (ubuntu, Python 3.12)"]
    P["scripts/resolve.py"]
    C[("cache.json<br/>short link → full URL")]
    P <--> C
  end
  P -- "follow short links" --> G(["Google Maps<br/>redirects"])
  P -- "site/places.json<br/>(committed back)" --> R
  A -- "deploy site/" --> GP["GitHub Pages"]
  V(["Visitor"]) --> GP
  GP -- "tiles" --> T(["OSM / Esri / OpenTopoMap"])
```

### Turning a line of text into a map point
`resolve.py` accepts, one per line, `<capacity> | <location>`, where the location can be any of:
- **a Google Maps link**: full links, or short "Share" links. Short links are followed once and the result is cached, so later runs make no network calls.
  - Coordinates come from the `!3d…!4d…` place marker, then the `@lat,lng` view, then `?q=`.
  - The name comes from `/place/<name>`.
- **degrees, minutes, seconds**: `10°18'07.8"N 76°11'24.9"E`, including the different quote characters phones type.
- **decimal coordinates**: `10.302167, 76.190250`.
- **a plus code**:
  - Full codes are decoded with a small Open Location Code decoder written for this script.
  - Short codes (`87H8+4CG Kannikkara`) are completed using the area of the other places as the reference point.

**Errors:** a line that can't be read never fails the build. It is listed in the Action's summary instead.

**Privacy rule built into the pipeline:** the Google Maps link is published only for large plants (10 kW and more). For smaller, residential sites the link is removed from `places.json`.

### The map page
- **Pins are coloured by capacity** (under 10 kW, 10–29 kW, 30 kW and more), and the large plants sit on top.
- **Clustering:**
  - Nearby pins are grouped into clusters that show the **number of sites and their total kW**.
  - 30 kW+ plants are never clustered, so the big projects are always visible.
- **Layer switcher:** street, satellite (with place labels), terrain and a light base map.
- **The legend is also a filter:** tap a capacity group to hide or show it. The site count and total kW update, and the map fits to what is shown.

## Files

| Path | What |
|---|---|
| `links.txt` | The list of sites: the only file that is edited by hand |
| `scripts/resolve.py` | Turns the list into `site/places.json` |
| `scripts/cache.json` | Short link → full link cache (written by the Action) |
| `site/index.html` | The map page |
| `.github/workflows/pages.yml` | Build on every push, commit the points, deploy to Pages |

## Add or remove places
Edit **`links.txt`** (on github.com: open the file → ✏️ → Commit changes). One place per line:
```
3 KW | https://maps.app.goo.gl/AbCdEf123
3 KW | 10°18'07.8"N 76°11'24.9"E
3 KW | 10.302167, 76.190250
3 KW | 87H8+4CG Kannikkara
```
About a minute after saving, the map is updated. Never edit `site/places.json` by hand: the Action overwrites it.
