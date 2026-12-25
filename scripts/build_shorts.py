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
transcript. Without JavaScript the cards simply link to Instagram/YouTube.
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


def load():
    """The visible shorts (newest first) and series (parts in order).
    Parts get "part_info", "part_label" and "series_label" (see mark_part)."""
    data = json.loads(CONTENT.read_text())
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
    texts = {s["key"]: text_entry(s, f'Short · {s["part_label"]}' if "part_label" in s else "Short", titles)
             for s in shorts}
    for sr in series:
        for i in sr["items"]:
            texts[i["key"]] = text_entry(i, i["series_label"], titles)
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
          <a href="{esc(item['url'])}" data-short="{esc(item['key'])}">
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


def text_entry(item, group, episode_titles):
    entry = {"title": item["title"], "platform": item["platform"], "video": item["video"],
             "url": item["url"], "group": group}
    slug = item.get("episode")
    if slug in episode_titles:
        entry["episode"] = {"title": episode_titles[slug], "url": f"/episodes/{slug}/"}
    if item.get("part_info"):
        entry["part"] = item["part_info"]
    for field in ("caption", "notes", "transcript"):
        if item.get(field):
            entry[field] = SHORT_LINK.sub(r'<a href="/shorts/?short=\1" data-short="\1">', markdown(item[field], 0))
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
      if (to) { a.dataset.short = key; a.href = to.url; }
    }
    $('.short-player__title').textContent = s.title;
    $('.short-player__caption').innerHTML = s.caption || '';
    $('.short-player__notes').innerHTML = s.notes ? '<h3>Notes</h3>' + s.notes : '';
    const ep = $('.short-player__episode');
    ep.hidden = !s.episode || location.pathname === s.episode.url;   // no link to the page you're on
    if (s.episode) { ep.querySelector('a').href = s.episode.url; ep.querySelector('a').textContent = s.episode.title; }
    const t = $('.short-player__transcript');
    t.hidden = !s.transcript; t.open = false;
    t.querySelector('div').innerHTML = s.transcript || '';
    const link = $('.short-player__link a');
    link.href = s.url;
    link.textContent = s.platform === 'youtube' ? 'Watch on YouTube →' : 'View on Instagram →';
    $('.short-player__info').scrollTop = 0;
    if (!dialog.open) dialog.showModal();   // "Next in series" loads into the open pop-up
  }

  function close() { dialog.close(); }
  dialog.addEventListener('close', () => { $('.short-player__video').innerHTML = ''; });
  dialog.addEventListener('click', e => { if (e.target === dialog) close(); });
  $('.short-player__close').addEventListener('click', close);

  // one listener for the whole page, so cards added later (Explore page) work too
  document.addEventListener('click', e => {
    const a = e.target.closest('a[data-short]');
    if (!a || e.metaKey || e.ctrlKey || e.shiftKey) return;   // let new-tab clicks through
    e.preventDefault();
    open(a.dataset.short, a.href);
  });

  // /shorts/?short=KEY opens that short; closing it tidies the address
  const linked = location.pathname === '/shorts/' && new URLSearchParams(location.search).get('short');
  if (linked) {
    open(linked, '/shorts/');
    dialog.addEventListener('close', () => {
      const url = new URL(location.href);
      url.searchParams.delete('short');
      history.replaceState(null, '', url);
    }, { once: true });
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
    print(f"Shorts page built: {len(shorts)} shorts, {len(series)} series, "
          f"{sum(len(s['items']) for s in series)} series parts, {len(hidden)} hidden.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
