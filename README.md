# kestrel-desk-en

English edition of the news site (test build). Same generator as the Arabic site.

- `site.json` — language, strings, sections, canonical origin
- `content/articles/*.md` — articles, Markdown + front matter
- `content/pages/*.md` — static pages
- `build.py` — generator (Python 3 standard library only), writes `_site/`
- `admin/` — Decap CMS panel at `/admin/`

Local build: `python3 build.py`
