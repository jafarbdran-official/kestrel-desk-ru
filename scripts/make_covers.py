import os, re, json, hashlib
PALETTE = [("#c9a227", "#e7c766"), ("#b8873a", "#e3b878"), ("#a8562f", "#e0a072"),
           ("#6f8f6a", "#a8c39f"), ("#4f7fb5", "#9dc0e3"), ("#8a7fb5", "#c3b6e6"), ("#5f8f8a", "#a3c9c4")]
def accent(cat):
    return PALETTE[sum(ord(c) for c in cat) % len(PALETTE)]
def wrap(text, max_chars):
    words, lines, cur = text.split(), [], ""
    for w in words:
        if len(cur) + len(w) + 1 <= max_chars or not cur:
            cur = (cur + " " + w).strip()
        else:
            lines.append(cur); cur = w
    if cur: lines.append(cur)
    return lines[:4]
def build(slug, title, cat):
    h = int(hashlib.sha1(slug.encode()).hexdigest(), 16)
    ang = 25 + (h % 40)                      # gradient angle varies per article
    cx, cy = 0.55 + ((h >> 8) % 40) / 100, 0.15 + ((h >> 16) % 30) / 100
    a1, a2 = accent(cat)
    lines = wrap(title, 30 if len(title) < 90 else 34)
    fs = 62 if len(lines) <= 3 else 54
    y0 = 300 - (len(lines) - 1) * fs * 0.62
    tspans = "".join('<tspan x="90" y="%.0f">%s</tspan>' % (y0 + i * fs * 1.24, l.replace("&", "&amp;").replace("<", "&lt;")) for i, l in enumerate(lines))
    bars = "".join('<rect x="0" y="%d" width="1200" height="1" fill="%s" opacity="0.07"/>' % (y, a1) for y in range(60, 675, 60))
    return f'''<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 1200 675" width="1200" height="675">
<defs>
<linearGradient id="bg" gradientTransform="rotate({ang})"><stop offset="0" stop-color="#061424"/><stop offset="0.6" stop-color="#0a1e34"/><stop offset="1" stop-color="#102a46"/></linearGradient>
<radialGradient id="glow" cx="{cx}" cy="{cy}" r="0.75"><stop offset="0" stop-color="{a1}" stop-opacity="0.30"/><stop offset="1" stop-color="{a1}" stop-opacity="0"/></radialGradient>
</defs>
<rect width="1200" height="675" fill="url(#bg)"/><rect width="1200" height="675" fill="url(#glow)"/>
{bars}
<g transform="translate(1000,90) scale(0.34)" opacity="0.55">{LOGO}</g>
<rect x="90" y="{y0-96}" width="70" height="4" fill="{a2}"/>
<text x="90" y="{y0-56}" font-family="Segoe UI,Helvetica,Arial,sans-serif" font-size="20" letter-spacing="3" fill="{a1}" font-weight="700">{cat.upper()}</text>
<text font-family="Segoe UI,Helvetica,Arial,sans-serif" font-size="{fs}" font-weight="800" fill="#f3f7fc">{tspans}</text>
<text x="90" y="620" font-family="Segoe UI,Helvetica,Arial,sans-serif" font-size="19" letter-spacing="4" fill="{a1}" opacity="0.85">JAFAR BDRAN</text>
</svg>'''

LOGO = re.sub(r'^<svg[^>]*>|</svg>$', '', open('assets/logo-dark.svg', encoding='utf-8').read().strip())
os.makedirs('assets/cover-src', exist_ok=True)
for fn in sorted(os.listdir('content/articles')):
    s = open('content/articles/' + fn, encoding='utf-8').read()
    title = json.loads(re.search(r'title: (".*")', s).group(1))
    cat = re.search(r'category: "([^"]+)"', s).group(1)
    slug = re.search(r'slug: "([^"]+)"', s).group(1)
    open('assets/cover-src/%s.svg' % slug, 'w', encoding='utf-8').write(build(slug, title, cat))
print("covers:", len(os.listdir('assets/cover-src')))
