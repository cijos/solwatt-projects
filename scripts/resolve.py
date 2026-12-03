#!/usr/bin/env python3
"""links.txt -> site/places.json: turn Google Maps links into map points (name, lat, lng, url).

Short share links (maps.app.goo.gl / goo.gl/maps) are followed to the full Google Maps address once and cached
in scripts/cache.json. Lines that can't be turned into a point are reported, not fatal.
"""
import json
import os
import re
import sys
import urllib.parse
import urllib.request

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
LINKS = os.path.join(ROOT, "links.txt")
OUT = os.path.join(ROOT, "site", "places.json")
CACHE = os.path.join(ROOT, "scripts", "cache.json")
UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/130.0 Safari/537.36"
NUM = r"(-?\d{1,3}\.\d+)"


def load_cache():
    try:
        with open(CACHE, encoding="utf-8") as f:
            return json.load(f)
    except (OSError, ValueError):
        return {}


def expand(url, cache):
    """Follow redirects of short links to the full Google Maps URL."""
    host = urllib.parse.urlparse(url).netloc.lower()
    if not (host.endswith("goo.gl") or host.endswith("app.goo.gl") or host == "g.co"):
        return url
    if url in cache:
        return cache[url]
    req = urllib.request.Request(url, headers={"User-Agent": UA, "Accept-Language": "en"})
    with urllib.request.urlopen(req, timeout=20) as r:
        final = r.geturl()
        if "consent.google" in final:   # cookie-consent page: the real address is in ?continue=
            final = urllib.parse.parse_qs(urllib.parse.urlparse(final).query).get("continue", [final])[0]
    cache[url] = final
    return final


def coords(url):
    u = urllib.parse.unquote(url)
    for pat in (r"!3d" + NUM + r"!4d" + NUM, r"@" + NUM + r"," + NUM):
        m = re.search(pat, u)
        if m:
            return float(m.group(1)), float(m.group(2))
    q = urllib.parse.parse_qs(urllib.parse.urlparse(url).query)
    for key in ("q", "query", "ll", "destination", "center"):
        for v in q.get(key, []):
            m = re.fullmatch(r"\s*" + NUM + r"\s*,\s*" + NUM + r"\s*", v)
            if m:
                return float(m.group(1)), float(m.group(2))
    return None


# Google "Plus Codes" (Open Location Code), e.g. /maps/place/87H8+4CG,+Kannikkara - a link with no lat/lng in it
OLC = "23456789CFGHJMPQRVWX"
REF = (10.52, 76.21)   # Thrissur: short plus codes are completed near here (or near the other places)


def olc_decode(code):
    """Full plus code -> centre (lat, lng)."""
    code = code.upper().replace("+", "").rstrip("0")
    lat, lng, h, w = -90.0, -180.0, 400.0, 400.0
    for i in range(0, min(len(code), 10), 2):   # pairs: 20, 1, 0.05, 0.0025, 0.000125 degrees
        h /= 20
        w /= 20
        lat += OLC.index(code[i]) * h
        if i + 1 < len(code):
            lng += OLC.index(code[i + 1]) * w
    for ch in code[10:]:                          # grid digits: 5 rows x 4 columns
        d = OLC.index(ch)
        h /= 5
        w /= 4
        lat += (d // 4) * h
        lng += (d % 4) * w
    return lat + h / 2, lng + w / 2


def olc_prefix(lat, lng, n):
    """First n characters (n even) of the full plus code for lat, lng."""
    lat, lng, res, out = lat + 90, lng + 180, 20.0, ""
    for _ in range(n // 2):
        a, b = int(lat // res), int(lng // res)
        out += OLC[a] + OLC[b]
        lat -= a * res
        lng -= b * res
        res /= 20
    return out


DMS = r"""(\d+(?:\.\d+)?)\s*°\s*(?:(\d+(?:\.\d+)?)\s*['′’]\s*)?(?:(\d+(?:\.\d+)?)\s*(?:["″”]|''|′′)\s*)?([NSEW])"""


def plain(text, ref):
    """Coordinates typed without a link: 10°18'07.8"N 76°11'24.9"E, 10.302, 76.190 or a plus code 87H8+4CG."""
    t = text.strip()
    parts = re.findall(DMS, t, re.I)
    if len(parts) == 2:
        vals = {}
        for d, m, s, h in parts:
            v = float(d) + float(m or 0) / 60 + float(s or 0) / 3600
            h = h.upper()
            vals["lat" if h in "NS" else "lng"] = -v if h in "SW" else v
        if len(vals) == 2:
            return vals["lat"], vals["lng"]
        return None
    m = re.fullmatch(NUM + r"\s*,?\s+" + NUM + "|" + NUM + r"\s*,\s*" + NUM, t)
    if m:
        g = [x for x in m.groups() if x]
        return float(g[0]), float(g[1])
    return plus_code(t, ref)


def plus_code(text, ref):
    m = re.search(r"([" + OLC + r"0]{2,8}\+[" + OLC + r"]{0,7})", text, re.I)
    if not m:
        return None
    code = m.group(1).upper()
    pad = 8 - code.index("+")                     # characters left out of a short code
    if pad == 0:
        return olc_decode(code)
    res = 20.0 ** (2 - pad / 2)                   # size of the area the missing characters cover
    lat, lng = olc_decode(olc_prefix(ref[0], ref[1], pad) + code)
    # the nearest match to the reference point may be in the neighbouring area
    lat += res if ref[0] - lat > res / 2 else -res if lat - ref[0] > res / 2 else 0
    lng += res if ref[1] - lng > res / 2 else -res if lng - ref[1] > res / 2 else 0
    return lat, lng


def kw(name):
    """Capacity in KW from a label like '9.72 KW' (0 if there is none)."""
    m = re.search(r"(\d+(?:\.\d+)?)\s*kw", name, re.I)
    return float(m.group(1)) if m else 0


def name_from(url):
    m = re.search(r"/maps/place/([^/@?]+)", url)
    if m:
        n = urllib.parse.unquote_plus(m.group(1)).strip()
        if not re.fullmatch(r"""[-\d.,°'"\sNSEW]+""", n):   # a dropped pin is named like 10°31'48.2"N 76°15'01.1"E
            return n
    q = urllib.parse.parse_qs(urllib.parse.urlparse(url).query).get("q", [""])[0]
    if q and not re.fullmatch(r"[-\d.,\s]+", q):
        return q.strip()
    return None


def main():
    cache = load_cache()
    places, problems = [], []
    with open(LINKS, encoding="utf-8") as f:
        lines = [l.strip() for l in f]
    for n, line in enumerate(lines, 1):
        if not line or line.startswith("#"):
            continue
        name, _, link = line.rpartition("|") if "|" in line else ("", "", line)
        name, link = name.strip(), link.strip()
        name = re.sub(r"(\d)\s*kw\b", r"\1 KW", name, flags=re.I)   # 3kw / 3 kW / 3 Kw -> 3 KW
        ref = (sum(p["lat"] for p in places) / len(places),
               sum(p["lng"] for p in places) / len(places)) if places else REF
        if not link.startswith("http"):
            c = plain(link, ref)
            if not c:
                problems.append(f"line {n}: not a link or coordinates I can read: {line}")
                continue
            lat, lng = c
            if not (6 <= lat <= 37 and 68 <= lng <= 98):
                problems.append(f"line {n}: {lat},{lng} is outside India - check the coordinates")
                continue
            places.append({"name": name or f"Place {len(places) + 1}", "lat": round(lat, 6), "lng": round(lng, 6),
                           "url": f"https://www.google.com/maps?q={lat:.6f},{lng:.6f}"})
            continue
        try:
            full = expand(link, cache)
        except Exception as e:  # noqa: BLE001 - report and carry on
            problems.append(f"line {n}: could not open the short link ({e}) - paste the full Google Maps link instead")
            continue
        c = coords(full)
        if not c:
            c = plus_code(urllib.parse.unquote(full), ref)   # keep "+": it is part of the code (Q92F+PJ2)
        if not c:
            problems.append(f"line {n}: no location found in the link - open it in Google Maps and copy the full address bar link")
            continue
        lat, lng = c
        if not (6 <= lat <= 37 and 68 <= lng <= 98):
            problems.append(f"line {n}: {lat},{lng} is outside India - check the link")
            continue
        places.append({"name": name or name_from(full) or f"Place {len(places) + 1}", "lat": round(lat, 6),
                       "lng": round(lng, 6), "url": link})
    os.makedirs(os.path.dirname(OUT), exist_ok=True)
    with open(OUT, "w", encoding="utf-8") as f:
        # the Google Maps (navigation) link is published only for sites of 10 KW or more
        json.dump([p if kw(p["name"]) >= 10 else {k: v for k, v in p.items() if k != "url"} for p in places],
                  f, ensure_ascii=False, indent=1)
    with open(CACHE, "w", encoding="utf-8") as f:
        json.dump(cache, f, indent=1, sort_keys=True)
    print(f"{len(places)} places written to site/places.json")
    for p in problems:
        print("WARNING " + p)
    summary = os.environ.get("GITHUB_STEP_SUMMARY")
    if summary:
        with open(summary, "a", encoding="utf-8") as f:
            f.write(f"### Map: {len(places)} places\n" + "".join(f"- ⚠️ {p}\n" for p in problems))
    return 0


if __name__ == "__main__":
    sys.exit(main())
