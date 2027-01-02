#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Static builder for the Jafar Bdran news network.

One generator, one site.json per language site. Reads Markdown + front matter
from content/ and writes a static site to _site/. Standard library only.
"""
import os, re, json, html, shutil, datetime, urllib.request
from urllib.parse import quote

ROOT = os.path.dirname(os.path.abspath(__file__))
CONTENT = os.path.join(ROOT, "content")
OUT = os.path.join(ROOT, "_site")
CFG = json.load(open(os.path.join(ROOT, "site.json"), encoding="utf-8"))

BASE = os.environ.get("SITE_BASE", "").rstrip("/")
NOINDEX = os.environ.get("SITE_NOINDEX", "") not in ("", "0", "false")
ENABLED_LANGS = [x.strip() for x in os.environ.get("SITE_LANGS", CFG["lang"]).split(",") if x.strip()]

LANG = CFG["lang"]
DIR = CFG["dir"]
T = CFG["t"]
SITE = CFG
ORIGIN = CFG["origin"]
NAV = CFG["nav"]
SECTIONS = {k: tuple(v) for k, v in CFG["sections"].items()}
MONTHS = CFG["months"]

SAME_AS = [
    "https://www.jafarbdran.com/",
    "https://x.com/Jafarbdran3",
    "https://instagram.com/jafar_bdran",
    "https://www.facebook.com/jafarbadran4",
    "https://www.linkedin.com/in/jafar-bader2/",
    "https://t.me/jafarbdran",
    "https://t.me/jbjafarbdran",
]


LANGS = [
    ("ar", "AR", "https://news.jafarbdran.com"),
    ("en", "EN", "https://en-news.jafarbdran.com"),
    ("es", "ES", "https://es-news.jafarbdran.com"),
    ("de", "DE", "https://de-news.jafarbdran.com"),
    ("fr", "FR", "https://fr-news.jafarbdran.com"),
    ("ru", "RU", "https://ru-news.jafarbdran.com"),
    ("pt", "PT", "https://pt-news.jafarbdran.com"),
]

# ---- cross-language links -------------------------------------------------
# hreflang comes from content/langindex.json, which is generated from all seven
# sites: it records the paths each site really serves, and the few articles whose
# slug differs between languages. A sibling link is only written when the index
# says that site serves that path, so an alternate can never point at a 404.
ALT_STATS = {"paired": 0, "self": 0}
try:
    LANGINDEX = json.load(open(os.path.join(CONTENT, "langindex.json"), encoding="utf-8"))
except Exception:
    LANGINDEX = None
    print("WARNING: content/langindex.json missing: hreflang falls back to self only")


AUTHOR_SAMEAS = [
    "https://www.jafarbdran.com/",
    "https://x.com/Jafarbdran3",
    "https://instagram.com/jafar_bdran",
    "https://www.facebook.com/jafarbadran4",
    "https://www.linkedin.com/in/jafar-bader2/",
    "https://t.me/jafarbdran",
    "https://t.me/jbjafarbdran",
    "https://www.crunchbase.com/person/jafar-bdran",
]


def iso_dt(v):
    v = (v or "").strip()
    if not v:
        return ""
    return v if len(v) > 10 else v + "T00:00:00+03:00"


def iso_ms(v):
    v = (v or "").strip()
    if not v:
        return ""
    base = v if len(v) > 10 else v + "T00:00:00+03:00"
    if "." not in base:
        base = base.replace("+03:00", ".000+03:00")
    return base


def rfc822(v):
    v = (v or "").strip()
    try:
        dt = datetime.datetime.fromisoformat(v if len(v) > 10 else v + "T00:00:00+03:00")
        return dt.strftime("%a, %d %b %Y %H:%M:%S %z")
    except Exception:
        return v


def enrich_served():
    """Learn what the other language sites serve, so hreflang survives a stale index."""
    if not LANGINDEX:
        return
    for code, _label, base in LANGS:
        if code == LANG or code not in ENABLED_LANGS:
            continue
        try:
            req = urllib.request.Request(base + "/sitemap.xml",
                                         headers={"User-Agent": "Mozilla/5.0 (site-build)"})
            with urllib.request.urlopen(req, timeout=10) as resp:
                xml = resp.read().decode("utf-8", "ignore")
        except Exception:
            continue
        bucket = LANGINDEX["served"].setdefault(code, {})
        for loc in re.findall(r"<loc>([^<]+)</loc>", xml):
            if not loc.startswith(base):
                continue
            p = loc[len(base):]
            if p.endswith(".html") and p not in bucket:
                bucket[p] = ""


def alternates(path, date=None):
    """Alternate-language links for one page, from the index, never from its slug."""
    self_base = next(b for c, _l, b in LANGS if c == LANG)
    lines = ['  <link rel="alternate" hreflang="%s" href="%s%s">' % (LANG, self_base, path)]
    targets = {}
    universal = set(LANGINDEX.get("universal", [])) if LANGINDEX else set()
    if LANGINDEX:
        served = LANGINDEX["served"]
        if path in universal:
            # home, section and static pages sit at the same path on every site
            targets = {c: path for c, _l, _b in LANGS if c != LANG and c in ENABLED_LANGS}
        else:
            for g in LANGINDEX.get("groups", []):
                if g["paths"].get(LANG) == path:
                    targets = {c: p for c, p in g["paths"].items() if c != LANG and c in ENABLED_LANGS}
                    break
            else:
                for code, _label, _base in LANGS:
                    if code == LANG or code not in ENABLED_LANGS:
                        continue
                    known = served.get(code, {})
                    if path in known:
                        targets[code] = path
    for code, _label, base in LANGS:
        p = targets.get(code)
        if not p:
            continue
        if LANGINDEX and path not in universal and p not in served.get(code, {}):
            raise SystemExit("BUILD FAILED: hreflang %s -> %s is not a path %s serves in "
                             "content/langindex.json" % (path, p, code))
        lines.append('  <link rel="alternate" hreflang="%s" href="%s%s">' % (code, base, p))
    default = path if LANG == "ar" else targets.get("ar")
    if default and "ar" in ENABLED_LANGS:
        lines.append('  <link rel="alternate" hreflang="x-default" href="%s%s">'
                     % (next(b for c, _l, b in LANGS if c == "ar"), default))
    ALT_STATS["paired" if len(lines) > 1 else "self"] += 1
    return "\n".join(lines)





def art_sections(a):
    """Every section an article belongs to: its own category plus any extra sections."""
    out = []
    cat = a.get("category") or ""
    if cat:
        out.append(cat)
    extra = a.get("sections") or []
    if isinstance(extra, str):
        extra = [extra]
    for s in extra:
        if s and s not in out:
            out.append(s)
    return out


def section_url(cat):
    s = SECTIONS.get(cat)
    return "/sections/%s.html" % (s[0] if s else "misc")


def esc(t):
    return html.escape(t or "", quote=True)


def strip_md(t):
    return re.sub(r"<[^>]+>", "", t or "")


def parse_front_matter(text):
    if not text.startswith("---"):
        return {}, text
    end = text.find("\n---", 3)
    raw, body = text[3:end], text[end + 4:]
    data = {}
    for line in raw.splitlines():
        if not line.strip() or line.startswith(" ") or ":" not in line:
            continue
        k, v = line.split(":", 1)
        v = v.strip()
        try:
            data[k.strip()] = json.loads(v)
        except Exception:
            data[k.strip()] = v.strip('"')
    return data, body.lstrip("\n")


def md_body(text):
    out = []
    for block in re.split(r"\n\s*\n", text):
        b = block.strip()
        if not b:
            continue
        if b.startswith("<"):
            out.append(b)
        elif b.startswith("### "):
            out.append("<h3>%s</h3>" % esc(b[4:]))
        elif b.startswith("## "):
            out.append("<h2>%s</h2>" % esc(b[3:]))
        elif b.startswith("- "):
            items = "".join("<li>%s</li>" % esc(l[2:].strip()) for l in b.splitlines() if l.strip().startswith("-"))
            out.append("<ul>%s</ul>" % items)
        else:
            para = esc(re.sub(r"\s*\n\s*", " ", b))
            para = re.sub(r"\*\*(.+?)\*\*", r"<strong>\1</strong>", para)
            para = re.sub(r"\[([^\]]+)\]\(([^)\s]+)\)", r'<a href="\2">\1</a>', para)  # md_link
            out.append("<p>%s</p>" % para)
    return "\n".join(out)


def load(kind):
    d = os.path.join(CONTENT, kind)
    items = []
    if not os.path.isdir(d):
        return items
    for fn in sorted(os.listdir(d)):
        if not fn.endswith(".md"):
            continue
        fm, body = parse_front_matter(open(os.path.join(d, fn), encoding="utf-8").read())
        fm["_file"] = fn
        fm["body"] = body
        items.append(fm)
    return items


def article_path(a):
    y, m, _ = (a["date"] + "-01-01").split("-")[:3]
    return "/%s/%s/%s.html" % (y, m, a["slug"])


def fmt_date(iso):
    try:
        d = datetime.date.fromisoformat(iso[:10])
    except Exception:
        return iso
    if LANG == "ar":
        ar = ["كانون الثاني", "شباط", "آذار", "نيسان", "أيار", "حزيران",
              "تموز", "آب", "أيلول", "تشرين الأول", "تشرين الثاني", "كانون الأول"]
        return "%d %s %d" % (d.day, ar[d.month - 1], d.year)
    return "%d %s %d" % (d.day, MONTHS[d.month - 1], d.year)


def read_time(body):
    return max(1, round(len(strip_md(body).split()) / 200))


def head(title, desc, path, canonical=None, extra="", robots=None, date=None, no_alternates=False, og_type="website", image="", image_alt=""):
    canon = canonical if canonical is not None else ORIGIN + path
    alt = "" if no_alternates else alternates(path, date)
    if robots is None:
        robots = "noindex,nofollow" if NOINDEX else ""
    ogt = '<meta property="og:type" content="%s">' % og_type
    tw = ('<meta name="twitter:title" content="%s">\n<meta name="twitter:description" content="%s">\n'
          % (esc(title), esc(desc)))
    if image:
        tw += ('<meta property="og:image" content="%s">\n<meta property="og:image:width" content="1600">\n'
               '<meta property="og:image:height" content="900">\n<meta property="og:image:alt" content="%s">\n'
               '<meta name="twitter:image" content="%s">\n' % (image, esc(image_alt or title), image))
    extra = (ogt + "\n" + tw + extra) if extra else ogt + "\n" + tw
    robots_tag = ('<meta name="robots" content="%s">' % robots) if robots else ""
    return """<!DOCTYPE html>
<html lang="%s" dir="%s">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>%s</title>
<meta name="description" content="%s">
<meta name="author" content="%s">
%s
<link rel="canonical" href="%s">
%s
<link rel="icon" href="/favicon.ico" sizes="any">
<link rel="icon" type="image/png" sizes="48x48" href="/favicon-48.png">
<link rel="icon" type="image/png" sizes="96x96" href="/favicon-96.png">
<link rel="icon" type="image/png" sizes="192x192" href="/favicon-192.png">
<link rel="apple-touch-icon" sizes="180x180" href="/apple-touch-icon.png">
<link rel="manifest" href="/site.webmanifest">
<link rel="alternate" type="application/rss+xml" title="%s" href="/feed.xml">
<meta property="og:site_name" content="%s">
<meta property="og:title" content="%s">
<meta property="og:description" content="%s">
<meta property="og:url" content="%s">
<meta name="twitter:card" content="summary_large_image">
<link rel="stylesheet" href="/assets/style.css">
%s
</head>
<body>
<script>try{if(localStorage.getItem('jb-mode')==='day')document.body.classList.add('day');}catch(e){}</script>
""" % (LANG, DIR, esc(title), esc(desc), esc(SITE["author"]), robots_tag, esc(canon), alt,
       esc(SITE["name"]), esc(SITE["name"]), esc(title), esc(desc), esc(canon), extra)


def header(active=""):
    langs = "".join(
        '<a class="lang%s" href="%s/" hreflang="%s">%s</a>' % (" on" if code == LANG else "", base, code, label)
        for code, label, base in LANGS if code in ENABLED_LANGS
    )
    nav = '<a class="pill%s" href="/">%s</a>' % (" on" if active == "" else "", esc(T["home"])) + "".join(
        '<a class="pill%s" href="%s">%s</a>' % (" on" if active == c else "", section_url(c), esc(c))
        for c in NAV
    )
    return """<header class="topbar">
  <div class="wrap bar">
    <button class="icon-btn menu-btn" id="menuBtn" aria-label="%s" aria-expanded="false"><svg viewBox="0 0 24 24" width="18" height="18" aria-hidden="true" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round"><circle cx="12" cy="12" r="9"/><path d="M3.2 12h17.6"/><path d="M12 3c2.5 2.4 3.9 5.6 3.9 9s-1.4 6.6-3.9 9c-2.5-2.4-3.9-5.6-3.9-9s1.4-6.6 3.9-9z"/></svg></button>
    <div class="langs">%s</div>
    <a class="brand" href="/">
      <img class="brand-logo logo-night" src="/assets/logo-dark.svg" alt="%s" height="42">
      <img class="brand-logo logo-day" src="/assets/logo-light.svg" alt="%s" height="42">
      <span class="brand-text"><strong>%s</strong><small>%s</small></span>
    </a>
    <div class="tools">
      <button class="icon-btn" id="modeBtn" aria-label="%s"><svg viewBox="0 0 24 24" width="18" height="18" aria-hidden="true"><path d="M12 3a9 9 0 1 0 9 9 7 7 0 0 1-9-9z" fill="currentColor"/></svg></button>
      <button class="icon-btn" id="searchBtn" aria-label="%s"><svg viewBox="0 0 24 24" width="18" height="18" aria-hidden="true"><path d="M10 4a6 6 0 1 1 0 12 6 6 0 0 1 0-12zm0-2a8 8 0 1 0 5.3 14l4.4 4.4 1.4-1.4-4.4-4.4A8 8 0 0 0 10 2z" fill="currentColor"/></svg></button>
    </div>
  </div>
  <div class="searchbar" id="searchBar" hidden>
    <div class="wrap"><input id="q" type="search" placeholder="%s" autocomplete="off"><div id="results" class="results"></div></div>
  </div>
  <nav class="sections" aria-label="Sections"><div class="wrap scrollx">%s</div></nav>
</header>
""" % (esc(T["menu"]), langs, esc(T["logo_alt"]), esc(T["logo_alt"]), esc(SITE["name"]), esc(SITE["tagline"]),
       esc(T["mode"]), esc(T["search"]), esc(T["search_ph"]), nav)



def legal_links():
    """Footer links to the terms and privacy pages."""
    return ('<a href="/p/terms.html">%s</a> · <a href="/p/privacy.html">%s</a>'
            % (LEGAL_LABELS[0], LEGAL_LABELS[1]))


LEGAL_LABELS = ('Условия использования', 'Конфиденциальность')


def footer():
    return """<footer class="site-foot">
  <div class="wrap foot-grid">
    <div class="foot-brand">
      <img class="logo-night" src="/assets/logo-dark.svg" alt="" height="38">
      <img class="logo-day" src="/assets/logo-light.svg" alt="" height="38">
      <div><strong>%s</strong><small>%s</small></div>
    </div>
    <div class="foot-links">
      <a href="/p/about.html">%s</a>
      <a href="/p/editorial-policy.html">%s</a>
      <a href="/p/contact.html">%s</a>
      <a href="/feed.xml">RSS</a>
    </div>
    <div class="foot-ifj">
      <span class="ifj-badge">IFJ</span>
      <a href="https://www.ifj.org/" rel="noopener">%s</a>
    </div>
  </div>
  <div class="wrap foot-bottom">
    <span>© %d %s — %s</span>
    <span class="foot-note">%s</span>
  </div>
</footer>
<script src="/assets/app.js" defer></script>
</body>
</html>
""" % (esc(SITE["name"]), esc(SITE["tagline"]), esc(T["about"]), esc(T["policy"]), esc(T["contact"]), esc(T["ifj"]),
       datetime.date.today().year, esc(SITE["name"]), esc(T["rights"]), legal_links())


def card(a, big=False, label=None):
    return """<article class="card%s">
  <a class="card-link" href="%s">
    <div class="thumb"><img src="%s" alt="" loading="lazy" width="640" height="360"></div>
    <div class="card-body">
      <span class="chip">%s</span>
      <h3>%s</h3>
      <p>%s</p>
      <div class="meta"><span class="by">%s</span><span class="dot"></span><time datetime="%s">%s</time></div>
    </div>
  </a>
</article>
""" % (" card-lg" if big else "", article_path(a), esc(a.get("cover", "")), esc(label or a.get("category", "")),
       esc(a.get("title", "")), esc(a.get("summary", "")), esc(SITE["author"]), esc(a["date"]), esc(fmt_date(a["date"])))


COVER_IMG_RE = re.compile(r'<img([^>]*?)src="(/assets/covers/[^"]+?\.webp)"([^>]*?)>')


def add_srcset(html):
    """Give every cover image a 640w variant and a sizes hint so phones fetch a small file."""
    def repl(m):
        path = m.group(2)
        variant = path[:-5] + "-640.webp"
        if not os.path.exists(os.path.join(ROOT, variant.lstrip("/"))):
            return m.group(0)
        return ('<img%ssrc="%s" srcset="%s 640w, %s 1200w" '
                'sizes="(max-width:720px) 100vw, 640px" decoding="async"%s>'
                % (m.group(1), path, variant, path, m.group(3)))
    return COVER_IMG_RE.sub(repl, html)


def write(path, content):
    if path.endswith('.html'):
        content = add_srcset(content)
    full = os.path.join(OUT, path.lstrip("/"))
    os.makedirs(os.path.dirname(full) or OUT, exist_ok=True)
    open(full, "w", encoding="utf-8").write(content)


def homepage(arts):
    lead, top, latest = arts[0], arts[1:4], arts[4:12]
    by_sec = {}
    for a in arts:
        for _sec in art_sections(a):
            by_sec.setdefault(_sec, []).append(a)
    top_html = "".join(card(a) for a in top)
    latest_html = "".join(
        """<li class="row">
  <a href="%s"><div class="row-thumb"><img src="%s" alt="" loading="lazy" width="220" height="140"></div>
  <div class="row-txt"><span class="chip">%s</span><h4>%s</h4><div class="meta"><time datetime="%s">%s</time></div></div></a>
</li>""" % (article_path(a), esc(a.get("cover", "")), esc(a["category"]), esc(a["title"]), a["date"], esc(fmt_date(a["date"])))
        for a in latest)
    blocks = []
    for cat in NAV:
        items = by_sec.get(cat, [])
        if not items:
            continue
        blocks.append("""<section class="sec-block">
  <div class="sec-head"><h2>%s</h2><a class="more" href="%s">%s %s</a></div>
  <div class="grid-3">%s</div>
</section>""" % (esc(cat), section_url(cat), esc(T["all"]), esc(cat), "".join(card(a, label=cat) for a in items[:3])))
    body = """<main class="wrap">
  <section class="lead-wrap">%s</section>
  <section class="sec-block"><div class="sec-head"><h2>%s</h2></div><div class="grid-3">%s</div></section>
  <section class="sec-block"><div class="sec-head"><h2>%s</h2><a class="more" href="/feed.xml">RSS</a></div><ul class="rows">%s</ul></section>
  %s
</main>""" % (card(lead, big=True), esc(T["lead"]), top_html, esc(T["latest"]), latest_html, "\n".join(blocks))
    return head(SITE["name"] + " | " + SITE["tagline"], SITE["desc"], "/", extra=site_schema()) + header() + body + footer()


def article_page(a, arts):
    href = article_path(a)
    schema = {
        "@context": "https://schema.org", "@type": "NewsArticle",
        "headline": a["title"], "description": a.get("summary", ""),
        "datePublished": iso_dt(a["date"]), "dateModified": iso_dt(a.get("updated") or a["date"]),
        "inLanguage": LANG, "mainEntityOfPage": ORIGIN + href,
        "image": [ORIGIN + a.get("cover", "")],
        "author": {"@type": "Person", "name": SITE["author"], "description": CFG.get("person_desc", ""), "url": "https://www.jafarbdran.com/", "sameAs": AUTHOR_SAMEAS},
        "publisher": {"@type": "NewsMediaOrganization", "name": SITE["name"] + " | " + SITE["tagline"],
                      "url": ORIGIN + "/", "sameAs": SAME_AS,
                      "logo": {"@type": "ImageObject", "url": ORIGIN + "/assets/logo.png", "width": 512, "height": 512}},
        "articleSection": a.get("category", ""), "keywords": ", ".join(a.get("tags", [])),
    }
    crumb = {"@context": "https://schema.org", "@type": "BreadcrumbList", "itemListElement": [
        {"@type": "ListItem", "position": 1, "name": T["home"], "item": ORIGIN + "/"},
        {"@type": "ListItem", "position": 2, "name": a.get("category", ""), "item": ORIGIN + section_url(a.get("category", ""))},
        {"@type": "ListItem", "position": 3, "name": a["title"], "item": ORIGIN + href}]}
    extra = '<script type="application/ld+json">%s</script>\n<script type="application/ld+json">%s</script>' % (
        json.dumps(schema, ensure_ascii=False), json.dumps(crumb, ensure_ascii=False))
    tags = "".join('<a class="tag" href="%s">%s</a>' % (section_url(a["category"]), esc(t)) for t in a.get("tags", [])[:6])
    related = [x for x in arts if x["category"] == a["category"] and x["slug"] != a["slug"]][:4]
    if len(related) < 4:
        related += [x for x in arts if x["slug"] != a["slug"] and x not in related][:4 - len(related)]
    rel_html = "".join('<li><a href="%s"><span class="chip">%s</span><h4>%s</h4></a></li>' % (article_path(x), esc(x["category"]), esc(x["title"])) for x in related)
    body = """<main class="wrap article">
  <nav class="crumbs"><a href="/">%s</a> <span>/</span> <a href="%s">%s</a></nav>
  <article>
    <div class="art-head">
      <span class="chip chip-lg">%s</span>
      <h1>%s</h1>
      <p class="dek">%s</p>
      <div class="byline"><span class="by">%s</span><span class="dot"></span><time datetime="%s">%s</time><span class="dot"></span><span class="rt">%d %s</span></div>
    </div>
    <figure class="art-cover"><img src="%s" alt="" width="1200" height="675"></figure>
    <div class="art-body">%s</div>
    <div class="art-tags">%s</div>
    <div class="share">
      <span>%s</span>
      <button class="share-btn" data-share="copy">%s</button>
      <a class="share-btn" href="https://twitter.com/intent/tweet?url=%s" target="_blank" rel="noopener">X</a>
      <a class="share-btn" href="https://api.whatsapp.com/send?text=%s" target="_blank" rel="noopener">WhatsApp</a>
    </div>
  </article>
  <section class="sec-block"><div class="sec-head"><h2>%s</h2></div><ul class="rel">%s</ul></section>
</main>""" % (esc(T["home"]), section_url(a["category"]), esc(a["category"]), esc(a["category"]), esc(a["title"]),
              esc(a.get("summary", "")), esc(SITE["author"]), a["date"], esc(fmt_date(a["date"])),
              read_time(a["body"]), esc(T["read"]), esc(a.get("cover", "")), md_body(a["body"]), tags,
              esc(T["share"]), esc(T["copy"]), quote(ORIGIN + href, safe=""), quote(ORIGIN + href + " " + a["title"], safe=""),
              esc(T["related"]), rel_html)
    dup = a.get("canonical")
    stamp = iso_dt(a.get("updated") or a["date"])
    extra = ('<meta property="article:published_time" content="%s">\n'
             '<meta property="article:modified_time" content="%s">\n'
             '<meta property="article:author" content="%s">\n'
             '<meta property="article:section" content="%s">\n%s'
             % (iso_dt(a["date"]), stamp, esc(SITE["author"]), esc(a.get("category", "")), extra))
    return head(a["title"] + " | " + SITE["name"], a.get("summary", ""), href,
                canonical=(ORIGIN + dup if dup else None),
                extra=extra, date=None if dup else a["date"],
                image=(SITE["origin"] + a["cover"]) if a.get("cover") else "", image_alt=a["title"],
                robots="noindex,follow" if dup else None,
                no_alternates=bool(dup), og_type="article") + header(a["category"]) + body + footer()


def section_page(cat, items, arts):
    slug, desc = SECTIONS[cat]
    path = "/sections/%s.html" % slug
    canon = ORIGIN + path
    grid = "".join(card(a, label=cat) for a in items) or '<p class="empty">%s</p>' % esc(T["empty"])
    body = """<main class="wrap">
  <header class="sec-hero"><h1>%s</h1><p>%s</p><span class="count">%d %s</span></header>
  <div class="grid-3">%s</div>
</main>""" % (esc(cat), esc(desc), len(items), esc(T["items"]), grid)
    return head(cat + " | " + SITE["name"], desc, path, canonical=canon) + header(cat) + body + footer()


def static_page(p, arts):
    slug = p.get("slug") or p["_file"][:-3]
    path = "/p/%s.html" % slug
    body = """<main class="wrap page">
  <header class="sec-hero"><h1>%s</h1></header>
  <div class="art-body"%s>%s</div>
</main>""" % (esc(p.get("title", "")),
              ' dir="rtl" style="text-align:right"' if p.get("dir") == "rtl" else "",
              md_body(p["body"]))
    return head(p.get("title", "") + " | " + SITE["name"], p.get("summary", SITE["desc"]), path) + header() + body + footer()


def stub_page(entry):
    path, title, date = entry["path"], entry.get("title") or "", entry.get("date") or ""
    date_html = ('<div class="byline"><span class="by">%s</span><span class="dot"></span><time datetime="%s">%s</time></div>'
                 % (esc(SITE["author"]), esc(date), esc(fmt_date(date)))) if date else ""
    schema = {"@context": "https://schema.org", "@type": "NewsArticle", "headline": title,
              "datePublished": (iso_dt(date) or None) if date else None,
              "dateModified": (iso_dt(date) or None) if date else None,
              "inLanguage": LANG, "mainEntityOfPage": ORIGIN + path,
              "author": {"@type": "Person", "name": SITE["author"], "url": "https://www.jafarbdran.com/", "sameAs": AUTHOR_SAMEAS},
              "publisher": {"@type": "NewsMediaOrganization", "name": SITE["name"] + " | " + SITE["tagline"],
                            "logo": {"@type": "ImageObject", "url": ORIGIN + "/assets/logo.png", "width": 512, "height": 512}}}
    extra = '<script type="application/ld+json">%s</script>' % json.dumps(schema, ensure_ascii=False)
    link_html = ""
    if entry.get("match"):
        link_html = '<p><a href="%s">%s</a></p>' % (esc(entry["match"]), esc(T["stub_link"]))
    elif entry.get("orig"):
        link_html = '<p><a href="%s%s">%s</a></p>' % (ORIGIN.replace("en-news", "news") if LANG != "ar" else ORIGIN, entry["orig"], esc(T["stub_link"]))
    body = """<main class="wrap page">
  <nav class="crumbs"><a href="/">%s</a></nav>
  <div class="art-head">
    <span class="chip chip-lg">%s</span>
    %s
    %s
  </div>
  <div class="art-body">
    <p>%s</p>
    %s
  </div>
</main>""" % (esc(T["home"]), esc(T["stub_chip"]), ('<h1>%s</h1>' % esc(title)) if title else "", date_html, esc(T["stub_text"]), link_html)
    doc_title = (title + " | " + SITE["name"]) if title else SITE["name"]
    return head(doc_title, T["stub_chip"], path, extra=extra, robots="noindex,follow", date=date) + header() + body + footer()



def redirect_page(old, new):
    """Static redirect for a renamed slug. GitHub Pages serves files only, so this is a
    zero-second meta refresh plus a canonical, not an HTTP 301."""
    target = new if new.startswith("http") else ORIGIN + new
    return """<!DOCTYPE html>
<html lang="%s" dir="%s">
<head>
<meta charset="utf-8">
<title>%s</title>
<link rel="canonical" href="%s">
<meta name="robots" content="noindex,follow">
<meta http-equiv="refresh" content="0; url=%s">
<script>location.replace(%s);</script>
</head>
<body><p><a href="%s">%s</a></p></body>
</html>
""" % (LANG, "rtl" if LANG == "ar" else "ltr", esc(target), esc(target), esc(new), json.dumps(new), esc(new), esc(new))


SLUG_TAIL = set(("de del la el los las un una unos unas que y e o u con por para en su sus al a se no es lo "
                 "como pero sin entre desde hasta sobre tras ni the and of to in for with on at by from as or "
                 "but not is its an der die das und oder mit von zu im fur auf bei aus nach uber des du et ou "
                 "avec pour dans sur par au aux le les une do da dos com em na os um uma i v na s po dlya ot do "
                 "iz ne ili kak chto pri ob o").split())


def slug_problems(arts):
    """Slugs a new article must not ship with: too short, all digits, auto-generated, or cut on a word.

    A migrated archive article is exempt: its slug is the old Blogger path, which the
    stub for that URL already uses, and renaming it would break a published link.
    """
    archive_paths = set()
    ap = os.path.join(CONTENT, "urlmap.json")
    if os.path.exists(ap):
        archive_paths = {e["path"] for e in json.load(open(ap, encoding="utf-8")) if e.get("path")}
    baseline = set()
    bp = os.path.join(CONTENT, "slug-baseline.json")
    if os.path.exists(bp):
        baseline = set(json.load(open(bp, encoding="utf-8")))
    bad = []
    for a in arts:
        slug = a["slug"]
        if slug in baseline:
            continue
        # an archive article keeps the old Blogger slug: its path is already in urlmap.json
        if article_path(a) in archive_paths:
            continue
        tail = slug.split("-")[-1].lower()
        if len(slug) <= 3 or slug.isdigit():
            bad.append((slug, "too short or all digits"))
        elif re.fullmatch(r"(blog-post|post)[_-]?\d+", slug):
            bad.append((slug, "auto-generated slug"))
        elif tail in SLUG_TAIL and not slug.endswith("hands-on"):
            bad.append((slug, "cut on a word: " + tail))
    return bad



def site_schema():
    """Organization and WebSite JSON-LD for the homepage."""
    org = {
        "@context": "https://schema.org", "@type": "NewsMediaOrganization",
        "name": SITE["name"] + " | " + SITE["tagline"],
        "url": ORIGIN + "/",
        "logo": {"@type": "ImageObject", "url": ORIGIN + "/assets/logo.png", "width": 512, "height": 512},
        "sameAs": SAME_AS,
    }
    web = {
        "@context": "https://schema.org", "@type": "WebSite",
        "name": SITE["name"], "url": ORIGIN + "/", "inLanguage": LANG,
        "publisher": {"@type": "Organization", "name": SITE["name"], "url": ORIGIN + "/"},
        "potentialAction": {"@type": "SearchAction",
                            "target": ORIGIN + "/?q={search_term_string}",
                            "query-input": "required name=search_term_string"},
    }
    return ('<script type="application/ld+json">%s</script>\n<script type="application/ld+json">%s</script>'
            % (json.dumps(org, ensure_ascii=False), json.dumps(web, ensure_ascii=False)))


def news_sitemap(arts):
    """Google News sitemap: the articles published in the last two days."""
    today = datetime.date.today()
    recent = []
    for a in arts:
        try:
            d = datetime.date.fromisoformat(a["date"][:10])
        except Exception:
            continue
        if (today - d).days <= 1:
            recent.append(a)
    items = "".join(
        "<url><loc>%s</loc><news:news><news:publication><news:name>%s</news:name>"
        "<news:language>%s</news:language></news:publication>"
        "<news:publication_date>%s</news:publication_date>"
        "<news:title>%s</news:title></news:news></url>"
        % (esc(ORIGIN + article_path(a)), esc(SITE["name"]), LANG, iso_dt(a["date"]), esc(a["title"]))
        for a in recent)
    return ('<?xml version="1.0" encoding="UTF-8"?>\n'
            '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9" '
            'xmlns:news="http://www.google.com/schemas/sitemap-news/0.9">%s</urlset>\n' % items)


def author_page(pages, arts):
    """The author page: the about text plus every article on this site."""
    about = None
    for p in pages:
        if (p.get("slug") or p["_file"][:-3]) == "about":
            about = p
    bio = md_body(about["body"]) if about else ""
    person = {"@context": "https://schema.org", "@type": "Person", "name": SITE["author"],
              "url": ORIGIN + "/author/jafar.html", "description": CFG.get("person_desc", ""), "jobTitle": SITE["tagline"],
              "worksFor": {"@type": "Organization", "name": SITE["name"], "url": ORIGIN + "/"},
              "sameAs": ["https://www.jafarbdran.com/"]}
    items = "".join('<li><a href="%s">%s</a><div class="meta"><time datetime="%s">%s</time></div></li>'
                    % (article_path(a), esc(a["title"]), a["date"], esc(fmt_date(a["date"]))) for a in arts)
    body = """<main class="wrap page">
  <header class="sec-hero"><h1>%s</h1></header>
  <div class="art-body">%s</div>
  <section class="sec-block"><ul class="rel">%s</ul></section>
</main>""" % (esc(SITE["author"]), bio, items)
    extra = '<script type="application/ld+json">%s</script>' % json.dumps(person, ensure_ascii=False)
    return head(SITE["author"] + " | " + SITE["name"], SITE["desc"], "/author/jafar.html",
                extra=extra, og_type="profile") + header() + body + footer()



SHORT_MIN = 800


def short_bodies(arts):
    """A new article whose body is under SHORT_MIN characters is a stub, not an article."""
    baseline = set()
    bp = os.path.join(CONTENT, "short-baseline.json")
    if os.path.exists(bp):
        baseline = set(json.load(open(bp, encoding="utf-8")))
    bad = []
    for a in arts:
        if a["slug"] in baseline:
            continue
        plain = re.sub(r"<[^>]+>", "", a.get("body") or "")
        plain = re.sub(r"\s+", " ", plain).strip()
        if len(plain) < SHORT_MIN:
            bad.append((a["slug"], len(plain)))
    return bad


def sitemap(arts, pages):
    urls = [(ORIGIN + "/", None)]
    for a in arts:
        if a.get("noindex"):
            continue
        urls.append((ORIGIN + article_path(a), a["date"]))
    for cat in SECTIONS:
        if cat in NAV or any(cat in art_sections(a) for a in arts):
            urls.append((ORIGIN + "/sections/%s.html" % SECTIONS[cat][0], None))
    for p in pages:
        urls.append((ORIGIN + "/p/%s.html" % (p.get("slug") or p["_file"][:-3]), None))
    items = "".join("<url><loc>%s</loc>%s</url>" % (esc(u), "<lastmod>%s</lastmod>" % d if d else "") for u, d in urls)
    return '<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">%s</urlset>\n' % items


def robots():
    if NOINDEX:
        return "User-agent: *\nDisallow: /\n"
    return ("User-agent: *\nAllow: /\nDisallow: /admin/\n\nSitemap: %s/sitemap.xml\nSitemap: %s/news-sitemap.xml\n" % (ORIGIN, ORIGIN))


def rss(arts):
    now = datetime.datetime.now(datetime.timezone.utc).strftime("%a, %d %b %Y %H:%M:%S +0000")
    items = []
    for a in arts[:20]:
        link = ORIGIN + article_path(a)
        items.append("""<item>
  <title>%s</title>
  <link>%s</link>
  <guid isPermaLink="true">%s</guid>
  <pubDate>%s</pubDate>
  <category>%s</category>
  <description>%s</description>
  <content:encoded><![CDATA[%s]]></content:encoded>
</item>""" % (esc(a["title"]), esc(link), esc(link), esc(rfc822(a["date"])), esc(a["category"]), esc(a.get("summary", "")),
               md_body(a["body"]).replace("]]>", "]]]]><![CDATA[>")))
    return """<?xml version="1.0" encoding="UTF-8"?>
<rss version="2.0" xmlns:atom="http://www.w3.org/2005/Atom" xmlns:content="http://purl.org/rss/1.0/modules/content/">
<channel>
  <title>%s — %s</title>
  <link>%s/</link>
  <description>%s</description>
  <language>%s</language>
  <lastBuildDate>%s</lastBuildDate>
  <atom:link href="%s/feed.xml" rel="self" type="application/rss+xml"/>
  %s
</channel>
</rss>
""" % (esc(SITE["name"]), esc(SITE["tagline"]), ORIGIN, esc(SITE["desc"]), LANG, now, ORIGIN, "\n".join(items))


def blogger_feed(arts):
    now = datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%S.000+03:00")
    items = []
    for a in arts[:20]:
        link = ORIGIN + article_path(a)
        items.append("""<entry>
  <id>tag:blogger.com,1999:blog-0.post-%s</id>
  <published>%s</published>
  <updated>%s</updated>
  <title type="text">%s</title>
  <content type="html">%s</content>
  <link rel="alternate" type="text/html" href="%s" title="%s"/>
  <author><name>%s</name><uri>https://www.jafarbdran.com/</uri></author>
  <category scheme="http://www.blogger.com/atom/ns#" term="%s"/>
</entry>""" % (a["slug"], iso_ms(a["date"]), iso_ms(a["date"]), esc(a["title"]), esc(md_body(a["body"])), esc(link), esc(a["title"]), esc(SITE["author"]), esc(a["category"])))
    return """<?xml version="1.0" encoding="UTF-8"?>
<feed xmlns="http://www.w3.org/2005/Atom" xmlns:openSearch="http://a9.com/-/spec/opensearchrss/1.0/">
  <id>tag:blogger.com,1999:blog-0</id>
  <updated>%s</updated>
  <title type="text">%s — %s</title>
  <subtitle type="text">%s</subtitle>
  <link rel="http://schemas.google.com/g/2005#feed" type="application/atom+xml" href="%s/feeds/posts/default"/>
  <link rel="alternate" type="text/html" href="%s/"/>
  <link rel="self" type="application/atom+xml" href="%s/feeds/posts/default?alt=rss"/>
  <author><name>%s</name></author>
  <generator version="7.00">Blogger</generator>
  <openSearch:totalResults>%d</openSearch:totalResults>
  %s
</feed>
""" % (now, esc(SITE["name"]), esc(SITE["tagline"]), esc(SITE["desc"]), ORIGIN, ORIGIN, ORIGIN, esc(SITE["author"]), len(arts), "\n".join(items))


def search_index(arts):
    return json.dumps([{"t": a["title"], "u": article_path(a), "c": a["category"],
                        "d": fmt_date(a["date"]), "s": a.get("summary", "")[:180]} for a in arts], ensure_ascii=False)


def not_found():
    body = """<main class="wrap page center">
  <h1>404</h1><p>%s</p>
  <p><a class="btn" href="/">%s</a></p>
</main>""" % (esc(T["nf_text"]), esc(T["nf_btn"]))
    return head(T["nf_title"] + " | " + SITE["name"], "404", "/404.html") + header() + body + footer()


COVER_NOTE_RE = re.compile(
    r"(وصف الغلاف|Descrição da capa|Beschreibung des Covers|description de la couverture"
    r"|descripción de la portada|описание обложки|cover description|beschrijving van de omslag)",
    re.I)


def assert_no_production_notes(arts):
    """Fail the build if an article body still carries a cover-description / production note."""
    bad = []
    for a in arts:
        for para in (a.get("body") or "").split("\n\n"):
            if COVER_NOTE_RE.search(para):
                bad.append((a.get("slug") or a.get("_file"), para.strip()[:90]))
                break
    if bad:
        for slug, para in bad:
            print("BUILD FAILED: production note left in %s -> %s" % (slug, para))
        raise SystemExit(1)


def llms_txt(arts, pages):
    """A plain-text map of the site for AI crawlers."""
    lines = ["# %s" % SITE["name"], "", "> %s" % SITE["desc"], ""]
    lines += ["## Pages", ""]
    for p in pages:
        lines.append("- [%s](%s/p/%s.html)" % (p.get("title", p["slug"]), ORIGIN, p["slug"]))
    lines += ["", "## Sections", ""]
    for c in NAV:
        lines.append("- [%s](%s)" % (c, ORIGIN + section_url(c)))
    lines += ["", "## Latest articles", ""]
    for a in arts[:40]:
        lines.append("- [%s](%s) — %s" % (a["title"], ORIGIN + article_path(a), a["date"]))
    lines += ["", "## Feeds", "", "- RSS: %s/feed.xml" % ORIGIN,
              "- Sitemap: %s/sitemap.xml" % ORIGIN, ""]
    return "\n".join(lines)


def main():
    if os.path.isdir(OUT):
        shutil.rmtree(OUT)
    arts = load("articles")
    for a in arts:
        a.setdefault("slug", a["_file"][:-3])
        a.setdefault("category", NAV[0])
        a.setdefault("tags", [])
    arts.sort(key=lambda a: a["date"], reverse=True)
    assert_no_production_notes(arts)
    enrich_served()
    # a stale cross-language index would silently drop hreflang: catch it here
    if LANGINDEX:
        stale = [a for a in arts if article_path(a) not in LANGINDEX["served"].get(LANG, {})]
        if stale:
            # an article published straight from /admin/ is not in the index yet: register it
            # here as a single-language group instead of failing the whole build, and say so.
            for a in stale:
                p = article_path(a)
                LANGINDEX["served"].setdefault(LANG, {})[p] = a["date"]
                LANGINDEX.setdefault("groups", []).append({"key": a["slug"], "paths": {LANG: p}})
            print("WARNING: %d article(s) were missing from content/langindex.json (%s); registered as "
                  "single-language groups for this build. Regenerate the index for cross-language links: %s"
                  % (len(stale), LANG, ", ".join(article_path(a) for a in stale[:3])))
    for slug, why in slug_problems(arts):
        print("BUILD FAILED: slug %r: %s" % (slug, why))
        raise SystemExit(1)
    for slug, size in short_bodies(arts):
        print("BUILD FAILED: %r has only %d characters of body, that is a stub not an article" % (slug, size))
        raise SystemExit(1)

    pages = load("pages")
    for p in pages:
        p.setdefault("slug", p["_file"][:-3])

    write("/index.html", homepage(arts))
    for a in arts:
        write(article_path(a), article_page(a, arts))
    # every category an article uses gets its own page, even when it has no nav pill
    for cat in SECTIONS:
        items = [a for a in arts if cat in art_sections(a)]
        if items or cat in NAV:
            write(section_url(cat), section_page(cat, items, arts))
    for p in pages:
        write("/p/%s.html" % p["slug"], static_page(p, arts))
    write("/404.html", not_found())
    urlmap = []
    mp = os.path.join(CONTENT, "urlmap.json")
    if os.path.exists(mp):
        urlmap = json.load(open(mp, encoding="utf-8"))
    made = {"/", "/404.html", "/feed.xml", "/sitemap.xml", "/robots.txt"}
    made |= set(article_path(a) for a in arts) | set(section_url(c) for c in NAV)
    made |= set("/p/%s.html" % p["slug"] for p in pages)
    redirects = {}
    rp = os.path.join(CONTENT, "redirects.json")
    if os.path.exists(rp):
        redirects = json.load(open(rp, encoding="utf-8"))
    # a renamed slug keeps a redirect page at the old path, so it is not a stub
    missing = [e for e in urlmap if e["path"] not in made and e["path"] not in redirects]
    for e in missing:
        write(e["path"], stub_page(e))

    # renamed slugs: the old path keeps a static redirect so a published link never breaks
    for old, new in redirects.items():
        if old not in made:
            write(old, redirect_page(old, new))
    write("/sitemap.xml", sitemap(arts, pages))
    write("/news-sitemap.xml", news_sitemap(arts))

    # IndexNow: tell search engines about the newest articles
    try:
        _key = ""
        for _f in os.listdir(ROOT):
            if re.fullmatch(r"[0-9a-f]{32}\.txt", _f):
                _key = open(os.path.join(ROOT, _f), encoding="utf-8").read().strip()
        _urls = re.findall(r"<loc>([^<]+)</loc>", news_sitemap(arts))
        if _key and _urls:
            _host = SITE["origin"].split("//")[-1].strip("/")
            _payload = json.dumps({"host": _host, "key": _key,
                                   "keyLocation": SITE["origin"].rstrip("/") + "/" + _key + ".txt",
                                   "urlList": _urls[:10000]}).encode()
            _req = urllib.request.Request("https://api.indexnow.org/indexnow", data=_payload,
                                          headers={"Content-Type": "application/json; charset=utf-8"},
                                          method="POST")
            with urllib.request.urlopen(_req, timeout=20) as _r:
                print("indexnow: %s -> %s (%d urls)" % (_host, _r.status, len(_urls)))
    except Exception as _e:
        print("indexnow skipped: %s" % _e)

    write("/author/jafar.html", author_page(pages, arts))
    write("/robots.txt", robots())
    write("/5338d8a1c30740a5be4e6a99a8723d2c.txt", "5338d8a1c30740a5be4e6a99a8723d2c")
    write("/feed.xml", rss(arts))
    write("/feeds/posts/default", blogger_feed(arts))
    write("/feeds/posts/default.xml", blogger_feed(arts))
    write("/feeds/posts/default.atom", blogger_feed(arts))
    write("/assets/search.json", search_index(arts))
    write("/CNAME", ORIGIN.replace("https://", "").strip("/") + "\n")

    for _f in ("favicon.ico", "favicon-48.png", "favicon-96.png", "favicon-192.png",
               "favicon-512.png", "apple-touch-icon.png"):
        _s = os.path.join(ROOT, "assets", "icons", _f)
        if os.path.exists(_s):
            shutil.copy2(_s, os.path.join(OUT, _f))
    write("/site.webmanifest", json.dumps({
        "name": SITE["name"], "short_name": SITE["name"], "description": SITE["desc"],
        "start_url": "/", "display": "standalone",
        "background_color": "#0B1A2C", "theme_color": "#0B1A2C",
        "icons": [{"src": "/favicon-192.png", "sizes": "192x192", "type": "image/png"},
                  {"src": "/favicon-512.png", "sizes": "512x512", "type": "image/png"}],
    }, ensure_ascii=False, indent=2))
    write("/llms.txt", llms_txt(arts, pages))
    src = os.path.join(ROOT, "assets")
    for dirpath, _dirs, files in os.walk(src):
        rel = os.path.relpath(dirpath, src)
        target = os.path.join(OUT, "assets", rel) if rel != "." else os.path.join(OUT, "assets")
        os.makedirs(target, exist_ok=True)
        for f in files:
            shutil.copy2(os.path.join(dirpath, f), os.path.join(target, f))
    adm = os.path.join(ROOT, "admin")
    if os.path.isdir(adm):
        shutil.copytree(adm, os.path.join(OUT, "admin"))
    # IndexNow ownership key (served at /<key>.txt and /keyfile)
    for _f in os.listdir(ROOT):
        if _f == "keyfile" or re.fullmatch(r"[0-9a-f]{32}\.txt", _f) or re.fullmatch(r"yandex_[0-9a-f]+\.html", _f):
            shutil.copy2(os.path.join(ROOT, _f), os.path.join(OUT, _f))
    open(os.path.join(OUT, ".nojekyll"), "w").close()
    if BASE:
        for dirpath, _dirs, files in os.walk(OUT):
            for f in files:
                if not f.endswith(".html"):
                    continue
                fp = os.path.join(dirpath, f)
                s2 = open(fp, encoding="utf-8").read()
                s2 = re.sub(r'(href|src)="/(?!/)', r'\1="%s/' % BASE, s2)
                s2 = s2.replace("<body>", '<body data-base="%s">' % BASE, 1)
                open(fp, "w", encoding="utf-8").write(s2)
    print("built %s: %d articles, %d pages, %d stubs of %d mapped paths" % (LANG, len(arts), len(pages), len(missing), len(urlmap)))


if __name__ == "__main__":
    main()
