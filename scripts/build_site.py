"""Site-wide finishing touches. Run this last, after the other scripts.

- Builds the About page from content/about.html and the "page not found"
  page (404.html), both with the shared header and footer from index.html.
- Gives every page its share preview (the title, description and image shown
  when a link is posted on social media or in a message). Episode pages use
  the episode's thumbnail, and shorts' pages their cover; every other page uses assets/img/share.jpg.
- Writes sitemap.xml (the list of pages, for search engines) and robots.txt.
- Stamps the links to the site's stylesheet and scripts with a short code
  made from each file's contents (site.css?v=1a2b3c4d). Browsers keep a copy
  of these files for a few minutes; when a file changes, so does its code, so
  visitors get the new one straight away instead of a new page with old styles.

The site's address and whether it is live come from content/site.json. While
"live" is false, robots.txt asks search engines to stay away entirely, so the
test copy isn't indexed alongside the Squarespace site.

Run from the website folder:  python3 scripts/build_site.py
Uses only the Python standard library.
"""
import hashlib
import html
import json
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from build_episodes import page_shell  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
SETTINGS = json.loads((ROOT / "content" / "site.json").read_text())
SITE = SETTINGS["url"].rstrip("/")
LIVE = bool(SETTINGS.get("live"))
SKIP_DIRS = {"assets", "content", "data", "scripts", ".github", ".git"}
FORWARD_MARK = "<!-- forwarding page -->"
SHARE_START, SHARE_END = "<!-- share:start -->", "<!-- share:end -->"


def shell(path, title, description):
    """Header and footer for a page at `path`, with its nav link marked."""
    head, tail = page_shell()
    head = head.replace('<a href="/episodes/" aria-current="page">', '<a href="/episodes/">')
    if path:
        head = head.replace(f'<a href="{path}">', f'<a href="{path}" aria-current="page">', 1)
    head = head.replace("<title>Canadianimals</title>", f"<title>{title}</title>")
    head = re.sub(r'<meta name="description" content="[^"]*">',
                  f'<meta name="description" content="{html.escape(description)}">', head)
    return head, tail


def build_about():
    main = (ROOT / "content" / "about.html").read_text()
    main = re.sub(r"<!--.*?-->\s*", "", main, flags=re.S)   # the editing note at the top
    head, tail = shell("/about/", "About — Canadianimals",
                       "A childhood catching frogs and turning over logs in search of salamanders evolves into "
                       "Canadianimals, a web series celebrating Canadian wilderness and wildlife.")
    (ROOT / "about").mkdir(exist_ok=True)
    (ROOT / "about" / "index.html").write_text(f'{head}<main>\n  <h1 class="band">About</h1>\n{main.rstrip()}\n</main>{tail}')


def build_404():
    head, tail = shell(None, "Page not found — Canadianimals", "This page could not be found.")
    head = head.replace("</title>", '</title>\n  <meta name="robots" content="noindex">', 1)
    links = [("/episodes/", "Episodes"), ("/shorts/", "Shorts"),
             ("/behind-the-scenes/", "Behind The Scenes"), ("/", "Home")]
    items = "\n".join(f'      <li><a class="bts__join" href="{u}">{t}</a></li>' for u, t in links)
    main = f"""<main class="not-found">
  <h1 class="band">Lost the trail</h1>
  <section class="not-found__body">
    <p>There's nothing at this address. It may have moved when the site was rebuilt, or the link may have a typo in it.</p>
    <p>Try picking up the trail from one of these:</p>
    <ul class="not-found__links">
{items}
    </ul>
  </section>
</main>"""
    (ROOT / "404.html").write_text(head + main + tail)


def pages():
    """(file, address) for every page on the site."""
    found = []
    for f in sorted(ROOT.rglob("*.html")):
        rel = f.relative_to(ROOT)
        if rel.parts[0] in SKIP_DIRS:
            continue
        if FORWARD_MARK in f.read_text():   # an old address (build_redirects.py)
            continue
        if f.name == "index.html":
            found.append((f, "/" + "".join(p + "/" for p in rel.parts[:-1])))
        elif f.name == "404.html":
            found.append((f, None))
    return found


def share_tags(page, address):
    title = re.search(r"<title>(.*?)</title>", page, re.S).group(1).strip()
    title = title.replace(" — Canadianimals", "")   # the site name is shown separately
    desc = re.search(r'<meta name="description" content="([^"]*)">', page)
    desc = desc.group(1) if desc else ""
    image = "/assets/img/share.jpg"
    video = re.search(r"youtube-nocookie\.com/embed/([A-Za-z0-9_-]{11})", page)
    if address and address.startswith("/episodes/") and address != "/episodes/" and video:
        if (ROOT / "assets" / "img" / "youtube" / f"{video.group(1)}.jpg").exists():
            image = f"/assets/img/youtube/{video.group(1)}.jpg"
    own = re.search(r'data-share-image="([^"]+)"', page)   # a short's cover
    if own:
        image = own.group(1)
    tags = [
        f'<meta property="og:site_name" content="Canadianimals">',
        f'<meta property="og:type" content="website">',
        f'<meta property="og:title" content="{title}">',
        f'<meta property="og:description" content="{desc}">',
        f'<meta property="og:image" content="{SITE}{image}">',
        f'<meta name="twitter:card" content="summary_large_image">',
    ]
    if address:
        tags.insert(2, f'<meta property="og:url" content="{SITE}{address}">')
        tags.append(f'<link rel="canonical" href="{SITE}{address}">')
    return "\n".join("  " + t for t in tags)


def add_share_tags(found):
    for f, address in found:
        page = f.read_text()
        if SHARE_START not in page:
            print(f"  {f.relative_to(ROOT)} has no share markers; skipped")
            continue
        block = f"{SHARE_START}\n{share_tags(page, address)}\n  {SHARE_END}"
        page = re.sub(re.escape(SHARE_START) + ".*?" + re.escape(SHARE_END), lambda m: block, page, flags=re.S)
        f.write_text(page)


ASSET_LINK = re.compile(r'((?:href|src)=")(/?assets/(?:css|js)/[^"?]+)(?:\?v=[0-9a-f]+)?(")')


def version_assets(found):
    codes = {}

    def stamp(m):
        path = m.group(2).lstrip("/")
        if path not in codes:
            f = ROOT / path
            codes[path] = hashlib.sha1(f.read_bytes()).hexdigest()[:8] if f.exists() else None
        code = codes[path]
        return f"{m.group(1)}{m.group(2)}{'?v=' + code if code else ''}{m.group(3)}"

    for f, _ in found:
        page = f.read_text()
        new = ASSET_LINK.sub(stamp, page)
        if new != page:
            f.write_text(new)


def write_sitemap(found):
    urls = "\n".join(f"  <url><loc>{SITE}{a}</loc></url>" for _, a in found if a)
    (ROOT / "sitemap.xml").write_text(
        '<?xml version="1.0" encoding="UTF-8"?>\n'
        '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n'
        f"{urls}\n</urlset>\n")


def write_robots():
    if LIVE:
        text = f"User-agent: *\nAllow: /\n\nSitemap: {SITE}/sitemap.xml\n"
    else:
        text = ("# Test copy of the site: search engines are asked to stay away.\n"
                "# This is replaced automatically once content/site.json says \"live\": true.\n"
                "User-agent: *\nDisallow: /\n")
    (ROOT / "robots.txt").write_text(text)


def main():
    build_about()
    build_404()
    found = pages()
    add_share_tags(found)
    version_assets(found)
    write_sitemap(found)
    write_robots()
    print(f"About and 404 pages built; share previews on {len(found)} pages; "
          f"sitemap.xml and robots.txt written for {SITE} ({'live' if LIVE else 'test copy, hidden from search engines'}).")
    return 0


if __name__ == "__main__":
    sys.exit(main())
