"""Forward addresses from the old Squarespace site to where things live now.

content/redirects.csv lists every old address and its new one, a pair per line:

    old,new
    /wild-turkeys,/episodes/wild-turkeys/

The new address can be a page on this site or a full link (a Patreon post,
say). For each pair this makes a tiny page at the old address that sends
visitors straight on, which search engines treat as "moved for good". (GitHub
Pages has no redirect settings, so this is the usual way to do it there.)

To change where an old address goes, edit the file. Removing a line removes
its forwarding page. A line is skipped, with a warning, if the new address
isn't a page on the site or the old one is now a real page.

Run from the website folder, after the episodes and shorts are built and
before build_site.py:  python3 scripts/build_redirects.py
Uses only the Python standard library.
"""
import csv
import html
import json
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import report  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
LIST = ROOT / "content" / "redirects.csv"
MARK = "<!-- forwarding page -->"   # build_site.py leaves pages with this out of the sitemap
SITE = json.loads((ROOT / "content" / "site.json").read_text())["url"].rstrip("/")


def forwarding_page(target):
    link = html.escape(target)
    full = html.escape(target if target.startswith("http") else SITE + target)
    return f"""<!doctype html>
{MARK}
<html lang="en">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>This page has moved — Canadianimals</title>
  <meta http-equiv="refresh" content="0; url={link}">
  <link rel="canonical" href="{full}">
</head>
<body>
  <p>This page has moved. <a href="{link}">Continue to the new page</a>.</p>
</body>
</html>
"""


def main():
    wanted, problems = {}, []
    with LIST.open(newline="") as f:
        for row in csv.DictReader(f):
            old, new = row["old"].strip().strip("/"), row["new"].strip()
            page = ROOT / old / "index.html"
            if not re.fullmatch(r"[\w-]+(/[\w-]+)*", old):
                problems.append(f"Forwarding: {row['old']!r} isn't an address that can be forwarded")
            elif page.exists() and MARK not in page.read_text():
                problems.append(f"Forwarding: /{old}/ is now a real page, so it wasn't forwarded")
            elif not new.startswith("https://") and not (
                    new.startswith("/") and (ROOT / new.split("#")[0].strip("/") / "index.html").exists()):
                problems.append(f"Forwarding: /{old} points to {new}, which isn't on the site")
            else:
                wanted[page] = new

    for page, target in wanted.items():
        page.parent.mkdir(parents=True, exist_ok=True)
        page.write_text(forwarding_page(target))

    # clear away forwarding pages that are no longer listed, and any folders left empty
    for f in list(ROOT.rglob("index.html")):
        if f not in wanted and MARK in f.read_text():
            f.unlink()
            folder = f.parent
            while folder != ROOT and not any(folder.iterdir()):
                folder.rmdir()
                folder = folder.parent

    for p in problems:
        report.problem(p)
    print(f"{len(wanted)} old addresses forwarded" + (f", {len(problems)} problem(s) listed above." if problems else "."))
    return 0


if __name__ == "__main__":
    sys.exit(main())
