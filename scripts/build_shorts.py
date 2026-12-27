"""Build the Shorts page (/shorts/) from content/shorts.json.

- "shorts" is the main list of standalone shorts, shown newest first.
- "series" are shown below it, in the order they appear in the file,
  each with its parts in order.
- Any key listed in "hidden" is left off the page.
- "two_parters" pairs up one-offs that are part 1 and part 2 of a story.
- Parts of a series or two-parter are labelled "Part 2 of 5" above their
  titles, so any "Part 2 of 5" in the title itself is dropped on the site
  (content/shorts.json keeps the full title).
- A short with "episode": "<episode slug>" is also shown in that episode's
  notes, and its pop-up links back to the episode. (build_episodes.py
  reads this too, so rebuild both after changing it.)

Clicking a short opens it in a pop-up player with its caption, notes and
transcript. While it's open, the address bar shows that short's own page.

Every short also has a page of its own, /shorts/<slug>/, for search engines,
shared links and new tabs. The cards link to it, but a normal click opens the
pop-up instead. A short's "slug" in content/shorts.json is made from its title
the first time this runs, then kept, so its address never changes even if the
title does. Hiding a short removes its page.

The pop-up's text is saved to data/shorts-text.json and only loaded when
someone opens a short, so the page itself stays light.

A caption, note or transcript can link to another short by its key:
[the words](/shorts/?short=KEY). It opens in the same pop-up, and the address
also works by itself: it opens the Shorts page with that short playing.

Run from the website folder:  python3 scripts/build_shorts.py
Uses only the Python standard library.
"""
import html
import json
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from build_episodes import CONTENT as EPISODES, markdown, page_shell, read_episode  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
CONTENT = ROOT / "content" / "shorts.json"
OUT = ROOT / "shorts" / "index.html"
INDEX = ROOT / "index.html"
TEXT = ROOT / "data" / "shorts-text.json"
PAGES = ROOT / "shorts"
SITE = json.loads((ROOT / "content" / "site.json").read_text())["url"].rstrip("/")
PAGE_MARK = "<!-- short's own page -->"   # so pages of shorts that are now hidden can be cleared away


def esc(s):
    return html.escape(s or "", quote=True)


def episode_titles():
    return {f.stem: read_episode(f)["title"] for f in EPISODES.glob("*.md")}


# "Part 1 of 2" at the end of a title: " - Part 1 of 2", " (Part 1 of 2)", " Part 1"
PART_IN_TITLE = re.compile(r"[\s:\u2013\u2014-]*\(?\s*\bpart\s+\d+(?:\s+of\s+\d+)?\s*\)?\s*$", re.I)


def mark_part(item, n, of, **more):
    """Label a short as part n of a series or two-parter, and drop the part from its title."""
    item["full_title"] = item["title"]
    item["title"] = PART_IN_TITLE.sub("", item["title"]) or item["title"]
    item["part_info"] = {"n": n, "of": of, **more}
    item["part_label"] = f"Part {n} of {of}"
    item["series_label"] = f'{more["series"]} · Part {n} of {of}' if "series" in more else item["part_label"]


def add_slugs(data):
    """Give any short without a "slug" one made from its title, and save it."""
    everything = [(s, "") for s in data["shorts"]] + [(i, sr["slug"]) for sr in data["series"] for i in sr["items"]]
    taken = {i["slug"] for i, _ in everything if i.get("slug")}
    new = [(i, series) for i, series in everything if not i.get("slug")]
    for item, series in new:
        s = re.sub(r"[’'‘“”\"]", "", item["title"].lower())
        s = re.sub(r"[^a-z0-9]+", "-", s).strip("-")[:80].strip("-") or item["key"].lower()
        if s == "intro" and series:
            s = f"{series}-intro"
        base, n = s, 2
        while s in taken:
            s, n = f"{base}-{n}", n + 1
        taken.add(s)
        fields = list(item.items())
        item.clear()
        for k, v in fields:                       # keep it next to the title
            item[k] = v
            if k == "title":
                item["slug"] = s
    if new:
        CONTENT.write_text(json.dumps(data, indent=2, ensure_ascii=False) + "\n")


def page_url(item):
    return f'/shorts/{item["slug"]}/'


def load():
    """The visible shorts (newest first) and series (parts in order).
    Parts get "part_info", "part_label" and "series_label" (see mark_part)."""
    data = json.loads(CONTENT.read_text())
    add_slugs(data)
    hidden = set(data.get("hidden", []))
    shorts = sorted(({**s} for s in data["shorts"] if s["key"] not in hidden),
                    key=lambda s: s.get("date", ""), reverse=True)
    by_key = {s["key"]: s for s in shorts}
    for pair in data.get("two_parters", []):
        if all(k in by_key for k in pair):
            for n, k in enumerate(pair, 1):
                mark_part(by_key[k], n, len(pair), others=[x for x in pair if x != k])
    series = []
    for sr in data["series"]:
        items = sorted(({**i} for i in sr["items"] if i["key"] not in hidden), key=lambda i: i.get("part", 0))
        for n, i in enumerate(items, 1):
            mark_part(i, n, len(items), series=sr["name"], link=f'/shorts/#{sr["slug"]}')
        if items:
            series.append({**sr, "items": items})
    return shorts, series, hidden


def write_text(shorts, series):
    """Save the pop-up text for every visible short to data/shorts-text.json."""
    titles = episode_titles()
    slugs = {i["key"]: i["slug"] for i in [*shorts, *(i for sr in series for i in sr["items"])]}
    texts = {s["key"]: text_entry(s, f'Short · {s["part_label"]}' if "part_label" in s else "Short", titles, slugs)
             for s in shorts}
    for sr in series:
        for i in sr["items"]:
            texts[i["key"]] = text_entry(i, i["series_label"], titles, slugs)
    # parts know the part before and after, for the pop-up's "Prev/Next in series" links
    for s in shorts:
        info = s.get("part_info")
        if info:
            pair = sorted([s["key"], *info["others"]], key=lambda k: texts[k]["part"]["n"])
            n = info["n"] - 1
            if n > 0:
                texts[s["key"]]["prev"] = pair[n - 1]
            if n + 1 < len(pair):
                texts[s["key"]]["next"] = pair[n + 1]
    for sr in series:
        for a, b in zip(sr["items"], sr["items"][1:]):
            texts[a["key"]]["next"] = b["key"]
            texts[b["key"]]["prev"] = a["key"]
    for t in texts.values():
        for key in re.findall(r'data-short="([\w-]+)"', json.dumps(t).replace('\\"', '"')):
            if key not in texts:
                print(f'  ! "{t["title"]}" links to a short that isn\'t on the site: {key}')
    TEXT.parent.mkdir(parents=True, exist_ok=True)
    TEXT.write_text(json.dumps(texts, ensure_ascii=False))


def card(item, in_series=False):
    """A short's card. Parts are labelled "Part 2 of 5", with the series name
    too unless the card is already under the series' heading."""
    label = item.get("part_label" if in_series else "series_label")
    part = f'<span class="short-card__part">{html.escape(label, quote=False)}</span>' if label else ""
    return f"""        <li class="short-card">
          <a href="{esc(page_url(item))}" data-short="{esc(item['key'])}">
            <div class="short-card__thumb">
              <img src="{esc(item['cover'])}" alt="" loading="lazy" width="540" height="960">
              <svg class="short-card__play" viewBox="0 0 24 24" aria-hidden="true"><path d="M8 5v14l11-7z"/></svg>
            </div>
            {part}<h3 class="short-card__title">{html.escape(item['title'], quote=False)}</h3>
          </a>
        </li>"""


def section(sid, name, intro, items, in_series):
    meta = f'{len(items)} {"parts" if in_series else "shorts"}'
    blurb = f"\n      <p class=\"shorts-section__blurb\">{html.escape(intro, quote=False)}</p>" if intro else ""
    return f"""  <section class="shorts-section" id="{sid}" aria-labelledby="{sid}-heading">
    <header class="shorts-section__head">
      <h2 id="{sid}-heading">{html.escape(name, quote=False)}</h2>
      <p class="shorts-section__meta">{meta}</p>{blurb}
    </header>
    <ul class="short-grid">
{chr(10).join(card(i, in_series) for i in items)}
    </ul>
  </section>"""


# a link to another short, marked so it opens in the pop-up
SHORT_LINK = re.compile(r'<a href="/shorts/\?short=([\w-]+)">')


def link_shorts(text, slugs):
    """Point links to other shorts at their own pages, marked to open in the pop-up."""
    def fix(m):
        key = m.group(1)
        href = f"/shorts/{slugs[key]}/" if key in slugs else f"/shorts/?short={key}"
        return f'<a href="{href}" data-short="{key}">'
    return SHORT_LINK.sub(fix, text)


def text_entry(item, group, episode_titles, slugs):
    entry = {"title": item["title"], "platform": item["platform"], "video": item["video"],
             "url": item["url"], "page": page_url(item), "group": group}
    slug = item.get("episode")
    if slug in episode_titles:
        entry["episode"] = {"title": episode_titles[slug], "url": f"/episodes/{slug}/"}
    if item.get("part_info"):
        entry["part"] = item["part_info"]
    for field in ("caption", "notes", "transcript"):
        if item.get(field):
            entry[field] = link_shorts(markdown(item[field], 0), slugs)
    return entry


PLAYER = """
<dialog class="short-player" aria-labelledby="short-player-title">
  <div class="short-player__inner">
    <div class="short-player__video"></div>
    <div class="short-player__info">
      <div class="short-player__head">
        <p class="short-player__group"></p>
        <span class="short-player__steps">
          <a class="short-player__prev" href="#" data-short=""><span aria-hidden="true">&larr;</span> Prev in series</a>
          <a class="short-player__next" href="#" data-short="">Next in series <span aria-hidden="true">&rarr;</span></a>
        </span>
      </div>
      <h2 class="short-player__title" id="short-player-title"></h2>
      <div class="short-player__caption"></div>
      <div class="short-player__notes"></div>
      <p class="short-player__episode">From the episode <a href="#"></a></p>
      <details class="short-player__transcript"><summary>Transcript</summary><div></div></details>
      <p class="short-player__link"><a href="#" target="_blank" rel="noopener"></a></p>
    </div>
    <button class="short-player__close" type="button" aria-label="Close">
      <svg viewBox="0 0 24 24" aria-hidden="true"><path d="M6 6l12 12M18 6L6 18"/></svg>
    </button>
  </div>
</dialog>

<script>
(() => {
  const dialog = document.querySelector('.short-player:not(.map-player)');
  const $ = s => dialog.querySelector(s);
  let text = null;
  let home = null;   // the page's own address, to put back when the pop-up closes
  const here = location.pathname;

  async function open(key, fallbackUrl) {
    try {
      text = text || await (await fetch('/data/shorts-text.json', {cache: 'no-cache'})).json();
    } catch (e) { location.href = fallbackUrl; return; }
    const s = text[key];
    if (!s) { location.href = fallbackUrl; return; }
    const src = s.platform === 'youtube'
      ? `https://www.youtube-nocookie.com/embed/${s.video}?autoplay=1&rel=0`
      : `https://www.instagram.com/p/${s.video}/embed/`;
    const video = $('.short-player__video');
    video.className = 'short-player__video is-' + s.platform;
    video.innerHTML = `<iframe src="${src}" title="${s.title.replace(/"/g, '&quot;')}" allow="autoplay; encrypted-media; picture-in-picture; web-share" allowfullscreen></iframe>`;
    $('.short-player__group').textContent = s.group || '';
    for (const [cls, key] of [['.short-player__prev', s.prev], ['.short-player__next', s.next]]) {
      const a = $(cls), to = key && text[key];
      a.hidden = !to;
      if (to) { a.dataset.short = key; a.href = to.page; }
    }
    $('.short-player__title').textContent = s.title;
    $('.short-player__caption').innerHTML = s.caption || '';
    $('.short-player__notes').innerHTML = s.notes ? '<h3>Notes</h3>' + s.notes : '';
    const ep = $('.short-player__episode');
    ep.hidden = !s.episode || here === s.episode.url;   // no link to the page you're on
    if (s.episode) { ep.querySelector('a').href = s.episode.url; ep.querySelector('a').textContent = s.episode.title; }
    const t = $('.short-player__transcript');
    t.hidden = !s.transcript; t.open = false;
    t.querySelector('div').innerHTML = s.transcript || '';
    const link = $('.short-player__link a');
    link.href = s.url;
    link.textContent = s.platform === 'youtube' ? 'Watch on YouTube →' : 'View on Instagram →';
    $('.short-player__info').scrollTop = 0;
    if (!dialog.open) {                     // "Next in series" loads into the open pop-up
      const own = document.querySelector('.short-page__video iframe');   // don't play two at once
      if (own) own.contentWindow.postMessage('{"event":"command","func":"pauseVideo","args":""}', '*');
      dialog.showModal();
    }
    if (home === null) home = location.href;
    history.replaceState(history.state, '', s.page);   // so the address can be copied and shared
  }

  function restoreAddress() {
    if (home !== null) history.replaceState(history.state, '', home);
    home = null;
  }
  function close() { restoreAddress(); dialog.close(); }
  dialog.addEventListener('close', () => {   // also covers the Esc key
    if (dialog.open) return;                 // already showing another short
    restoreAddress();
    $('.short-player__video').innerHTML = '';
  });
  // following a link out of the pop-up: put the address back first, so Back returns to this page
  dialog.addEventListener('click', e => {
    const a = e.target.closest('a[href]:not([data-short])');
    if (a && !a.target && !e.metaKey && !e.ctrlKey && !e.shiftKey) restoreAddress();
  });
  window.addEventListener('popstate', () => { home = null; if (dialog.open) close(); });   // Back button
  dialog.addEventListener('click', e => { if (e.target === dialog) close(); });
  $('.short-player__close').addEventListener('click', close);

  // one listener for the whole page, so cards added later (Explore page) work too
  document.addEventListener('click', e => {
    const a = e.target.closest('a[data-short]');
    if (!a || e.metaKey || e.ctrlKey || e.shiftKey) return;   // let new-tab clicks through
    e.preventDefault();
    open(a.dataset.short, a.href);
  });

  // /shorts/?short=KEY opens that short
  const linked = location.pathname === '/shorts/' && new URLSearchParams(location.search).get('short');
  if (linked) {
    const url = new URL(location.href);
    url.searchParams.delete('short');
    history.replaceState(null, '', url);
    open(linked, '/shorts/');
  }
})();
</script>
"""


HOME_COUNT = 6   # newest one-offs shown on the home page


def write_home(shorts):
    """Fill the Latest Shorts block on the home page (between its markers)."""
    page = INDEX.read_text()
    start, end = "<!-- latest-shorts:start -->", "<!-- latest-shorts:end -->"
    if start not in page or end not in page:
        return
    block = f"""{start}
      <ul class="short-grid short-grid--row">
{chr(10).join(card(s) for s in shorts[:HOME_COUNT])}
      </ul>
{PLAYER}
      {end}"""
    before, rest = page.split(start, 1)
    _, after = rest.split(end, 1)
    INDEX.write_text(before + block + after)


def page_name(item):
    """The short's full title; a series' "Intro" gets the series name too."""
    title, info = item.get("full_title", item["title"]), item.get("part_info", {})
    return f'{info["series"]}: {title}' if title.lower() == "intro" and "series" in info else title


def summary(item, limit=160):
    """The caption (or the start of the transcript) as plain text, for search results and share previews."""
    text = item.get("caption") or item.get("notes") or item.get("transcript") or page_name(item)
    text = html.unescape(re.sub(r"<[^>]+>", " ", markdown(text, 0)))
    text = re.sub(r"\s+", " ", text).strip()
    if len(text) > limit:
        text = text[:limit].rsplit(" ", 1)[0].rstrip(",;:-–— ")
        text += "" if text.endswith((".", "!", "?")) else "…"
    return text


def subjects():
    """{key: the Explore subjects it's under}"""
    from build_explore import SUBJECTS, catalogue, norm, read_list
    lookup, found = catalogue()[2], {}
    for name, items in read_list(SUBJECTS) if SUBJECTS.exists() else []:
        for title in items:
            for kind, key in lookup.get(norm(title), []):
                if kind == "short":
                    found.setdefault(key, set()).add(name)
    return found


def more_like(item, shorts, series, about):
    """(heading, six shorts) for the foot of a short's page: the parts around it
    in its series, or the shorts with most in common (same episode, same subjects)."""
    for sr in series:
        parts = [i["key"] for i in sr["items"]]
        if item["key"] in parts:
            at = parts.index(item["key"])
            start = max(0, min(at - 2, len(parts) - 7))
            return f'More from {sr["name"]}', [i for i in sr["items"][start:start + 7] if i is not item][:6]
    pair = item.get("part_info", {}).get("others", [])
    mine = about.get(item["key"], set())
    rest = [*shorts, *(i for sr in series for i in sr["items"])]
    rest = [s for s in rest if s is not item]     # newest one-offs first, so ties go to them
    rest.sort(key=lambda s: -(100 * (s["key"] in pair)
                              + 10 * bool(item.get("episode") and s.get("episode") == item["episode"])
                              + len(mine & about.get(s["key"], set()))))
    return "More shorts", rest[:6]


def write_pages(shorts, series):
    titles, about = episode_titles(), subjects()
    everything = [*shorts, *(i for sr in series for i in sr["items"])]
    slugs = {i["key"]: i["slug"] for i in everything}
    head, tail = page_shell()
    head = head.replace('<a href="/episodes/" aria-current="page">', '<a href="/episodes/">')
    head = head.replace('<a href="/shorts/">', '<a href="/shorts/" aria-current="page">', 1)
    for item in everything:
        name, desc, video = page_name(item), summary(item), item["video"]
        if item["platform"] == "youtube":
            src = f"https://www.youtube-nocookie.com/embed/{video}?rel=0&enablejsapi=1"
            embed, where = f"https://www.youtube.com/embed/{video}", "Watch on YouTube"
        else:
            src = embed = f"https://www.instagram.com/p/{video}/embed/"
            where = "View on Instagram"
        # tells search engines the page is about this video
        facts = json.dumps({
            "@context": "https://schema.org", "@type": "VideoObject", "name": name, "description": desc,
            "thumbnailUrl": SITE + item["cover"], "uploadDate": item["date"], "embedUrl": embed,
        }, ensure_ascii=False).replace("<", "\\u003c")
        page = head.replace("<title>Canadianimals</title>", f"<title>{html.escape(name, quote=False)} — Canadianimals</title>")
        page = re.sub(r'<meta name="description" content="[^"]*">',
                      lambda m: f'<meta name="description" content="{esc(desc)}">', page)
        page = page.replace("</head>", f'  <script type="application/ld+json">{facts}</script>\n</head>', 1)

        def text(field):
            return link_shorts(markdown(item[field], 8), slugs) if item.get(field) else ""
        label = f'Short · {item["part_label"]}' if "others" in item.get("part_info", {}) else item.get("series_label", "Short")
        bits = []
        if text("caption"):
            bits.append(f'      <div class="short-page__caption">\n{text("caption")}\n      </div>')
        if item.get("episode") in titles:
            bits.append(f'      <p class="short-page__episode">From the episode <a href="/episodes/{item["episode"]}/">'
                        f'{html.escape(titles[item["episode"]], quote=False)}</a></p>')
        for field, heading in (("notes", "Notes"), ("transcript", "Transcript")):
            if text(field):
                bits.append(f'      <section class="short-page__{field}">\n        <h2>{heading}</h2>\n{text(field)}\n      </section>')
        bits.append(f'      <p class="short-page__link"><a href="{esc(item["url"])}">{where} <span aria-hidden="true">&rarr;</span></a></p>')
        heading, others = more_like(item, shorts, series, about)
        body = f"""{PAGE_MARK}
<main class="short-page" data-share-image="{esc(item['cover'])}">
  <div class="short-page__inner">
    <div class="short-page__video is-{item['platform']}">
      <iframe src="{esc(src)}" title="{esc(name)}" allow="autoplay; encrypted-media; picture-in-picture; web-share"
        referrerpolicy="strict-origin-when-cross-origin" allowfullscreen></iframe>
    </div>
    <div class="short-page__info">
      <p class="episode__eyebrow"><a href="/shorts/">All shorts</a></p>
      <p class="short-player__group">{html.escape(label, quote=False)}</p>
      <h1 class="short-page__title">{html.escape(name, quote=False)}</h1>
{chr(10).join(bits)}
    </div>
  </div>
  <section class="short-page__more" aria-labelledby="more-heading">
    <h2 class="episode__heading" id="more-heading">{html.escape(heading, quote=False)}</h2>
    <ul class="short-grid short-grid--row">
{chr(10).join(card(i) for i in others)}
    </ul>
  </section>
</main>
{PLAYER}"""
        out = PAGES / item["slug"] / "index.html"
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(page + body + tail)
    # clear away the pages of shorts that are no longer shown
    for f in PAGES.glob("*/index.html"):
        if f.parent.name not in slugs.values() and PAGE_MARK in f.read_text():
            f.unlink()
            f.parent.rmdir()
    return len(everything)


def main():
    shorts, series, hidden = load()
    write_text(shorts, series)

    chips = [f'<li><a href="#one-offs">One-offs <span>{len(shorts)}</span></a></li>']
    if series:
        chips += ['<li class="shorts-nav__divider" aria-hidden="true"></li>',
                  '<li class="shorts-nav__label">Series</li>']
    chips += [f'<li><a href="#{sr["slug"]}">{html.escape(sr["name"], quote=False)} <span>{len(sr["items"])}</span></a></li>'
              for sr in series]

    head, tail = page_shell()
    head = head.replace('<a href="/episodes/" aria-current="page">', '<a href="/episodes/">')
    head = head.replace('<a href="/shorts/">', '<a href="/shorts/" aria-current="page">', 1)
    head = head.replace("<title>Canadianimals</title>", "<title>Shorts — Canadianimals</title>")
    head = head.replace('content="Canadianimals is a short-form web series celebrating Canadian wilderness and wildlife."',
                        'content="Short videos and series from Canadianimals."')

    main_html = f"""<main class="shorts-page">
  <h1 class="band">Shorts</h1>
  <div class="shorts-nav">
    <div class="shorts-bar">
      <nav aria-label="Shorts sections">
        <ul>
          {chr(10).join('          ' + c for c in chips).strip()}
        </ul>
      </nav>
      <span class="shorts-search__divider" aria-hidden="true"></span>
      <div class="shorts-search" role="search">
        <label class="visually-hidden" for="shorts-search">Search the shorts</label>
        <input id="shorts-search" class="shorts-search__input" type="search" placeholder="Search"
               autocomplete="off" spellcheck="false" enterkeyhint="search">
      </div>
    </div>
  </div>
  <p class="shorts-search__status" role="status"></p>

{section("one-offs", "One-offs", "", shorts, False)}

{chr(10).join(section(sr["slug"], sr["name"], sr.get("blurb", ""), sr["items"], True) for sr in series)}
</main>
{PLAYER}<script src="/assets/js/shorts-search.js" defer></script>
"""
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(head + main_html + tail)
    write_home(shorts)
    write_pages(shorts, series)
    print(f"Shorts page and a page for each short built: {len(shorts)} shorts, {len(series)} series, "
          f"{sum(len(s['items']) for s in series)} series parts, {len(hidden)} hidden.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
