"""Build the Explore page (/explore/): a map of where things were filmed
(shown first), and browse by subject.

- Subjects come from content/explore.md, pins from content/map.md. Both list
  episodes and Shorts by their titles on the site; see the notes at the top
  of each file. Subjects can also list Patreon posts by their links (the map
  is for videos only).
- Each post is looked up on Patreon once: its title, date, opening lines and
  image are saved in data/explore-posts.json and assets/img/explore-posts/
  (Patreon's own image links expire). To refresh a post that's been edited,
  delete its entry from data/explore-posts.json and run this again.
- Everything the page needs is saved to data/explore.json. The page loads it
  and shows a subject's cards only when that subject is picked, so the page
  stays light however many subjects there are.
- The map itself is assets/data/canada-map.json (made once by make_map.py);
  the code that draws it and the pins is assets/js/explore.js.

Any title that can't be found (or matches more than one thing) is listed,
and reported in the automatic update's email.

Run from the website folder, after build_episodes.py and build_shorts.py:
    python3 scripts/build_explore.py
Uses only the Python standard library.
"""
import html
import json
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from build_episodes import CONTENT as EPISODES, page_shell, read_episode  # noqa: E402
import build_shorts  # noqa: E402
from subject_icons import icon  # noqa: E402
import report  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
SUBJECTS = ROOT / "content" / "explore.md"
PINS = ROOT / "content" / "map.md"
DATA = ROOT / "data" / "explore.json"
POST_CACHE = ROOT / "data" / "explore-posts.json"
POST_IMAGES = ROOT / "assets" / "img" / "explore-posts"
PATREON_ID = re.compile(r"patreon\.com/\S*?(\d{6,})")
OUT = ROOT / "explore" / "index.html"


def norm(title):
    """Titles compared loosely: case, punctuation and spacing don't matter
    (so "Magpies, Mines, and..." finds "Magpies, Mines and...")."""
    t = title.lower().replace("&", " and ").replace("’", "").replace("'", "")
    return re.sub(r"[^a-z0-9]+", " ", t).strip()


def plain(text, limit=240):
    """First paragraph of Markdown as plain text, cut at a word."""
    first = re.split(r"\n\s*\n", text.strip())[0] if text.strip() else ""
    first = re.sub(r"\[([^\]]+)\]\([^)]*\)", r"\1", first)
    first = re.sub(r"[*_#]", "", first).strip()
    if len(first) > limit:
        first = first[:limit].rsplit(" ", 1)[0].rstrip(",;:-–— ")
        first += "" if first.endswith((".", "!", "?")) else "…"
    return first


def catalogue():
    """Every episode and visible Short, and a title -> [(kind, id)] lookup."""
    episodes, shorts, lookup = {}, {}, {}
    for f in EPISODES.glob("*.md"):
        ep = read_episode(f)
        episodes[ep["slug"]] = {"title": ep["title"], "youtube": ep["youtube"], "date": ep.get("date", ""),
                                "about": plain(ep["sections"].get("about", ""))}
        lookup.setdefault(norm(ep["title"]), []).append(("episode", ep["slug"]))
    # shorts are found by their full titles, as in content/shorts.json ("Reclaiming Canmore Part 1")
    one_offs, series, _ = build_shorts.load()
    for s in one_offs:
        shorts[s["key"]] = s
        lookup.setdefault(norm(s.get("full_title", s["title"])), []).append(("short", s["key"]))
    for sr in series:
        for i in sr["items"]:
            shorts[i["key"]] = i
            lookup.setdefault(norm(i["full_title"]), []).append(("short", i["key"]))
            lookup.setdefault(norm(f'{sr["name"]}: {i["full_title"]}'), []).append(("short", i["key"]))
    return episodes, shorts, lookup


def in_order(keys, shorts):
    """Newest first, except that parts of the same series or two-parter sit
    together, in order, where the newest of them would be."""
    def group(k):
        info = shorts[k].get("part_info")
        if not info:
            return None
        return info.get("series") or tuple(sorted([k, *info["others"]]))
    keys = sorted(keys, key=lambda k: shorts[k].get("date", ""), reverse=True)
    out = []
    for k in keys:
        if k in out:
            continue
        g = group(k)
        out += sorted((x for x in keys if g and group(x) == g), key=lambda x: shorts[x]["part_info"]["n"]) or [k]
    return out


def read_list(path):
    """[(heading, [item lines])] from a "## heading" / "- item" file."""
    text = re.sub(r"<!--.*?-->", "", path.read_text(), flags=re.S)
    groups = []
    for line in text.splitlines():
        line = line.strip()
        if line.startswith("## "):
            groups.append((line[3:].strip(), []))
        elif line.startswith("- ") and groups:
            groups[-1][1].append(line[2:].strip())
    return groups


def post_details(pid, cache):
    """Title, date, link, preview and image for a public Patreon post, or the reason it can't be shown."""
    if pid in cache:
        return cache[pid], None
    import urllib.parse
    import update_patreon as up
    query = urllib.parse.urlencode({
        "fields[post]": "title,published_at,url,image,current_user_can_view,min_cents_pledged_to_view",
        "json-api-use-default-includes": "false"})
    try:
        a = up.fetch(f"https://www.patreon.com/api/posts/{pid}?{query}")["data"]["attributes"]
    except Exception as e:
        return None, f"couldn't be looked up on Patreon ({e})"
    if a.get("current_user_can_view") is not True or a.get("min_cents_pledged_to_view"):
        return None, "is for paying members only, so it can't be shown"
    post = {"title": (a.get("title") or "").strip(), "published": a["published_at"], "url": a["url"]}
    try:
        post["preview"] = up.preview(pid)
    except Exception:
        pass
    src = (a.get("image") or {}).get("url")
    if src:
        try:
            body, ctype = up.fetch(src, raw=True)
            ext = up.EXTENSIONS.get(ctype)
            if ext:
                POST_IMAGES.mkdir(parents=True, exist_ok=True)
                (POST_IMAGES / f"{pid}{ext}").write_bytes(body)
                post["image"] = f"/assets/img/explore-posts/{pid}{ext}"
        except Exception:
            pass
    cache[pid] = post
    return post, None


def province_finder():
    """A function giving the province or territory a latitude/longitude is in
    (or nearest to, for a pin just offshore), from data/provinces.json."""
    from make_map import project
    path = ROOT / "data" / "provinces.json"
    if not path.exists():
        return lambda lat, lng: ""
    shapes = json.loads(path.read_text())["provinces"]
    names = {"Québec": "Quebec"}

    def outlines(name):   # each shape's outer edge, in km
        for poly in shapes[name]:
            yield [(poly[0][i] / 10, poly[0][i + 1] / 10) for i in range(0, len(poly[0]), 2)]

    def inside(pt, ring):
        x, y, hit = *pt, False
        for (x1, y1), (x2, y2) in zip(ring, ring[1:] + ring[:1]):
            if (y1 > y) != (y2 > y) and x < x1 + (y - y1) * (x2 - x1) / (y2 - y1):
                hit = not hit
        return hit

    def gap(pt, ring):
        best = float("inf")
        for (x1, y1), (x2, y2) in zip(ring, ring[1:] + ring[:1]):
            dx, dy = x2 - x1, y2 - y1
            t = max(0, min(1, ((pt[0] - x1) * dx + (pt[1] - y1) * dy) / (dx * dx + dy * dy or 1)))
            best = min(best, ((pt[0] - x1 - t * dx) ** 2 + (pt[1] - y1 - t * dy) ** 2) ** 0.5)
        return best

    def find(lat, lng):
        pt = project(lng, lat)
        hit = next((n for n in shapes if any(inside(pt, r) for r in outlines(n))), None)
        if not hit:   # just offshore: the nearest one
            hit = min(shapes, key=lambda n: min(gap(pt, r) for r in outlines(n)))
        return names.get(hit, hit)
    return find


def slugify(name):
    return norm(name).replace(" ", "-")


def main():
    episodes, shorts, lookup = catalogue()
    problems, used_eps, used_shorts = [], set(), set()

    def find(title, where):
        hits = lookup.get(norm(title), [])
        if len(hits) == 1:
            return hits[0]
        why = ('matches more than one video (put the series name first, e.g. "The Rideau Canal: Intro", '
               'or use the full title with its part, e.g. "Reclaiming Canmore Part 1")'
               if hits else "wasn't found")
        problems.append(f'{where}: "{title}" {why}')
        return None

    cache = json.loads(POST_CACHE.read_text()) if POST_CACHE.exists() else {}
    cached = len(cache)
    used_posts = set()
    subjects = []
    for name, items in read_list(SUBJECTS) if SUBJECTS.exists() else []:
        posts = []
        for line in [t for t in items if PATREON_ID.search(t)]:
            pid = PATREON_ID.search(line).group(1)
            post, why = post_details(pid, cache)
            if post:
                posts.append(pid)
            else:
                problems.append(f"Explore subject {name!r}: the Patreon post {pid} {why}")
        posts = sorted(dict.fromkeys(posts), key=lambda i: cache[i]["published"], reverse=True)
        used_posts.update(posts)
        items = [t for t in items if not PATREON_ID.search(t)]
        found = [x for x in (find(t, f"Explore subject {name!r}") for t in items) if x]
        eps = list(dict.fromkeys(i for k, i in found if k == "episode"))
        shs = list(dict.fromkeys(i for k, i in found if k == "short"))
        eps.sort(key=lambda i: episodes[i]["date"], reverse=True)
        shs = in_order(shs, shorts)
        used_eps.update(eps)
        used_shorts.update(shs)
        subjects.append({"slug": slugify(name), "name": name, "episodes": eps, "shorts": shs, "posts": posts})

    # the other half of a two-parter can be played from the pop-up, so it's included too
    for k in list(used_shorts):
        used_shorts.update(shorts[k].get("part_info", {}).get("others", []))

    province_of = province_finder()
    pins = []
    for heading, items in read_list(PINS) if PINS.exists() else []:
        name, _, where = heading.partition("|")
        try:
            lat, lng = (float(v) for v in where.split(","))
        except ValueError:
            problems.append(f'Map pin "{heading}": needs "Place name | latitude, longitude"')
            continue
        if any(PATREON_ID.search(t) for t in items):
            problems.append(f"Map pin {name.strip()!r}: Patreon posts were left off (the map is for videos only)")
            items = [t for t in items if not PATREON_ID.search(t)]
        found = [x for x in (find(t, f"Map pin {name.strip()!r}") for t in items) if x]
        # parts of the same series or two-parter swap places so they're in order
        parts = [n for n, (k, i) in enumerate(found) if k == "short" and "part_info" in shorts[i]]
        for n, x in zip(parts, sorted((found[n] for n in parts), key=lambda x: (
                shorts[x[1]]["part_info"].get("series") or min(x[1], *shorts[x[1]]["part_info"]["others"]),
                shorts[x[1]]["part_info"]["n"]))):
            found[n] = x
        for k, i in found:
            (used_eps if k == "episode" else used_shorts).add(i)
        if found:
            pins.append({"name": name.strip(), "lat": lat, "lng": lng, "province": province_of(lat, lng),
                         "items": [{"type": k, "id": i} for k, i in found]})

    data = {
        "subjects": subjects,
        "pins": pins,
        "episodes": {i: {k: episodes[i][k] for k in ("title", "youtube", "about")} for i in sorted(used_eps)},
        "shorts": {i: {"title": shorts[i]["title"], "cover": shorts[i]["cover"], "url": shorts[i]["url"], "page": build_shorts.page_url(shorts[i]),
                       "platform": shorts[i]["platform"], "video": shorts[i]["video"],
                       **({"part": shorts[i]["part_info"]} if "part_info" in shorts[i] else {})}
                   for i in sorted(used_shorts)},
        "posts": {i: cache[i] for i in sorted(used_posts)},
    }
    if len(cache) != cached:
        POST_CACHE.write_text(json.dumps(cache, indent=2, ensure_ascii=False) + "\n")
    DATA.parent.mkdir(parents=True, exist_ok=True)
    DATA.write_text(json.dumps(data, ensure_ascii=False, separators=(",", ":")))

    # the list of places under the map, west to east (data-pin is the pin's place in data/explore.json)
    pin_svg = ('<svg class="place__pin" viewBox="0 0 30 40" aria-hidden="true"><path d="M15 38.5S27.5 24.5 27.5 14.5'
               'a12.5 12.5 0 0 0-25 0C2.5 24.5 15 38.5 15 38.5z"/><circle cx="15" cy="14.5" r="4.8"/></svg>')
    place_items = []
    for i, pin in sorted(enumerate(pins), key=lambda x: x[1]["lng"]):
        rows = []
        for j, it in enumerate(pin["items"]):
            if it["type"] == "episode":
                title, href, kind = episodes[it["id"]]["title"], f'/episodes/{it["id"]}/', "Episode"
            else:
                sh = shorts[it["id"]]
                title, href, kind = sh["title"], build_shorts.page_url(sh), f'Short · {sh["series_label"]}' if "series_label" in sh else "Short"
            rows.append(f'          <li><a href="{html.escape(href)}" data-pin="{i}" data-item="{j}">'
                        f'{html.escape(title, quote=False)}</a> <span class="place__kind">{kind}</span></li>')
        province = (f'<span class="place__province">{html.escape(pin["province"], quote=False)}</span>'
                    if pin["province"] and pin["province"] != pin["name"] else "")
        place_items.append(f"""      <li class="place">
        <button class="place__name" type="button" data-pin="{i}">{pin_svg}<span>{html.escape(pin["name"], quote=False)}{province}</span></button>
        <ul class="place__items">
{chr(10).join(rows)}
        </ul>
      </li>""")

    chips = "\n".join(
        f'      <li><a href="#{s["slug"]}" data-subject="{s["slug"]}">{icon(s["name"])}{html.escape(s["name"], quote=False)} '
        f'<span>{len(s["episodes"]) + len(s["shorts"]) + len(s["posts"])}</span></a></li>' for s in subjects)

    head, tail = page_shell()
    head = head.replace('<a href="/episodes/" aria-current="page">', '<a href="/episodes/">')
    head = head.replace('<a href="/explore/">', '<a href="/explore/" aria-current="page">', 1)
    head = head.replace("<title>Canadianimals</title>", "<title>Explore — Canadianimals</title>")
    head = re.sub(r'<meta name="description" content="[^"]*">',
                  '<meta name="description" content="Find Canadianimals episodes and Shorts on a map of where they were filmed, '
                  'or browse them by subject.">', head)
    head = head.replace("</head>", '  <link rel="stylesheet" href="/assets/vendor/leaflet/leaflet.css">\n</head>', 1)

    main_html = f"""<main class="explore">
  <h1 class="band">Explore</h1>
  <div class="explore-tabs" role="tablist" aria-label="Ways to explore">
    <button class="explore-tabs__tab" type="button" role="tab" id="tab-map" aria-controls="panel-map" aria-selected="true">Map</button>
    <button class="explore-tabs__tab" type="button" role="tab" id="tab-browse" aria-controls="panel-browse" aria-selected="false" tabindex="-1">Browse</button>
  </div>

  <div class="explore-panel" id="panel-browse" role="tabpanel" aria-labelledby="tab-browse" hidden>
    <nav class="shorts-nav explore-nav" aria-labelledby="explore-nav-label">
      <p class="explore-nav__label" id="explore-nav-label">Videos by subject</p>
      <ul>
{chips}
      </ul>
    </nav>
    <div class="explore__results" aria-live="polite"></div>
  </div>

  <div class="explore-panel explore-map" id="panel-map" role="tabpanel" aria-labelledby="tab-map">
    <p class="explore__hint">Click a pin to watch what was filmed there.
      <span class="explore-map__tip--mouse">Click the map first to zoom with your scroll wheel.</span>
      <span class="explore-map__tip--touch">Use two fingers to move and zoom the map.</span></p>
    <div class="explore-map__frame">
      <div class="explore-map__map" id="explore-map" role="region" aria-label="Map of Canada with pins for filming locations"></div>
      <p class="explore-map__credit">Map data: <a href="https://www.naturalearthdata.com/">Natural Earth</a>. Map library: <a href="https://leafletjs.com/">Leaflet</a>.</p>
      <section class="explore-places" aria-labelledby="places-heading">
        <header class="shorts-section__head">
          <h2 id="places-heading">Places</h2>
          <p class="shorts-section__meta">{len(pins)} places</p>
        </header>
        <ul class="place-list">
{chr(10).join(place_items)}
        </ul>
      </section>
    </div>
  </div>
</main>

<dialog class="short-player map-player" aria-labelledby="map-player-title">
  <div class="map-player__view"></div>
  <button class="short-player__close" type="button" aria-label="Close">
    <svg viewBox="0 0 24 24" aria-hidden="true"><path d="M6 6l12 12M18 6L6 18"/></svg>
  </button>
</dialog>
<script src="/assets/vendor/leaflet/leaflet.js"></script>
<script src="/assets/js/explore.js"></script>
"""
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(head + main_html + tail)

    for p in problems:
        report.problem(p)
    print(f"Explore page built: {len(subjects)} subjects, {len(pins)} map pins"
          + (f", {len(problems)} problem(s) listed above." if problems else "."))
    return 0


if __name__ == "__main__":
    sys.exit(main())
