#!/usr/bin/env python3
"""Writes the translated pages (site/LANG/index.html) and READMEs (docs/i18n/) from strings.json.

Run from anywhere after editing strings.json: python3 -B tools/site-lang/gen.py
"""
import html
import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
ROWS = json.loads((ROOT / "tools/site-lang/strings.json").read_text(encoding="utf-8"))
GITHUB = "https://github.com/openrattleorg/rattle"
DISCORD = "https://discord.gg/gbQxNXMdR2"
THANKS = [("GitHub", "https://github.com"), ("CodeRabbit", "https://www.coderabbit.ai"), ("Latchkey", "https://latchkey.dev")]
BECOME = GITHUB + "/issues/new?title=Sponsor+Open+Rattle"
NAMES = [("en", "English")] + [(r[0], r[1]) for r in ROWS]


def url(code):
    return f"https://{code}.openrattle.org/"


def alternates():
    tags = {"zh": "zh-Hans", "zh-tw": "zh-Hant"}
    links = [f'<link rel="alternate" hreflang="{tags.get(c, c)}" href="{url(c)}">' for c, _ in NAMES]
    return "\n".join(links + [f'<link rel="alternate" hreflang="x-default" href="{url("en")}">'])


def switcher():
    return " · ".join(f'<a href="{url(c)}" lang="{c}">{n}</a>' for c, n in NAMES)


def sponsors(label, join):
    links = " · ".join(f'<a href="{u}">{n}</a>' for n, u in THANKS)
    return f'<p class="note sponsors"><strong>{label}:</strong> {links} · <a href="{BECOME}">{join} →</a></p>'


def sponsors_md(label, join):
    links = " · ".join(f"[{n}]({u})" for n, u in THANKS)
    return f"**{label}:** {links} · [{join} →]({BECOME})"


def page(row):
    code, _, title, desc, tagline, h1, p1, h2, p2, h3, p3, what_h, what, join_h, join, gh, discord, not_aff, thanks, full = (
        html.escape(x, quote=True) for x in row)
    strip = sponsors(*thanks.split("|"))
    direction = ' dir="rtl"' if code == "ar" else ""
    return f"""<!DOCTYPE html>
<html lang="{code}"{direction}>
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{title}</title>
<meta name="description" content="{desc}">
<link rel="canonical" href="{url(code)}">
{alternates()}
<meta property="og:type" content="website">
<meta property="og:title" content="{title}">
<meta property="og:description" content="{desc}">
<meta property="og:url" content="{url(code)}">
<meta property="og:image" content="https://openrattle.org/og.png">
<link rel="icon" type="image/svg+xml" href="/logo.svg">
<link rel="stylesheet" href="/style.css">
</head>
<body>
<main>
<header class="hero">
  <div class="wrap">
    <h1>Open Rattle</h1>
    <p class="tagline">{tagline}</p>
    {strip}
    <div class="hero-cta">
      <a class="button" href="{GITHUB}">{gh}</a>
      <a class="button discord" href="{DISCORD}">{discord}</a>
    </div>
    <p class="note">{not_aff}</p>
  </div>
</header>
<section class="why dark">
  <div class="wrap">
    <div class="cols">
      <div><h3>{h1}</h3><p>{p1}</p></div>
      <div><h3>{h2}</h3><p>{p2}</p></div>
      <div><h3>{h3}</h3><p>{p3}</p></div>
    </div>
  </div>
</section>
<section>
  <div class="wrap">
    <h2>{what_h}</h2>
    <p>{what}</p>
    <h2>{join_h}</h2>
    <p>{join}</p>
    <p><a href="{url("en")}">{full}</a></p>
  </div>
</section>
</main>
<footer>
  <p class="wrap fine">{switcher()}</p>
</footer>
</body>
</html>
"""


def readme(row):
    code, _, title, desc, tagline, h1, p1, h2, p2, h3, p3, what_h, what, join_h, join, gh, discord, not_aff, thanks, full = row
    others = " · ".join(f"[{n}](README.{c}.md)" if c != "en" else "[English](../../README.md)" for c, n in NAMES)
    start, end = ('<div dir="rtl">\n\n', "\n</div>\n") if code == "ar" else ("", "")
    return f"""{start}{others}

# {title}

{sponsors_md(*thanks.split("|"))}

{tagline}

{desc}

## {h1}

{p1}

## {h2}

{p2}

## {h3}

{p3}

## {what_h}

{what}

## {join_h}

{join}

[{gh}]({GITHUB}) · [{discord}]({DISCORD}) · [{full}](../../README.md) · [{url(code)}]({url(code)})

{not_aff}
{end}"""


def put(path, text):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def between(text, name, block, anchor):
    start, end = f"<!-- {name}:start -->", f"<!-- {name}:end -->"
    block = f"{start}\n{block}\n{end}"
    if start in text:
        return re.sub(re.escape(start) + ".*?" + re.escape(end), lambda _: block, text, flags=re.S)
    assert anchor in text, anchor
    return text.replace(anchor, block + "\n" + anchor, 1)


def main():
    for row in ROWS:
        put(ROOT / "site" / row[0] / "index.html", page(row))
        put(ROOT / "docs/i18n" / f"README.{row[0]}.md", readme(row))
    index = ROOT / "site/index.html"
    text = index.read_text(encoding="utf-8")
    text = text.replace('<link rel="canonical" href="https://openrattle.org/">', f'<link rel="canonical" href="{url("en")}">')
    text = between(text, "hreflang", alternates(), "<meta name=\"robots\"")
    text = between(text, "languages", f'<p class="wrap fine">{switcher()}</p>', "</footer>")
    put(index, text)
    text = index.read_text(encoding="utf-8")
    text = re.sub(r'<p class="wrap fine">Thank you to .*?</p>\n', "", text)
    tagline = text.index('<p class="platforms">')
    if "<!-- sponsors:start -->" not in text:
        text = text[:tagline] + "<!-- sponsors:start -->\n<!-- sponsors:end -->\n    " + text[tagline:]
    put(index, between(text, "sponsors", sponsors("Sponsors", "Become a sponsor"), ""))
    links = " · ".join(f"[{n}](docs/i18n/README.{c}.md)" for c, n in NAMES if c != "en")
    md = ROOT / "README.md"
    text = md.read_text(encoding="utf-8")
    if "<!-- languages:start -->" not in text:
        head, rest = text.split("\n", 1)
        text = f"{head}\n\n<!-- languages:start -->\n<!-- languages:end -->\n{rest}"
    text = between(text, "languages", f"English · {links}", "")
    text = re.sub(r"## Thanks\n\nThank you to .*?\n\n", "", text)
    if "<!-- sponsors:start -->" not in text:
        text = text.replace("<!-- languages:end -->\n", "<!-- languages:end -->\n\n<!-- sponsors:start -->\n<!-- sponsors:end -->\n", 1)
    put(md, between(text, "sponsors", sponsors_md("Sponsors", "Become a sponsor"), ""))
    sitemap = ROOT / "site/sitemap.xml"
    text = sitemap.read_text(encoding="utf-8")
    for code, _ in NAMES:
        if url(code) not in text:
            source = "site/index.html" if code == "en" else f"site/{code}/index.html"
            text = text.replace("</urlset>", f"  <url><loc>{url(code)}</loc><lastmod>git:{source}</lastmod></url>\n</urlset>")
    put(sitemap, text)
    print(f"site-lang: {len(ROWS)} languages written")


if __name__ == "__main__":
    main()
