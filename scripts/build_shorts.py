"""Build the Shorts page (/shorts/) from content/shorts.json.

- "shorts" is the main list of standalone shorts, shown newest first.
- "series" are shown below it, in the order they appear in the file,
  each with its parts in order.
- Any key listed in "hidden" is left off the page.
- A short with "episode": "<episode slug>" is also shown in that episode's
  notes, and its pop-up links back to the episode. (build_episodes.py
  reads this too, so rebuild both after changing it.)

Clicking a short opens it in a pop-up player with its caption, notes and
transcript. Without JavaScript the cards simply link to Instagram/YouTube.
The pop-up's text is saved to data/shorts-text.json and only loaded when
someone opens a short, so the page itself stays light.

Run from the website folder:  python3 scripts/build_shorts.py
Uses only the Python standard library.
"""
import html
import json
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


def load():
    """The visible shorts (newest first) and series (parts in order)."""
    data = json.loads(CONTENT.read_text())
    hidden = set(data.get("hidden", []))
    shorts = sorted((s for s in data["shorts"] if s["key"] not in hidden),
                    key=lambda s: s.get("date", ""), reverse=True)
    series = []
    for sr in data["series"]:
        items = sorted((i for i in sr["items"] if i["key"] not in hidden), key=lambda i: i.get("part", 0))
        if items:
            series.append({**sr, "items": items})
    return shorts, series, hidden


def write_text(shorts, series):
    """Save the pop-up text for every visible short to data/shorts-text.json."""
    titles = episode_titles()
    texts = {s["key"]: text_entry(s, "Short", titles) for s in shorts}
    for sr in series:
        for i in sr["items"]:
            texts[i["key"]] = text_entry(i, f'{sr["name"]} · Part {i["part"]}', titles)
    TEXT.parent.mkdir(parents=True, exist_ok=True)
    TEXT.write_text(json.dumps(texts, ensure_ascii=False))


def card(item, show_part=False):
    part = f'<span class="short-card__part">Part {item["part"]}</span>' if show_part and item.get("part") else ""
    return f"""        <li class="short-card">
          <a href="{esc(item['url'])}" data-short="{esc(item['key'])}">
            <div class="short-card__thumb">
              <img src="{esc(item['cover'])}" alt="" loading="lazy" width="540" height="960">
              <svg class="short-card__play" viewBox="0 0 24 24" aria-hidden="true"><path d="M8 5v14l11-7z"/></svg>
            </div>
            {part}<h3 class="short-card__title">{html.escape(item['title'], quote=False)}</h3>
          </a>
        </li>"""


def section(sid, name, intro, items, show_part):
    meta = f'{len(items)} {"parts" if show_part else "shorts"}'
    blurb = f"\n      <p class=\"shorts-section__blurb\">{html.escape(intro, quote=False)}</p>" if intro else ""
    return f"""  <section class="shorts-section" id="{sid}" aria-labelledby="{sid}-heading">
    <header class="shorts-section__head">
      <h2 id="{sid}-heading">{html.escape(name, quote=False)}</h2>
      <p class="shorts-section__meta">{meta}</p>{blurb}
    </header>
    <ul class="short-grid">
{chr(10).join(card(i, show_part) for i in items)}
    </ul>
  </section>"""


def text_entry(item, group, episode_titles):
    entry = {"title": item["title"], "platform": item["platform"], "video": item["video"],
             "url": item["url"], "group": group}
    slug = item.get("episode")
    if slug in episode_titles:
        entry["episode"] = {"title": episode_titles[slug], "url": f"/episodes/{slug}/"}
    for field in ("caption", "notes", "transcript"):
        if item.get(field):
            entry[field] = markdown(item[field], 0)
    return entry


PLAYER = """
<dialog class="short-player" aria-labelledby="short-player-title">
  <div class="short-player__inner">
    <div class="short-player__video"></div>
    <div class="short-player__info">
      <p class="short-player__group"></p>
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
  const dialog = document.querySelector('.short-player');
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
    dialog.showModal();
  }

  function close() { dialog.close(); }
  dialog.addEventListener('close', () => { $('.short-player__video').innerHTML = ''; });
  dialog.addEventListener('click', e => { if (e.target === dialog) close(); });
  $('.short-player__close').addEventListener('click', close);

  document.querySelectorAll('[data-short]').forEach(a => a.addEventListener('click', e => {
    if (e.metaKey || e.ctrlKey || e.shiftKey) return;   // let new-tab clicks through
    e.preventDefault();
    open(a.dataset.short, a.href);
  }));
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
  <nav class="shorts-nav" aria-label="Shorts sections">
    <ul>
      {chr(10).join('      ' + c for c in chips).strip()}
    </ul>
  </nav>

{section("one-offs", "One-offs", "", shorts, False)}

{chr(10).join(section(sr["slug"], sr["name"], sr.get("blurb", ""), sr["items"], True) for sr in series)}
</main>
{PLAYER}"""
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(head + main_html + tail)
    write_home(shorts)
    print(f"Shorts page built: {len(shorts)} shorts, {len(series)} series, "
          f"{sum(len(s['items']) for s in series)} series parts, {len(hidden)} hidden.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
