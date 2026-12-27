# Canadianimals website

A plain HTML site published with GitHub Pages. Every 3 hours or so, GitHub
checks YouTube and Patreon, adds anything new, rebuilds the pages and publishes them.
When something new goes live, or something goes wrong, GitHub opens an issue
and emails you.

## Where things live

| To change…                         | Edit                                   |
|------------------------------------|----------------------------------------|
| An episode's title, text, notes, transcript | `content/episodes/<episode>.md` |
| Shorts, series, captions, hiding a Short | `content/shorts.json`           |
| The Behind The Scenes intro        | `content/behind-the-scenes.md`         |
| Hiding a Patreon post              | `data/patreon-hidden.txt`              |
| The About page                     | `content/about.html`                   |
| Explore page subjects              | `content/explore.md`                   |
| Explore page map pins              | `content/map.md`                       |
| Header, footer, home page          | `index.html` (every other page copies its header and footer) |
| Colours and layout                 | `assets/css/site.css`                  |
| Where old Squarespace addresses forward to | `content/redirects.csv`        |
| The site's address, live or test   | `content/site.json`                    |
| The contact form (Web3Forms access key) | `index.html`, near the bottom |

Folders such as `blog/`, `oneoffs/` and `alberta-2022/` only hold small
forwarding pages for addresses from the old Squarespace site. They're made from
`content/redirects.csv`, so edit that rather than the folders.

Pushing a change to GitHub rebuilds and republishes the site within a few
minutes. You can also run it by hand: on GitHub, open **Actions → Update and
publish the site → Run workflow**.

To preview locally, from this folder:

    python3 scripts/build_episodes.py
    python3 scripts/build_shorts.py
    python3 scripts/build_explore.py
    python3 scripts/build_redirects.py
    python3 scripts/build_site.py
    python3 -m http.server 8000

then open http://localhost:8000.

## Going live (switching www.canadianimals.com over from Squarespace)

The site currently runs as a test copy at new.canadianimals.com, hidden from
search engines. To switch:

1. In `content/site.json`, set `"url": "https://www.canadianimals.com"` and
   `"live": true`, and push. This replaces the "stay away" robots.txt with one
   that lets search engines in and points them at the sitemap.
2. On GitHub: **Settings → Pages → Custom domain**, change it to
   `www.canadianimals.com`, and tick **Enforce HTTPS** once it's offered.
3. At the domain's DNS settings, point `www` at GitHub Pages instead of
   Squarespace (and the bare domain too), as GitHub's Pages docs describe.
4. At https://web3forms.com, change the contact form's website address to
   `www.canadianimals.com`, then send yourself a test message from the live site.
5. Add the analytics script, if you want one.
6. Remove the `new` DNS record once everything works.
