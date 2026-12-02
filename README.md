# Solwatt Projects

Solwatt project locations (Google Maps links) → red pins on a zoomable map: **https://cijos.github.io/solwatt-projects/**

Map: [Leaflet](https://leafletjs.com) (open source) with [OpenStreetMap](https://www.openstreetmap.org) tiles – no API key.

## Add or remove places
Edit **`links.txt`** (on github.com: open the file → ✏️ → Commit changes). One place per line:
```
Kochi | https://www.google.com/maps/place/Kochi,+Kerala/@9.93,76.26,12z
https://maps.app.goo.gl/AbCdEf123        (short "Share" links work; the name is read from the link)
3 KW | 10°18'07.8"N 76°11'24.9"E          (degrees/minutes/seconds)
3 KW | 10.302167, 76.190250               (decimal coordinates)
3 KW | 87H8+4CG Kannikkara                (plus code; short ones are matched to the area near the other places)
```
About a minute after saving, the GitHub Action turns the links into points (`site/places.json`) and republishes the
page. If a link can't be read, the Action's summary lists it – open the place in Google Maps on a computer and copy
the full link from the address bar instead.

## Files
- `links.txt` – your list
- `scripts/resolve.py` – reads the links (follows short links, finds the coordinates and name)
- `site/index.html` – the map page
- `.github/workflows/pages.yml` – builds and publishes to GitHub Pages
