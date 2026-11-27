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

Sections left out (or left empty) simply don't appear on the page.

Shorts tagged with this episode in content/shorts.json ("episode": "<slug>")
are shown as "Related Shorts" in the notes column, playing in the same pop-up
player as the Shorts page.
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
    # the home page's share tags; build_site.py fills in each page's own
    head = re.sub(r"<!-- share:start -->.*?<!-- share:end -->",
                  "<!-- share:start -->\n  <!-- share:end -->", head, flags=re.S)
    head = head.replace('<a href="/episodes/">', '<a href="/episodes/" aria-current="page">', 1)
    return head, tail


def render(ep, head, tail, related=()):
    title = html.escape(ep["title"], quote=False)
    vid = html.escape(ep["youtube"])
    s = ep["sections"]
    about, notes, transcript = s.get("about", ""), s.get("notes", ""), s.get("transcript", "")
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

    lower = ""
    if transcript or notes or related:
        parts = []
        if transcript:
            parts.append(f"""    <section class="episode__transcript" aria-labelledby="transcript-heading">
      <h2 class="episode__heading" id="transcript-heading">Transcript</h2>
      <div class="episode__transcript-text">
{markdown(transcript, 8)}
      </div>
    </section>""")
        if notes or related:
            body = f"\n      <div class=\"episode__notes-body\">\n{markdown(notes, 8)}\n      </div>" if notes else ""
            extra = " episode__notes--shorts" if related else ""
            parts.append(f"""    <aside class="episode__notes{extra}" aria-labelledby="notes-heading">
      <h2 class="episode__heading" id="notes-heading">Episode Notes</h2>{shorts_html}{body}
    </aside>""")
        single = "" if (transcript and (notes or related)) else " episode__lower--single"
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


def render_list(episodes, head, tail):
    cards = []
    for ep in episodes:
        cards.append(f"""        <li class="episode-card">
          <a href="/episodes/{ep['slug']}/">
            <div class="episode-card__thumb">
              <img src="/assets/img/youtube/{html.escape(ep['youtube'])}.jpg" alt="" loading="lazy" width="1280" height="720">
              <svg class="episode-card__play" viewBox="0 0 24 24" aria-hidden="true"><path d="M8 5v14l11-7z"/></svg>
            </div>
            <h2 class="episode-card__title">{html.escape(ep['title'], quote=False)}</h2>
          </a>
        </li>""")
    page_head = head.replace("<title>Canadianimals</title>", "<title>Episodes — Canadianimals</title>")
    page_head = re.sub(r'<meta name="description" content="[^"]*">',
                       '<meta name="description" content="Every full-length Canadianimals episode.">', page_head)
    main = f"""<main>
  <section class="episode-list" aria-labelledby="episodes-heading">
    <h1 class="band" id="episodes-heading">Episodes</h1>
    <div class="latest-episodes__inner">
      <ul class="episode-grid">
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
    for ep in episodes:
        related = [s for s in every_short if s.get("episode") == ep["slug"]]
        dest = OUT / ep["slug"] / "index.html"
        dest.parent.mkdir(parents=True, exist_ok=True)
        dest.write_text(render(ep, head, tail, related))
        print(f"  /episodes/{ep['slug']}/")
    episodes.sort(key=lambda e: e.get("date", ""), reverse=True)
    (OUT / "index.html").write_text(render_list(episodes, head, tail))
    print(f"{len(episodes)} episode pages and the Episodes list built.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
