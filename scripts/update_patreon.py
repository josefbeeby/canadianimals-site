"""Pull the public Patreon posts and update the Behind The Scenes page and the
home page's Behind The Scenes section.

- Reads the public post list for the Canadianimals campaign, the same list
  patreon.com/canadianimals shows to signed-out visitors. No login or key
  needed. Patreon doesn't document this, so if it ever changes the script
  leaves the site as it is rather than breaking it.
- Keeps only posts anyone can read, and skips "New Episode" announcements
  (the Episodes page already covers those).
- To hide a specific post, add its Patreon post ID (the number at the end
  of its URL) to data/patreon-hidden.txt, one per line.
- For each post it keeps a short preview (the opening lines of the post) and
  saves the post's image to assets/img/patreon/, because Patreon's own image
  links expire after a few weeks. Both are only fetched once per post, and
  images for posts that drop off the page are deleted again.
- A post that wasn't there (or wasn't public) last time is included in the
  "New on the site" email.
- Saves what it found to data/patreon.json, rewrites the block between the
  latest-posts:start / :end markers in index.html, and builds
  /behind-the-scenes/ with the intro text from content/behind-the-scenes.md.

Run from the website folder:  python3 scripts/update_patreon.py
Uses only the Python standard library, so it runs as-is on GitHub Actions.
"""
import html
import json
import re
import sys
import urllib.parse
import urllib.request
from datetime import datetime
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from build_episodes import markdown, page_shell  # noqa: E402
import report  # noqa: E402

CAMPAIGN_ID = "8476327"
PATREON = "https://www.patreon.com/canadianimals"
LATEST_COUNT = 3        # on the home page
PAGE_COUNT = 9          # on the Behind The Scenes page
PREVIEW_CHARS = 240
SKIP_TITLE = re.compile(r"^\s*new episode\b", re.I)

ROOT = Path(__file__).resolve().parent.parent
DATA = ROOT / "data" / "patreon.json"
HIDDEN = ROOT / "data" / "patreon-hidden.txt"
INDEX = ROOT / "index.html"
INTRO = ROOT / "content" / "behind-the-scenes.md"
IMAGES = ROOT / "assets" / "img" / "patreon"
PAGE = ROOT / "behind-the-scenes" / "index.html"

QUERY = {
    "filter[campaign_id]": CAMPAIGN_ID,
    "filter[is_draft]": "false",
    "sort": "-published_at",
    "fields[post]": "title,published_at,url,post_type,min_cents_pledged_to_view,current_user_can_view,image",
    "json-api-use-default-includes": "false",
    "page[count]": "50",
}
URL = "https://www.patreon.com/api/posts?" + urllib.parse.urlencode(QUERY)
HEADERS = {"User-Agent": "Mozilla/5.0 (canadianimals-site-builder)"}
EXTENSIONS = {"image/jpeg": ".jpg", "image/png": ".png", "image/webp": ".webp", "image/gif": ".gif"}


def fetch(url, raw=False):
    with urllib.request.urlopen(urllib.request.Request(url, headers=HEADERS), timeout=30) as r:
        return (r.read(), r.headers.get_content_type()) if raw else json.load(r)


def read_posts():
    posts, url = [], URL
    for _ in range(20):                      # 20 pages of 50 is far more than needed
        data = fetch(url)
        for p in data["data"]:
            a = p["attributes"]
            posts.append({
                "id": p["id"],
                "title": (a.get("title") or "").strip(),
                "published": a["published_at"],
                "url": a["url"],
                "type": a.get("post_type"),
                "public": a.get("current_user_can_view") is True and not a.get("min_cents_pledged_to_view"),
                "image_src": (a.get("image") or {}).get("url") or "",
            })
        url = (data.get("links") or {}).get("next")
        if not url:
            break
    return posts


def doc_text(node):
    """Plain text of each paragraph in a Patreon post body."""
    if node.get("type") == "text":
        return node.get("text", "")
    parts = [doc_text(c) for c in node.get("content", [])]
    if node.get("type") in ("paragraph", "heading"):
        return "".join(parts).strip() + "\n\n"
    return "".join(parts)


def preview(post_id):
    attrs = fetch(f"https://www.patreon.com/api/posts/{post_id}?fields[post]=content_json_string")["data"]["attributes"]
    raw = attrs.get("content_json_string")
    if not raw:
        return ""
    text = " ".join(p.strip() for p in doc_text(json.loads(raw)).split("\n\n") if p.strip())
    text = re.sub(r"https?://\S+", "", text)                     # bare links read badly in a preview
    text = re.sub(r"\s+([.,;:!?])", r"\1", re.sub(r"\s+", " ", text)).strip()
    text = re.sub(r"[:\-–—]\s*$", "", text).strip()
    if len(text) <= PREVIEW_CHARS:
        if not text.endswith((".", "!", "?", "…", "”", '"', ")")):    # e.g. "Full episode here" once its link is gone
            m = re.match(r"(.*[.!?…])\s", text + " ")
            text = m.group(1) if m else text
        return text
    cut = text[:PREVIEW_CHARS].rsplit(" ", 1)[0].rstrip(",;:-–— ")
    return cut + "…"


def save_image(post):
    if not post["image_src"]:
        return ""
    for existing in IMAGES.glob(f"{post['id']}.*"):
        return f"/assets/img/patreon/{existing.name}"
    data, ctype = fetch(post["image_src"], raw=True)
    ext = EXTENSIONS.get(ctype)
    if not ext:
        return ""
    IMAGES.mkdir(parents=True, exist_ok=True)
    (IMAGES / f"{post['id']}{ext}").write_bytes(data)
    return f"/assets/img/patreon/{post['id']}{ext}"


def hidden_ids():
    if not HIDDEN.exists():
        return set()
    return {line.split("#")[0].strip() for line in HIDDEN.read_text().splitlines() if line.split("#")[0].strip()}


def nice_date(iso):
    d = datetime.fromisoformat(iso.replace("Z", "+00:00"))
    return f"{d:%B} {d.day}, {d.year}"


def render_cards(posts):
    """The simple text cards on the home page."""
    cards = []
    for p in posts:
        cards.append(f"""        <li class="post-card">
          <a href="{html.escape(p['url'])}">
            <time class="post-card__date" datetime="{p['published'][:10]}">{nice_date(p['published'])}</time>
            <h3 class="post-card__title">{html.escape(p['title'])}</h3>
            <span class="post-card__more">Read on Patreon <span aria-hidden="true">&rarr;</span></span>
          </a>
        </li>""")
    return "\n".join(cards)


def intro_image():
    """The picture beside the intro: assets/img/behind-the-scenes.jpg (1600 x 900),
    or a grey placeholder of the same shape until that file exists."""
    if (ROOT / "assets" / "img" / "behind-the-scenes.jpg").exists():
        return '<img class="bts__intro-image" src="/assets/img/behind-the-scenes.jpg" alt="" width="1600" height="900">'
    return '<div class="bts__intro-image bts__intro-image--placeholder" aria-hidden="true">Image 1600 × 900</div>'


def render_page(posts):
    cards = []
    for p in posts:
        if p.get("image"):
            thumb = f'<img src="{html.escape(p["image"])}" alt="" loading="lazy">'
        else:
            thumb = '<img class="bts-card__logo" src="/assets/img/logo.png" alt="" loading="lazy">'
        text = f'\n            <p class="bts-card__preview">{html.escape(p["preview"], quote=False)}</p>' if p.get("preview") else ""
        cards.append(f"""        <li class="bts-card">
          <a href="{html.escape(p['url'])}">
            <div class="bts-card__thumb">{thumb}</div>
            <div class="bts-card__body">
              <time class="bts-card__date" datetime="{p['published'][:10]}">{nice_date(p['published'])}</time>
              <h2 class="bts-card__title">{html.escape(p['title'], quote=False)}</h2>{text}
              <span class="bts-card__more">Continue reading on Patreon <span aria-hidden="true">&rarr;</span></span>
            </div>
          </a>
        </li>""")
    intro = markdown(INTRO.read_text(), 6) if INTRO.exists() else ""

    head, tail = page_shell()
    head = head.replace('<a href="/episodes/" aria-current="page">', '<a href="/episodes/">')
    head = head.replace('<a href="/behind-the-scenes/">', '<a href="/behind-the-scenes/" aria-current="page">', 1)
    head = head.replace("<title>Canadianimals</title>", "<title>Behind The Scenes — Canadianimals</title>")
    head = re.sub(r'<meta name="description" content="[^"]*">',
                  '<meta name="description" content="Field notes, filming stories and extra research from Canadianimals, posted on Patreon.">', head)
    main = f"""<main class="bts">
  <h1 class="band">Behind The Scenes</h1>
  <section class="bts__intro">
    <div class="bts__intro-main">
      <div class="bts__intro-text">
{intro}
      </div>
      <a class="bts__join" href="{PATREON}">Join on Patreon</a>
    </div>
    {intro_image()}
  </section>
  <div class="bts__posts-title">
    <header class="shorts-section__head">
      <h2>Recent Posts</h2>
    </header>
  </div>
  <ul class="bts-grid">
{chr(10).join(cards)}
  </ul>
</main>"""
    PAGE.parent.mkdir(parents=True, exist_ok=True)
    PAGE.write_text(head + main + tail)


def main():
    known = {}
    if DATA.exists():
        known = {p["id"]: p for p in json.loads(DATA.read_text())}
    try:
        posts = read_posts()
    except Exception as e:
        report.problem(f"Could not read the Patreon posts ({e}); Behind The Scenes was left unchanged.")
        return 0

    skip = hidden_ids()
    shown = [p for p in posts
             if p["public"] and p["title"] and p["id"] not in skip and not SKIP_TITLE.match(p["title"])][:PAGE_COUNT]
    for p in shown:
        old = known.get(p["id"], {})
        try:
            p["preview"] = old["preview"] if "preview" in old else preview(p["id"])
        except Exception as e:
            print(f"  no preview for {p['title']!r} ({e})")
        try:
            p["image"] = save_image(p)
        except Exception as e:
            print(f"  no image for {p['title']!r} ({e})")
    if not shown:
        report.problem("Patreon returned no public posts; Behind The Scenes was left unchanged.")
        return 0

    DATA.parent.mkdir(parents=True, exist_ok=True)
    DATA.write_text(json.dumps([{k: v for k, v in p.items() if k != "image_src"} for p in posts],
                               indent=2, ensure_ascii=False) + "\n")

    page = INDEX.read_text()
    start, end = "<!-- latest-posts:start -->", "<!-- latest-posts:end -->"
    if start not in page or end not in page:
        print("index.html is missing the latest-posts markers", file=sys.stderr)
        return 1
    before, rest = page.split(start, 1)
    _, after = rest.split(end, 1)
    INDEX.write_text(f"{before}{start}\n{render_cards(shown[:LATEST_COUNT])}\n        {end}{after}")

    render_page(shown)
    keep = {Path(p["image"]).name for p in shown if p.get("image")}
    for f in IMAGES.glob("*"):
        if f.name not in keep:
            f.unlink()
    # email about posts that just became readable (never an older one moving up a spot)
    if known:
        for p in shown:
            if not known.get(p["id"], {}).get("public"):
                print(f"Added: {p['title']}")
                report.added(f"- **New Behind The Scenes post:** {p['title']} ({p['url']}). "
                             f"To take it off the site, add {p['id']} to `data/patreon-hidden.txt`.")
    print(f"{len(posts)} posts read; {len(shown)} on Behind The Scenes. Latest:")
    for p in shown[:LATEST_COUNT]:
        print(f"  {p['published'][:10]}  {p['title']}  ->  {p['url']}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
