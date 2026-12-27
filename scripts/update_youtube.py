"""Pull the latest videos from the Canadianimals YouTube channel and update the site.

- Reads the channel's public feed (no API key needed).
- Keeps a running record of every video seen in data/youtube.json, since the
  feed only ever lists the 15 most recent uploads (Shorts included).
- Downloads thumbnails for long episodes into assets/img/youtube/.
- If an episode has a file in content/episodes/, its title and page address
  from that file win over YouTube's, so you can retitle episodes on the site.
- Rewrites the "Latest Episodes" block in index.html (between the
  latest-episodes:start / :end markers) with the three newest long episodes.
- A new long episode with no file in content/episodes/ gets a starter file
  (YouTube's title, the video, the date, and its description as the About
  text), so its page goes live straight away. Edit that file afterwards to
  change the title, trim the description, or add notes and a transcript.
- A new Short is added to content/shorts.json as a one-off, with its
  thumbnail and caption. If its description links to an episode on the site,
  it is linked to that episode too. To take a Short off the site, put its key
  in "hidden" there (deleting it would only let it be added again).
- If anything new was added, the Episodes and Shorts pages are rebuilt.

Run from the website folder:  python3 scripts/update_youtube.py
Uses only the Python standard library, so it runs as-is on GitHub Actions.
"""
import html
import json
import re
import sys
import urllib.request
import xml.etree.ElementTree as ET
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import report  # noqa: E402

CHANNEL_ID = "UCL41B7UyXcN78WXp2Jw5oZg"
FEED = f"https://www.youtube.com/feeds/videos.xml?channel_id={CHANNEL_ID}"
LATEST_COUNT = 3

ROOT = Path(__file__).resolve().parent.parent
DATA = ROOT / "data" / "youtube.json"
THUMBS = ROOT / "assets" / "img" / "youtube"
INDEX = ROOT / "index.html"
CONTENT = ROOT / "content" / "episodes"
SHORTS = ROOT / "content" / "shorts.json"
COVERS = ROOT / "assets" / "img" / "shorts"

NS = {
    "a": "http://www.w3.org/2005/Atom",
    "yt": "http://www.youtube.com/xml/schemas/2015",
    "media": "http://search.yahoo.com/mrss/",
}
UA = {"User-Agent": "canadianimals-site-builder"}


def fetch(url):
    with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=30) as r:
        return r.read()


def slugify(title):
    s = title.lower().replace("’", "").replace("'", "")
    s = re.sub(r"#\S+", "", s)                     # drop hashtags
    return re.sub(r"[^a-z0-9]+", "-", s).strip("-")[:80].strip("-")


def read_feed():
    root = ET.fromstring(fetch(FEED))
    videos = []
    for e in root.findall("a:entry", NS):
        link = e.find("a:link", NS).get("href")
        group = e.find("media:group", NS)
        desc = group.find("media:description", NS) if group is not None else None
        videos.append({
            "id": e.find("yt:videoId", NS).text,
            "title": e.find("a:title", NS).text.strip(),
            "published": e.find("a:published", NS).text,
            "kind": "short" if "/shorts/" in link else "episode",
            "url": link,
            "description": (desc.text or "").strip() if desc is not None else "",
        })
    return videos


def merge(known, fresh):
    for v in fresh:
        old = known.get(v["id"], {})
        v["slug"] = old.get("slug") or slugify(v["title"])  # keep URLs stable if a title changes
        known[v["id"]] = {**old, **v}
    # make slugs unique
    seen = set()
    for v in sorted(known.values(), key=lambda v: v["published"]):
        while v["slug"] in seen:
            v["slug"] += "-2"
        seen.add(v["slug"])
    return known


def ensure_thumbnail(video_id):
    dest = THUMBS / f"{video_id}.jpg"
    if dest.exists():
        return True
    THUMBS.mkdir(parents=True, exist_ok=True)
    # maxres is 1280x720; mqdefault (320x180) is the fallback that's always 16:9
    for name in ("maxresdefault", "mqdefault"):
        try:
            dest.write_bytes(fetch(f"https://i.ytimg.com/vi/{video_id}/{name}.jpg"))
            return True
        except Exception:
            continue
    return False


def site_episodes():
    """Title and page address for each episode that has a content file, by YouTube id."""
    found = {}
    for f in CONTENT.glob("*.md"):
        fm = f.read_text().split("---", 2)[1]
        meta = {}
        for line in fm.strip().splitlines():
            k, _, v = line.partition(":")
            meta[k.strip()] = v.strip().strip('"')
        if meta.get("youtube"):
            found[meta["youtube"]] = {"title": meta.get("title"), "slug": f.stem}
    return found


def clean_title(title):
    return re.sub(r"\s*#\S+", "", title).strip()


def caption_from(description):
    """The description minus link and hashtag paragraphs."""
    paras = [p.strip() for p in re.split(r"\n\s*\n", description)]
    return "\n\n".join(p for p in paras if p and "http" not in p and not p.startswith("#")).strip()


def linked_episode(description, on_site):
    """The slug of a site episode the description links to, if any."""
    for vid in re.findall(r"(?:youtu\.be/|[?&]v=|/shorts/|/live/)([A-Za-z0-9_-]{11})", description):
        if vid in on_site:
            return on_site[vid]["slug"]
    return None


def add_starter_episodes(videos, on_site):
    added = []
    for v in videos:
        if v["kind"] != "episode" or v["id"] in on_site:
            continue
        slug = v["slug"]
        if (CONTENT / f"{slug}.md").exists():          # a file with that name but another video
            slug = f"{slug}-{v['id'].lower()}"
        about = caption_from(v.get("description", ""))
        title = clean_title(v["title"]).replace('"', '\\"')
        CONTENT.mkdir(parents=True, exist_ok=True)
        (CONTENT / f"{slug}.md").write_text(
            f'---\ntitle: "{title}"\nyoutube: "{v["id"]}"\ndate: "{v["published"][:10]}"\n---\n\n'
            f"## About\n\n{about}\n")
        on_site[v["id"]] = {"title": clean_title(v["title"]), "slug": slug}
        added.append(f"**New episode page:** {clean_title(v['title'])} at /episodes/{slug}/. "
                     f"Its About text is the YouTube description: trim it, and add notes or a transcript, "
                     f"in `content/episodes/{slug}.md`.")
    return added


def save_cover(video_id):
    COVERS.mkdir(parents=True, exist_ok=True)
    for name in ("oar2", "hqdefault"):               # oar2 is the vertical Shorts frame
        try:
            (COVERS / f"{video_id}.jpg").write_bytes(fetch(f"https://i.ytimg.com/vi/{video_id}/{name}.jpg"))
            return f"/assets/img/shorts/{video_id}.jpg"
        except Exception:
            continue
    return ""


def add_new_shorts(videos, on_site):
    if not SHORTS.exists():
        return []
    data = json.loads(SHORTS.read_text())
    everything = data["shorts"] + [i for sr in data["series"] for i in sr["items"]]
    seen = {i["key"] for i in everything} | {i["video"] for i in everything} | set(data.get("hidden", []))
    added = []
    for v in sorted(videos, key=lambda v: v["published"]):
        if v["kind"] != "short" or v["id"] in seen:
            continue
        item = {"key": v["id"], "title": clean_title(v["title"]), "date": v["published"][:10],
                "platform": "youtube", "video": v["id"], "url": f"https://www.youtube.com/shorts/{v['id']}",
                "cover": save_cover(v["id"]), "caption": caption_from(v.get("description", ""))}
        episode = linked_episode(v.get("description", ""), on_site)
        if episode:
            item["episode"] = episode
        data["shorts"].append(item)
        seen.add(v["id"])
        added.append(f"**New Short:** {item['title']}" + (f", linked to the episode /episodes/{episode}/" if episode else "")
                     + ". Its caption is the YouTube description, editable in `content/shorts.json`.")
    if added:
        SHORTS.write_text(json.dumps(data, indent=2, ensure_ascii=False) + "\n")
    return added


def render_cards(episodes):
    cards = []
    for v in episodes:
        title = html.escape(v["title"])
        cards.append(f"""        <li class="episode-card">
          <a href="/episodes/{v['slug']}/">
            <div class="episode-card__thumb">
              <img src="/assets/img/youtube/{v['id']}.jpg" alt="" loading="lazy" width="1280" height="720">
              <svg class="episode-card__play" viewBox="0 0 24 24" aria-hidden="true"><path d="M8 5v14l11-7z"/></svg>
            </div>
            <h3 class="episode-card__title">{title}</h3>
          </a>
        </li>""")
    return "\n".join(cards)


def main():
    known = {}
    if DATA.exists():
        known = {v["id"]: v for v in json.loads(DATA.read_text())}
    try:
        fresh = read_feed()
    except Exception as e:
        # Fail safe: keep the site as it is rather than breaking it.
        report.problem(f"Could not read the YouTube feed ({e}); the site was left unchanged.")
        return 0
    known = merge(known, fresh)

    all_videos = sorted(known.values(), key=lambda v: v["published"], reverse=True)
    DATA.parent.mkdir(parents=True, exist_ok=True)
    DATA.write_text(json.dumps(all_videos, indent=2, ensure_ascii=False) + "\n")

    on_site = site_episodes()
    added = add_starter_episodes(fresh, on_site)
    added += add_new_shorts(fresh, on_site)

    latest = [dict(v) for v in all_videos if v["kind"] == "episode" and ensure_thumbnail(v["id"])][:LATEST_COUNT]
    for v in latest:
        if v["id"] in on_site:
            v["title"] = on_site[v["id"]]["title"] or v["title"]
            v["slug"] = on_site[v["id"]]["slug"]

    page = INDEX.read_text()
    start, end = "<!-- latest-episodes:start -->", "<!-- latest-episodes:end -->"
    if start not in page or end not in page:
        print("index.html is missing the latest-episodes markers", file=sys.stderr)
        return 1
    before, rest = page.split(start, 1)
    _, after = rest.split(end, 1)
    INDEX.write_text(f"{before}{start}\n{render_cards(latest)}\n        {end}{after}")

    print(f"{len(fresh)} videos in feed, {len(all_videos)} on record; latest episodes:")
    for v in latest:
        print(f"  {v['published'][:10]}  {v['title']}  ->  /episodes/{v['slug']}/")
    if added:
        print("Added:\n  " + "\n  ".join(added))
        for line in added:
            report.added(f"- {line}")
        import build_episodes
        import build_shorts
        build_episodes.main()
        build_shorts.main()
    else:
        print("Nothing new to add.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
