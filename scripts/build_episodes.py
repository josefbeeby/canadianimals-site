"""Build an episode page for every file in content/episodes/.

Each episode is a Markdown file named after its URL, e.g.
content/episodes/the-ontario-salmon-run.md  ->  /episodes/the-ontario-salmon-run/

    ---
    title: "The Ontario Salmon Run"
    youtube: "kTnIn9xbupk"
    date: "2024-11-01"          (optional; only used to order the list, never shown)
    ---

    ## About
    The description shown beside the player.

    ## Notes
    Optional. Sources, links, extra content. Shown beside the transcript.

    ## Transcript
    Optional. The full transcript.

    ## Related Posts
    Optional. Patreon post links, one per line. Each is shown as a card
    (date, title, "Read on Patreon") below the notes.

In Notes, a line with just --- separates one note from the next.

Sections left out (or left empty) simply don't appear on the page.

Shorts tagged with this episode in content/shorts.json ("episode": "<slug>")
are shown as "Related Shorts" in the notes column, playing in the same pop-up
player as the Shorts page. On those pages, a link in Notes to another short,
[the words](/shorts/?short=KEY), opens in that pop-up too.
Supported formatting: paragraphs, *italic*, **bold**, [links](https://...),
"- " bullet lists and "### " subheadings.

It also builds the Episodes list (/episodes/), newest first by date, using
the thumbnail at assets/img/youtube/<youtube id>.jpg.

The header and footer are copied from index.html, so a change there is
picked up the next time this runs.

Run from the website folder:  python3 scripts/build_episodes.py
Uses only the Python standard library.
"""
import html
import re
from datetime import date
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
CONTENT = ROOT / "content" / "episodes"
OUT = ROOT / "episodes"
INDEX = ROOT / "index.html"


# ---------- reading content ----------

def read_episode(path):
    text = path.read_text()
    _, fm, body = text.split("---", 2)
    meta = {}
    for line in fm.strip().splitlines():
        key, _, value = line.partition(":")
        meta[key.strip()] = value.strip().strip('"')
    sections, current = {}, None
    for line in body.splitlines():
        m = re.match(r"^##\s+(.+?)\s*$", line)
        if m:
            current = m.group(1).lower()
            sections[current] = []
        elif current:
            sections[current].append(line)
    meta["sections"] = {k: "\n".join(v).strip() for k, v in sections.items()}
    meta["slug"] = path.stem
    return meta


def inline(text):
    text = html.escape(text, quote=False)
    text = re.sub(r"\[([^\]]+)\]\(([^)\s]+)\)",
                  lambda m: f'<a href="{html.escape(m.group(2))}">{m.group(1)}</a>', text)
    text = re.sub(r"\*\*(.+?)\*\*", r"<strong>\1</strong>", text)
    text = re.sub(r"\*(.+?)\*", r"<em>\1</em>", text)
    return text


def markdown(text, indent):
    pad = " " * indent
    out = []
    for block in re.split(r"\n\s*\n", text.strip()):
        lines = [l.strip() for l in block.strip().splitlines()]
        if not lines or not lines[0]:
            continue
        if lines[0].startswith("### "):
            out.append(f"{pad}<h3>{inline(lines[0][4:])}</h3>")
            lines = lines[1:]
            if not lines:
                continue
        if all(l.startswith("- ") for l in lines):
            items = "".join(f"\n{pad}  <li>{inline(l[2:])}</li>" for l in lines)
            out.append(f"{pad}<ul>{items}\n{pad}</ul>")
        else:
            out.append(f"{pad}<p>{inline(' '.join(lines))}</p>")
    return "\n".join(out)


# ---------- page shell (header + footer from the home page) ----------

def page_shell():
    page = INDEX.read_text()
    head, rest = page.split("<main>", 1)
    _, tail = rest.split("</main>", 1)
    head = head.replace('href="assets/', 'href="/assets/').replace('src="assets/', 'src="/assets/')
    head = head.replace(' aria-current="page"', "")
    # the home page has a longer title of its own; the other pages swap this one for theirs
    head = re.sub(r"<title>.*?</title>", "<title>Canadianimals</title>", head, count=1, flags=re.S)
    # the home page's share tags; build_site.py fills in each page's own
    head = re.sub(r"<!-- share:start -->.*?<!-- share:end -->",
                  "<!-- share:start -->\n  <!-- share:end -->", head, flags=re.S)
    head = head.replace('<a href="/episodes/">', '<a href="/episodes/" aria-current="page">', 1)
    return head, tail


RELATED_CACHE = ROOT / "data" / "patreon-related.json"


def related_posts(text):
    """Title, date and link for each Patreon post linked in a Related Posts
    section. Looked up once, then remembered in data/patreon-related.json."""
    import json
    import urllib.request
    ids = re.findall(r"patreon\.com/[^\s)]*?(\d{6,})", text)
    cache = json.loads(RELATED_CACHE.read_text()) if RELATED_CACHE.exists() else {}
    posts, changed = [], False
    for pid in ids:
        if pid not in cache:
            url = (f"https://www.patreon.com/api/posts/{pid}?fields%5Bpost%5D=title,published_at,url"
                   "&json-api-use-default-includes=false")
            req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0 (canadianimals-site-builder)"})
            try:
                with urllib.request.urlopen(req, timeout=30) as r:
                    a = json.load(r)["data"]["attributes"]
                cache[pid] = {"title": a["title"].strip(), "published": a["published_at"], "url": a["url"]}
                changed = True
            except Exception as e:
                import report
                report.problem(f"Could not look up the Patreon post {pid} for Related Posts ({e}).")
                continue
        posts.append(cache[pid])
    if changed:
        RELATED_CACHE.parent.mkdir(parents=True, exist_ok=True)
        RELATED_CACHE.write_text(json.dumps(cache, indent=2, ensure_ascii=False) + "\n")
    return posts


def post_cards(posts):
    cards = []
    for p in posts:
        cards.append(f"""          <li class="post-card">
            <a href="{html.escape(p['url'])}">
              <time class="post-card__date" datetime="{p['published'][:10]}">{nice_date(p['published'])}</time>
              <h4 class="post-card__title">{html.escape(p['title'], quote=False)}</h4>
              <span class="post-card__more">Read on Patreon <span aria-hidden="true">&rarr;</span></span>
            </a>
          </li>""")
    return "\n".join(cards)


def notes_html(notes):
    """Each note (separated by a --- line) in its own block."""
    entries = [e.strip() for e in re.split(r"^\s*---\s*$", notes, flags=re.M) if e.strip()]
    return "\n".join(f'        <div class="episode__note">\n{markdown(e, 10)}\n        </div>' for e in entries)


def render(ep, head, tail, related=(), slugs=None):
    title = html.escape(ep["title"], quote=False)
    vid = html.escape(ep["youtube"])
    s = ep["sections"]
    about, notes, transcript = s.get("about", ""), s.get("notes", ""), s.get("transcript", "")
    posts = related_posts(s.get("related posts", ""))
    first_para = re.split(r"\n\s*\n", about)[0] if about else ""
    desc = re.sub(r"[*\[\]]|\([^)]*\)", "", first_para).strip()
    if len(desc) > 200:                                  # end on a whole word
        desc = desc[:200].rsplit(" ", 1)[0].rstrip(",;:-–— ")
        desc += "" if desc.endswith((".", "!", "?")) else "…"
    desc = html.escape(desc)

    top_head = head.replace("<title>Canadianimals</title>", f"<title>{title} — Canadianimals</title>")
    top_head = re.sub(r'<meta name="description" content="[^"]*">',
                      f'<meta name="description" content="{desc}">', top_head)

    about_html = ""
    if about:
        about_html = f"""
    <div class="episode__about">
{markdown(about, 6)}
    </div>"""

    shorts_html = ""
    if related:
        from build_shorts import card
        shorts_html = f"""
        <h3 class="episode__notes-sub">Related Shorts</h3>
        <ul class="short-grid short-grid--compact">
{chr(10).join(card(i) for i in related)}
        </ul>"""

    posts_html = ""
    if posts:
        posts_html = f"""
        <h3 class="episode__notes-sub">Related Posts</h3>
        <ul class="post-list">
{post_cards(posts)}
        </ul>"""

    lower = ""
    if transcript or notes or related or posts:
        parts = []
        if transcript:
            parts.append(f"""    <section class="episode__transcript" aria-labelledby="transcript-heading">
      <h2 class="episode__heading" id="transcript-heading">Transcript</h2>
      <div class="episode__transcript-text">
{markdown(transcript, 8)}
      </div>
    </section>""")
        if notes or related or posts:
            body = f"\n      <div class=\"episode__notes-body\">\n{notes_html(notes)}\n      </div>" if notes else ""
            if slugs:   # links to shorts open in the pop-up player, if the page has one
                from build_shorts import link_shorts
                body = link_shorts(body, slugs)
            # a long column scrolls with the page instead of staying pinned
            extra = " episode__notes--long" if (related or posts or len(notes) > 600) else ""
            parts.append(f"""    <aside class="episode__notes{extra}" aria-labelledby="notes-heading">
      <h2 class="episode__heading" id="notes-heading">Episode Notes</h2>{body}{shorts_html}{posts_html}
    </aside>""")
        single = "" if (transcript and (notes or related or posts)) else " episode__lower--single"
        lower = f"""

  <div class="episode__lower{single}">
{chr(10).join(parts)}
  </div>"""

    main = f"""<main class="episode">
  <section class="episode__top">
    <div class="episode__watch">
      <p class="episode__eyebrow"><a href="/episodes/">Episodes</a></p>
      <h1 class="episode__title">{title}</h1>
      <div class="episode__player">
        <iframe src="https://www.youtube-nocookie.com/embed/{vid}" title="{html.escape(ep['title'])} on YouTube" loading="lazy"
          allow="accelerometer; autoplay; clipboard-write; encrypted-media; gyroscope; picture-in-picture; web-share"
          referrerpolicy="strict-origin-when-cross-origin" allowfullscreen></iframe>
      </div>
    </div>
{about_html}
  </section>{lower}
</main>"""
    if related:
        from build_shorts import PLAYER
        main += PLAYER
    return top_head + main + tail


def nice_date(iso):
    d = date.fromisoformat(iso[:10])
    return f"{d:%B} {d.day}, {d.year}"


def synopsis(ep):
    """The episode's About text for its card, minus links: the whole card is one."""
    text = re.sub(r"\[([^\]]*)\]\([^)]*\)", r"\1", ep["sections"].get("about", ""))
    return markdown(text, 14)


def render_list(episodes, head, tail):
    cards = []
    for ep in episodes:
        cards.append(f"""        <li class="episode-feature">
          <h2 class="episode-feature__title"><a href="/episodes/{ep['slug']}/">{html.escape(ep['title'], quote=False)}</a></h2>
          <div class="episode-feature__body">
            <div class="episode-card__thumb">
              <img src="/assets/img/youtube/{html.escape(ep['youtube'])}.jpg" alt="" loading="lazy" width="1280" height="720">
              <svg class="episode-card__play" viewBox="0 0 24 24" aria-hidden="true"><path d="M8 5v14l11-7z"/></svg>
            </div>
            <div class="episode-feature__text">
{synopsis(ep)}
            </div>
          </div>
        </li>""")
    page_head = head.replace("<title>Canadianimals</title>", "<title>Episodes — Canadianimals</title>")
    page_head = re.sub(r'<meta name="description" content="[^"]*">',
                       '<meta name="description" content="Every full-length Canadianimals episode.">', page_head)
    main = f"""<main>
  <section class="episode-list" aria-labelledby="episodes-heading">
    <h1 class="band" id="episodes-heading">Episodes</h1>
    <div class="latest-episodes__inner">
      <ul class="episode-features">
{chr(10).join(cards)}
      </ul>
    </div>
  </section>
</main>"""
    return page_head + main + tail


def main():
    head, tail = page_shell()
    files = sorted(CONTENT.glob("*.md"))
    if not files:
        print("No episodes found in content/episodes/", file=sys.stderr)
        return 1
    episodes = [read_episode(f) for f in files]
    import build_shorts
    shorts, series, _ = build_shorts.load()
    build_shorts.write_text(shorts, series)   # pop-up text, incl. links back to episodes
    every_short = shorts[::-1] + [i for sr in series for i in sr["items"]]   # oldest one-offs first
    slugs = {s["key"]: s["slug"] for s in every_short}
    for ep in episodes:
        related = [s for s in every_short if s.get("episode") == ep["slug"]]
        dest = OUT / ep["slug"] / "index.html"
        dest.parent.mkdir(parents=True, exist_ok=True)
        dest.write_text(render(ep, head, tail, related, slugs))
        print(f"  /episodes/{ep['slug']}/")
    episodes.sort(key=lambda e: e.get("date", ""), reverse=True)
    (OUT / "index.html").write_text(render_list(episodes, head, tail))
    print(f"{len(episodes)} episode pages and the Episodes list built.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
