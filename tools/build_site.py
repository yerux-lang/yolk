#!/usr/bin/env python3
"""Static documentation site for a Yerux framework: README.md and docs/**/*.md -> site/*.html.

Standard library only. Usage: python3 tools/build_site.py [OUT_DIR]   (default: site)
The site name, tagline and repo URL come from yerux.toml and the README's first lines.
"""
import html, json, os, re, shutil, sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
OUT = Path(sys.argv[1]) if len(sys.argv) > 1 else ROOT / "site"
KEYWORDS = set("""fn let var mut view move struct enum impl trait for in if else match return import pub test
  assert while loop break continue derive shared unsafe use as where type const true false self Self None Some Ok Err""".split())
TYPES = set("Int String Bool List Map Option Result Float Byte Bytes Set".split())


def read_meta():
    name, version = ROOT.name, ""
    toml = ROOT / "yerux.toml"
    if toml.exists():
        t = toml.read_text()
        m = re.search(r'^name\s*=\s*"([^"]+)"', t, re.M)
        v = re.search(r'^version\s*=\s*"([^"]+)"', t, re.M)
        name = m.group(1) if m else name
        name = name[:1].upper() + name[1:]
        version = v.group(1) if v else ""
    tagline = ""
    readme = ROOT / "README.md"
    if readme.exists():
        for line in readme.read_text().splitlines()[1:12]:
            s = line.strip()
            if s and not s.startswith(("#", "[", "!", "<", "|", "`")):
                tagline = re.sub(r"[*_`]", "", s)
                break
    return name, version, tagline


def esc(s):
    return html.escape(s, quote=False)


def highlight(code, lang):
    if lang not in ("", "yerux", "yx"):
        return esc(code)
    out = []
    token = re.compile(r'(//[^\n]*)|("(?:\\.|[^"\\\n])*")|(\b\d[\d_]*(?:\.\d+)?\b)|([A-Za-z_][A-Za-z0-9_]*)|(\s+|.)', re.S)
    for m in token.finditer(code):
        c, s, n, w, o = m.groups()
        if c: out.append(f'<span class="c">{esc(c)}</span>')
        elif s: out.append(f'<span class="s">{esc(s)}</span>')
        elif n: out.append(f'<span class="n">{esc(n)}</span>')
        elif w:
            if w in KEYWORDS: out.append(f'<span class="k">{w}</span>')
            elif w in TYPES or w[0].isupper(): out.append(f'<span class="t">{w}</span>')
            else: out.append(w)
        else: out.append(esc(o))
    return "".join(out)


def slug(text):
    return re.sub(r"[^a-z0-9]+", "-", re.sub(r"<[^>]+>", "", text).lower()).strip("-") or "section"


class Page:
    def __init__(self, src, rel):
        self.src, self.rel = src, rel          # rel: output path relative to OUT, e.g. "cookbook.html"
        self.title, self.body, self.text, self.headings = rel, "", "", []


def link_target(href, page, known):
    if re.match(r"^[a-z]+:|^#|^mailto:", href): return href
    path, _, frag = href.partition("#")
    if not path: return href
    here = os.path.dirname(page.rel)
    target = os.path.normpath(os.path.join(page.src.parent, path))
    try: rel = Path(target).resolve().relative_to(ROOT).as_posix()
    except ValueError: return href
    out = None
    if rel == "README.md" or rel == "docs/README.md": out = "index.html" if rel == "README.md" else "docs-index.html"
    elif rel.endswith("/README.md") and rel.startswith("docs/"): out = rel[5:-9] + "/index.html"
    elif rel.endswith(".md") and rel.startswith("docs/"): out = rel[5:-3] + ".html"
    elif rel in ("CHANGELOG.md", "SECURITY.md"): out = rel[:-3].lower() + ".html"
    elif rel == "docs/API.txt": out = "api.html"
    if out:
        return os.path.relpath(out, here or ".") + ("#" + frag if frag else "")
    kind = "tree" if Path(target).is_dir() else "blob"
    return f"https://github.com/yerux-lang/{ROOT.name}/{kind}/main/{rel}"


def inline(text, page):
    parts = re.split(r"(`[^`]+`)", text)
    res = []
    for p in parts:
        if p.startswith("`") and p.endswith("`") and len(p) > 1:
            res.append(f"<code>{esc(p[1:-1])}</code>")
            continue
        p = esc(p)
        p = re.sub(r"!\[([^\]]*)\]\(([^)\s]+)\)", lambda m: f'<img alt="{m.group(1)}" src="{m.group(2)}">', p)
        p = re.sub(r"\[([^\]]+)\]\(([^)\s]+)\)", lambda m: f'<a href="{link_target(html.unescape(m.group(2)), page, None)}">{m.group(1)}</a>', p)
        p = re.sub(r"\*\*([^*]+)\*\*", r"<strong>\1</strong>", p)
        p = re.sub(r"(?<![\w*])\*([^*\n]+)\*(?!\w)", r"<em>\1</em>", p)
        p = re.sub(r"&lt;(https?://[^&\s]+)&gt;", r'<a href="\1">\1</a>', p)
        res.append(p)
    return "".join(res)


def render(md, page):
    lines = md.splitlines()
    out, i, para = [], 0, []
    plain = []

    def flush():
        if para:
            out.append("<p>" + inline(" ".join(para), page) + "</p>")
            plain.append(" ".join(para))
            para.clear()

    def list_block(i, indent, ordered):
        tag = "ol" if ordered else "ul"
        items = [f"<{tag}>"]
        pat = re.compile(r"^(\s*)(?:\d+[.)]|[-*+])\s+(.*)$")
        while i < len(lines):
            m = pat.match(lines[i])
            if not m: break
            ind = len(m.group(1))
            if ind < indent: break
            if ind > indent:
                sub, i = list_block(i, ind, bool(re.match(r"\s*\d", lines[i])))
                items[-1] = items[-1].replace("</li>", "") + sub + "</li>"
                continue
            text = m.group(2)
            i += 1
            while i < len(lines) and lines[i].strip() and not pat.match(lines[i]) and lines[i].startswith(" " * (indent + 2)):
                text += " " + lines[i].strip(); i += 1
            plain.append(text)
            items.append(f"<li>{inline(text, page)}</li>")
        items.append(f"</{tag}>")
        return "".join(items), i

    while i < len(lines):
        line = lines[i]
        fence = re.match(r"^(\s*)(```+|~~~+)\s*([\w+-]*)", line)
        if fence:
            flush()
            lang, buf = fence.group(3), []
            i += 1
            while i < len(lines) and not lines[i].lstrip().startswith(fence.group(2)[:3]):
                buf.append(lines[i][len(fence.group(1)):] if lines[i].startswith(fence.group(1)) else lines[i]); i += 1
            i += 1
            code = "\n".join(buf)
            plain.append(code)
            out.append(f'<pre><code class="lang-{lang}">{highlight(code, lang)}</code></pre>')
            continue
        h = re.match(r"^(#{1,4})\s+(.*?)\s*#*$", line)
        if h:
            flush()
            lvl, text = len(h.group(1)), h.group(2)
            ident = slug(text)
            if lvl == 1 and not page.headings and page.title == page.rel: page.title = re.sub(r"[`*]", "", text)
            page.headings.append((lvl, re.sub(r"[`*]", "", text), ident))
            plain.append(text)
            out.append(f'<h{lvl} id="{ident}">{inline(text, page)}<a class="anchor" href="#{ident}">#</a></h{lvl}>')
            i += 1; continue
        if re.match(r"^\s*([-*_])\s*\1\s*\1[\s\-*_]*$", line):
            flush(); out.append("<hr>"); i += 1; continue
        if "|" in line and i + 1 < len(lines) and re.match(r"^\s*\|?\s*:?-{2,}:?\s*(\|\s*:?-{2,}:?\s*)*\|?\s*$", lines[i + 1]):
            flush()
            cells = lambda s: [c.strip() for c in s.strip().strip("|").split("|")]
            head = cells(line); i += 2
            rows = []
            while i < len(lines) and "|" in lines[i] and lines[i].strip():
                rows.append(cells(lines[i])); i += 1
            t = "<div class=\"tw\"><table><thead><tr>" + "".join(f"<th>{inline(c, page)}</th>" for c in head) + "</tr></thead><tbody>"
            for r in rows:
                t += "<tr>" + "".join(f"<td>{inline(c, page)}</td>" for c in r) + "</tr>"
                plain.append(" ".join(r))
            out.append(t + "</tbody></table></div>")
            continue
        if line.startswith(">"):
            flush()
            buf = []
            while i < len(lines) and lines[i].startswith(">"):
                buf.append(lines[i].lstrip("> ").rstrip()); i += 1
            plain.append(" ".join(buf))
            out.append("<blockquote>" + inline(" ".join(buf), page) + "</blockquote>")
            continue
        if re.match(r"^(\s*)(?:\d+[.)]|[-*+])\s+", line):
            flush()
            ind = len(re.match(r"^(\s*)", line).group(1))
            block, i = list_block(i, ind, bool(re.match(r"\s*\d", line)))
            out.append(block); continue
        if not line.strip():
            flush(); i += 1; continue
        para.append(line.strip()); i += 1
    flush()
    page.body = "\n".join(out)
    page.text = re.sub(r"\s+", " ", re.sub(r"[`*#>|\[\]()]", " ", " ".join(plain)))


CSS = """
:root{--bg:#fff;--fg:#1c2333;--mut:#5b6478;--line:#e3e7ef;--side:#f6f8fb;--acc:#5b3df5;--code:#f3f5fa;--k:#8a2be2;--t:#0b7285;--s:#2b8a3e;--c:#868e96;--n:#d9480f}
@media(prefers-color-scheme:dark){:root{--bg:#10131c;--fg:#e4e8f2;--mut:#98a1b8;--line:#272d3d;--side:#151a26;--acc:#9d8cff;--code:#1a2030;--k:#c4a2ff;--t:#63e6be;--s:#8ce99a;--c:#6c7690;--n:#ffa94d}}
*{box-sizing:border-box}html{scroll-behavior:smooth}
body{margin:0;background:var(--bg);color:var(--fg);font:16px/1.65 system-ui,-apple-system,Segoe UI,Roboto,sans-serif}
a{color:var(--acc);text-decoration:none}a:hover{text-decoration:underline}
.skip{position:absolute;left:-999px}.skip:focus{left:8px;top:8px;background:var(--bg);padding:6px;z-index:9}
header{position:sticky;top:0;z-index:5;display:flex;gap:16px;align-items:center;padding:10px 20px;background:var(--bg);border-bottom:1px solid var(--line)}
header .brand{font-weight:700;font-size:1.15rem;color:var(--fg)}header .ver{color:var(--mut);font-size:.85rem}
header input{margin-left:auto;width:min(320px,40vw);padding:7px 11px;border:1px solid var(--line);border-radius:8px;background:var(--side);color:var(--fg)}
#menu{display:none;background:none;border:1px solid var(--line);border-radius:8px;color:var(--fg);padding:5px 10px}
.wrap{display:grid;grid-template-columns:260px minmax(0,1fr) 220px;max-width:1400px;margin:0 auto}
nav.side{position:sticky;top:57px;align-self:start;height:calc(100vh - 57px);overflow:auto;padding:18px 14px;background:var(--side);border-right:1px solid var(--line)}
nav.side a{display:block;padding:5px 10px;border-radius:6px;color:var(--fg);font-size:.93rem}
nav.side a.cur{background:var(--acc);color:#fff}nav.side h4{margin:16px 10px 4px;color:var(--mut);font-size:.72rem;text-transform:uppercase;letter-spacing:.06em}
main{padding:28px 40px 80px;min-width:0}main h1{font-size:2.1rem;line-height:1.2;margin-top:0}
h1,h2,h3,h4{scroll-margin-top:70px}h2{margin-top:2.2rem;border-bottom:1px solid var(--line);padding-bottom:.3rem}
.anchor{opacity:0;margin-left:.4rem;font-size:.8em}h1:hover .anchor,h2:hover .anchor,h3:hover .anchor,h4:hover .anchor{opacity:.6}
code{background:var(--code);padding:.12em .38em;border-radius:5px;font:.88em ui-monospace,SFMono-Regular,Menlo,Consolas,monospace}
pre{background:var(--code);border:1px solid var(--line);border-radius:10px;padding:14px 16px;overflow:auto;position:relative}pre code{background:none;padding:0;font-size:.86rem;line-height:1.55}
.k{color:var(--k)}.t{color:var(--t)}.s{color:var(--s)}.c{color:var(--c);font-style:italic}.n{color:var(--n)}
.cp{position:absolute;top:8px;right:8px;font-size:.72rem;border:1px solid var(--line);background:var(--bg);color:var(--mut);border-radius:6px;padding:2px 8px;cursor:pointer;opacity:0}pre:hover .cp,.cp:focus{opacity:1}
.tw{overflow:auto}table{border-collapse:collapse;width:100%}th,td{border:1px solid var(--line);padding:7px 12px;text-align:left;vertical-align:top}th{background:var(--side)}
blockquote{margin:1rem 0;padding:.4rem 1rem;border-left:4px solid var(--acc);background:var(--side);color:var(--mut)}img{max-width:100%}
aside.toc{position:sticky;top:57px;align-self:start;max-height:calc(100vh - 57px);overflow:auto;padding:24px 14px;font-size:.84rem}
aside.toc a{display:block;color:var(--mut);padding:2px 0}aside.toc a.l3{padding-left:12px}
.pn{display:flex;justify-content:space-between;gap:12px;margin-top:3rem;padding-top:1rem;border-top:1px solid var(--line)}
footer{color:var(--mut);font-size:.82rem;margin-top:2rem}
#res{position:absolute;top:48px;right:20px;width:min(480px,92vw);max-height:60vh;overflow:auto;background:var(--bg);border:1px solid var(--line);border-radius:10px;box-shadow:0 12px 40px #0003;display:none}
#res a{display:block;padding:9px 14px;border-bottom:1px solid var(--line);color:var(--fg)}#res small{display:block;color:var(--mut)}
@media(max-width:1100px){.wrap{grid-template-columns:240px minmax(0,1fr)}aside.toc{display:none}}
@media(max-width:760px){#menu{display:block}.wrap{display:block}main{padding:20px 16px 60px}
nav.side{display:none;position:fixed;inset:57px 0 0 0;height:auto;z-index:4}nav.side.open{display:block}}
"""

JS = """
const idx=fetch(ROOT+'search.json').then(r=>r.json());const q=document.getElementById('q'),res=document.getElementById('res');
q.addEventListener('input',async()=>{const t=q.value.trim().toLowerCase();if(!t){res.style.display='none';return}
const words=t.split(/\\s+/);const all=await idx;const hits=all.map(p=>{const hay=(p.title+' '+p.text).toLowerCase();let s=0;
for(const w of words){if(!hay.includes(w)){return null}s+=p.title.toLowerCase().includes(w)?5:1}return[s,p]}).filter(Boolean).sort((a,b)=>b[0]-a[0]).slice(0,8);
res.innerHTML=hits.length?hits.map(([s,p])=>{const i=p.text.toLowerCase().indexOf(words[0]);const sn=p.text.slice(Math.max(0,i-40),i+90);
return `<a href="${ROOT+p.url}"><b>${p.title}</b><small>${sn.replace(/</g,'&lt;')}</small></a>`}).join(''):'<a>Nothing found</a>';res.style.display='block'});
document.addEventListener('click',e=>{if(!res.contains(e.target)&&e.target!==q)res.style.display='none'});
document.addEventListener('keydown',e=>{if(e.key==='/'&&document.activeElement!==q){e.preventDefault();q.focus()}if(e.key==='Escape'){res.style.display='none';q.blur()}});
document.getElementById('menu').onclick=()=>document.querySelector('nav.side').classList.toggle('open');
document.querySelectorAll('pre').forEach(p=>{const b=document.createElement('button');b.className='cp';b.textContent='Copy';
b.onclick=()=>{navigator.clipboard.writeText(p.innerText.replace(/Copy$/,'').trimEnd());b.textContent='Copied';setTimeout(()=>b.textContent='Copy',1200)};p.appendChild(b)});
"""

GROUP_ORDER = ["README", "GETTING_STARTED", "getting-started", "COOKBOOK", "cookbook", "tutorial", "polls", "testing", "WIDGETS", "WEBSOCKET",
               "NOTES_TUTORIAL", "DEVTOOLS", "PERFORMANCE", "BENCHMARKS", "DEPLOY", "FLUTTER_MIGRATION", "MIGRATION", "STABILITY", "API"]


def order_key(p):
    stem = Path(p.rel).stem
    top = Path(p.rel).parts[0] if len(Path(p.rel).parts) > 1 else stem
    key = top if top in GROUP_ORDER else stem
    return (GROUP_ORDER.index(key) if key in GROUP_ORDER else 50, p.rel)


def main():
    name, version, tagline = read_meta()
    repo = f"https://github.com/yerux-lang/{ROOT.name}"
    pages = []
    readme = ROOT / "README.md"
    if readme.exists(): pages.append(Page(readme, "index.html"))
    docs = ROOT / "docs"
    for f in sorted(docs.rglob("*.md")) if docs.exists() else []:
        rel = f.relative_to(docs).with_suffix(".html").as_posix()
        if f.name.lower() == "readme.md": rel = (Path(rel).parent / "index.html").as_posix() if Path(rel).parent != Path(".") else "docs-index.html"
        pages.append(Page(f, rel))
    for f in ("API.txt",):
        if (docs / f).exists(): pages.append(Page(docs / f, "api.html"))
    for extra in ("CHANGELOG.md", "SECURITY.md"):
        if (ROOT / extra).exists(): pages.append(Page(ROOT / extra, extra.replace(".md", ".html").lower()))
    for p in pages:
        if p.src.suffix == ".txt":
            p.title = "Public API"
            p.body = f"<h1>Public API<a class=\"anchor\" href=\"#\"></a></h1><p>The stable surface of {esc(name)}, checked by CI against the sources.</p><pre><code>{esc(p.src.read_text())}</code></pre>"
            p.text = p.src.read_text()
        else:
            p.title = p.rel
            render(p.src.read_text(), p)
            if p.title == p.rel: p.title = Path(p.rel).stem.replace("-", " ").replace("_", " ").title()
    if OUT.exists(): shutil.rmtree(OUT)
    OUT.mkdir(parents=True)
    nav_pages = sorted([p for p in pages if p.rel != "index.html"], key=order_key)
    docs_first = [p for p in pages if p.rel == "index.html"] + nav_pages

    for n, p in enumerate(docs_first):
        depth = p.rel.count("/")
        root = "../" * depth
        nav, group = [], None
        for q in docs_first:
            g = Path(q.rel).parts[0] if "/" in q.rel else ("Overview" if q.rel == "index.html" else ("Project" if q.rel in ("changelog.html", "security.html") else "Guides"))
            if g != group:
                nav.append(f"<h4>{html.escape(g.replace('-', ' ').title())}</h4>"); group = g
            nav.append(f'<a href="{root}{q.rel}"{" class=cur" if q is p else ""}>{html.escape(q.title)}</a>')
        toc = "".join(f'<a class="l{l}" href="#{i}">{html.escape(t)}</a>' for l, t, i in p.headings if l in (2, 3))
        prev_n = (f'<a href="{root}{docs_first[n-1].rel}">&larr; {html.escape(docs_first[n-1].title)}</a>' if n else "<span></span>")
        next_n = (f'<a href="{root}{docs_first[n+1].rel}">{html.escape(docs_first[n+1].title)} &rarr;</a>' if n + 1 < len(docs_first) else "<span></span>")
        edit = ""
        if p.src.suffix == ".md": edit = f' &middot; <a href="{repo}/blob/main/{p.src.relative_to(ROOT).as_posix()}">Edit on GitHub</a>'
        page_html = f"""<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>{html.escape(p.title)} · {html.escape(name)}</title><meta name="description" content="{html.escape(tagline)}">
<style>{CSS}</style></head><body><a class="skip" href="#main">Skip to content</a>
<header><button id="menu" aria-label="Menu">&#9776;</button><a class="brand" href="{root}index.html">{html.escape(name)}</a><span class="ver">{html.escape(version)}</span>
<a href="{repo}">GitHub</a><input id="q" type="search" placeholder="Search docs  ( / )" aria-label="Search"><div id="res"></div></header>
<div class="wrap"><nav class="side" aria-label="Documentation">{"".join(nav)}</nav>
<main id="main">{p.body}<div class="pn">{prev_n}{next_n}</div><footer>{html.escape(name)} {html.escape(version)}{edit}</footer></main>
<aside class="toc" aria-label="On this page">{toc}</aside></div>
<script>const ROOT={json.dumps(root)};{JS}</script></body></html>"""
        dest = OUT / p.rel
        dest.parent.mkdir(parents=True, exist_ok=True)
        dest.write_text(page_html)

    (OUT / "search.json").write_text(json.dumps([{"title": p.title, "url": p.rel, "text": p.text[:6000]} for p in docs_first]))
    (OUT / ".nojekyll").write_text("")
    for ext in ("png", "svg", "jpg", "gif"):
        for img in list(docs.rglob(f"*.{ext}")) if docs.exists() else []:
            d = OUT / img.relative_to(docs); d.parent.mkdir(parents=True, exist_ok=True); shutil.copy(img, d)
    print(f"{name}: {len(docs_first)} pages -> {OUT}")


main()
