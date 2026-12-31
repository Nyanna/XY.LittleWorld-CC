#!/usr/bin/env python3
"""Rendert die DokuWiki-Textdateien (docs/dokuwiki/pages) nach HTML (docs/).

Aufruf:
    python3 -I scripts/render_docs.py [--pages DIR] [--media DIR] [--out DIR]

Standard (relativ zum Repo-Root, also dem Elternverzeichnis von scripts/):
    pages: docs/dokuwiki/pages
    media: docs/dokuwiki/media
    out:   docs

Seite `a:b:c` wird zu `<out>/rendered/a/b/c.html`, die Startseite `index` zu `<out>/index.html`.
Interne Links und Medien werden zu relativen Pfaden aufgeloest. Medien bleiben in
docs/dokuwiki/media und werden von den HTML-Dateien dorthin verlinkt.
Zusaetzlich wird docs/facebook/media als Medien-Namensraum `facebook` eingebunden (--extra-media),
damit die Facebook-Bilder am Originalplatz bleiben koennen.
Nicht aufloesbare Links/Medien werden als Warnung ausgegeben (Linktext bleibt erhalten).

Nur Standardbibliothek, keine Abhaengigkeiten.
"""
import argparse
import html
import os
import re
import sys
from pathlib import Path

IMAGE_EXT = {".png", ".jpg", ".jpeg", ".gif", ".svg", ".webp", ".avif", ".bmp", ".ico"}
INTERWIKI = {
    "doku": "https://www.dokuwiki.org/{}",
    "wp": "https://en.wikipedia.org/wiki/{}",
    "wpde": "https://de.wikipedia.org/wiki/{}",
    "google": "https://www.google.com/search?q={}",
}
MAX_INCLUDE_DEPTH = 5

CSS = """
body{font-family:sans-serif;max-width:60em;margin:0 auto;padding:1em;line-height:1.5;color:#222}
nav{border-bottom:1px solid #ccc;margin-bottom:1em;padding-bottom:.5em}
img{max-width:100%}
table{border-collapse:collapse;margin:1em 0}
th,td{border:1px solid #ccc;padding:.3em .6em;text-align:left;vertical-align:top}
th{background:#eee}
pre{background:#f4f4f4;padding:.6em;overflow:auto}
.wrap-left{float:left;margin:0 1em 1em 0}
.wrap-right{float:right;margin:0 0 1em 1em}
.wrap-center{text-align:center}
.gallery a{display:inline-block;margin:0 .3em .3em 0}
"""


def esc(s):
    return html.escape(s, quote=False)


def attr(s):
    return html.escape(s, quote=True)


def clean_id(s):
    s = s.strip().lower().replace(" ", "_")
    s = re.sub(r"[:;/]+", ":", s)
    s = re.sub(r"[^a-z0-9_.\-:]", "", s)
    return s.strip(":") if not s.endswith(":") else s


def slug(s):
    return re.sub(r"[^a-z0-9_\-]+", "_", s.lower()).strip("_")


class Site:
    def __init__(self, pages_dir, media_dir, out_dir, extra_media=()):
        self.pages_dir, self.media_dir, self.out_dir = pages_dir, media_dir, out_dir
        self.pages = {}  # id -> Path(txt)
        self.titles = {}
        self.media = {}  # lower id -> real id
        self.media_files = {}  # real id -> Path
        self.warnings = []
        for p in sorted(pages_dir.rglob("*.txt")):
            pid = ":".join(p.relative_to(pages_dir).with_suffix("").parts)
            self.pages[pid] = p
            self.titles[pid] = self._title(p) or pid.split(":")[-1]
        if media_dir.is_dir():
            for p in media_dir.rglob("*"):
                if p.is_file():
                    mid = ":".join(p.relative_to(media_dir).parts)
                    self.media[mid.lower()] = mid
                    self.media_files[mid] = p
        # zusaetzliche Medienwurzeln: Namensraum -> Verzeichnis (Dateien bleiben am Originalplatz)
        for ns, d in extra_media:
            if not d.is_dir():
                continue
            for p in d.rglob("*"):
                if p.is_file():
                    mid = ":".join([ns] + list(p.relative_to(d).parts))
                    self.media.setdefault(mid.lower(), mid)
                    self.media_files.setdefault(mid, p)
        if "start" not in self.pages and "index" in self.pages:
            self.pages["start"] = self.pages["index"]
            self.titles["start"] = self.titles["index"]

    @staticmethod
    def _title(path):
        for line in path.read_text(encoding="utf-8", errors="replace").splitlines():
            m = re.match(r"^\s*={2,6}\s*(.*?)\s*=+\s*$", line)
            if m and m.group(1):
                return m.group(1)
        return None

    def warn(self, page, msg):
        self.warnings.append(f"{page}: {msg}")

    def out_path(self, pid):
        if pid in ("start", "index"):
            return self.out_dir / "index.html"
        return self.out_dir / "rendered" / (pid.replace(":", "/") + ".html")

    @staticmethod
    def candidates(raw, cur_ns):
        raw = raw.strip()
        if raw.startswith(":"):
            return [raw[1:].strip()]
        c = []
        if cur_ns:
            c.append(cur_ns + ":" + raw)
        c.append(raw)
        return c

    def resolve_page(self, raw, cur_ns):
        for c in self.candidates(raw, cur_ns):
            c = clean_id(c) if not c.endswith(":") else clean_id(c[:-1]) + ":"
            if c in ("", ":"):
                c = "start"
            if c.endswith(":"):
                ns = c[:-1]
                for alt in (ns + ":start", ns + ":index", ns):
                    if alt in self.pages:
                        return alt
                continue
            if c in self.pages:
                return c
            for alt in (c + ":start", c + ":index"):
                if alt in self.pages:
                    return alt
        return None

    def resolve_media(self, raw, cur_ns):
        for c in self.candidates(raw, cur_ns):
            key = c.strip(":").lower()
            real = self.media.get(key.replace(" ", "_")) or self.media.get(key)
            if real:
                return real
        return None

    def media_path(self, mid):
        return self.media_files[mid]

    def media_ns_files(self, raw, cur_ns):
        for c in self.candidates(raw.strip(), cur_ns):
            ns = c.strip(":").lower()
            files = sorted(v for k, v in self.media.items() if ":" in k and k.rsplit(":", 1)[0] == ns)
            files = [f for f in files if Path(f).suffix.lower() in IMAGE_EXT]
            if files:
                return files
        return []


def rel(from_file, to_path):
    return Path(os.path.relpath(to_path, from_file.parent)).as_posix().replace(" ", "%20")


class Converter:
    def __init__(self, site, page_id, out_file, depth=0):
        self.site, self.page_id, self.out_file, self.depth = site, page_id, out_file, depth
        self.ns = page_id.rsplit(":", 1)[0] if ":" in page_id else ""
        self.stash = []

    # ---------- Platzhalter ----------
    def hold(self, text):
        self.stash.append(text)
        return f"\x00{len(self.stash) - 1}\x00"

    def restore(self, text):
        while "\x00" in text:
            new = re.sub(r"\x00(\d+)\x00", lambda m: self.stash[int(m.group(1))], text)
            if new == text:
                break
            text = new
        return text

    # ---------- Medien ----------
    def media_html(self, spec):
        body, _, alt = spec.strip().partition("|")
        alt = alt.strip()
        body = body.strip()
        if body.startswith("rss>"):  # Feed-Plugin: nicht renderbar, nur verlinken
            url = body[4:].split()[0]
            return f'<a href="{attr(url)}">{esc(alt or url)}</a>'
        if re.match(r"^https?://", body):  # externes Bild
            return f'<img src="{attr(body)}" alt="{attr(alt)}">'
        ref, _, query = body.partition("?")
        width = height = None
        nolink = False
        for o in (o for o in query.split("&") if o):
            m = re.fullmatch(r"(\d+)(?:x(\d+))?", o)
            if m:
                width, height = m.group(1), m.group(2)
            elif o == "nolink":
                nolink = True
        mid = self.site.resolve_media(ref, self.ns)
        if not mid:
            self.site.warn(self.page_id, f"Medium nicht gefunden: {ref}")
            return esc(alt)
        target = attr(rel(self.out_file, self.site.media_path(mid)))
        if Path(mid).suffix.lower() not in IMAGE_EXT:
            return f'<a href="{target}">{esc(alt or Path(mid).name)}</a>'
        size = (f' width="{width}"' if width else "") + (f' height="{height}"' if height else "")
        img = f'<img src="{target}" alt="{attr(alt)}"{size}>'
        return img if nolink else f'<a href="{target}">{img}</a>'

    def media_inline(self, text):
        parts = re.split(r"(\{\{.*?\}\})", text)
        return "".join(self.media_html(p[2:-2]) if p.startswith("{{") else esc(p) for p in parts)

    # ---------- Links ----------
    def link_html(self, target, title):
        target = target.strip()
        title = (title or "").strip()
        title_html = self.media_inline(title) if title else ""

        def a(url, default):
            return f'<a href="{attr(url)}">{title_html or esc(default)}</a>'

        if re.match(r"^[a-z][a-z0-9+.\-]*://", target, re.I) or target.startswith("mailto:"):
            return a(target, target)
        m = re.match(r"^([a-z0-9_]+)>(.*)$", target, re.I)
        if m:
            wiki, path = m.group(1).lower(), m.group(2)
            if wiki in INTERWIKI:
                return a(INTERWIKI[wiki].format(path), path)
            if wiki == "this":
                # z.B. this>lib/exe/detail.php?id=...&media=ns:datei.png -> direkt auf das Medium
                mm = re.search(r"[?&]media=([^&]+)", path)
                if mm:
                    mid = self.site.resolve_media(mm.group(1).replace("%3A", ":"), "")
                    if mid:
                        return a(rel(self.out_file, self.site.media_path(mid)), mid)
                return title_html or esc(path)  # Admin-/Konfigurations-Links ohne Ziel
            self.site.warn(self.page_id, f"Interwiki nicht aufloesbar: {target}")
            return title_html or esc(path)
        if target.startswith("\\\\"):  # Windows-Freigabe, kein Web-Ziel
            return title_html or esc(target)
        page, _, frag = target.partition("#")
        if not page:
            return a("#" + slug(frag), frag)
        pid = self.site.resolve_page(page, self.ns)
        if not pid:
            self.site.warn(self.page_id, f"Seite nicht gefunden: {target}")
            return title_html or esc(page.split(":")[-1])
        url = rel(self.out_file, self.site.out_path(pid)) + (f"#{slug(frag)}" if frag else "")
        return a(url, self.site.titles[pid])

    # ---------- Plugins ----------
    def plugin(self, body):
        m = re.match(r"^\s*(youtube|gallery|blog|page)>\s*(.*?)\s*$", body, re.S)
        if not m:
            return None
        kind, arg = m.groups()
        arg, _, query = arg.partition("?")
        arg = arg.strip()
        if kind == "youtube":
            size = re.search(r"(\d+)x(\d+)", query)
            w, h = size.groups() if size else ("480", "288")
            return (
                f'<iframe width="{w}" height="{h}" src="https://www.youtube.com/embed/{attr(arg)}" '
                f'frameborder="0" allowfullscreen></iframe>'
            )
        if kind == "gallery":
            files = self.site.media_ns_files(arg, self.ns)
            if not files:
                self.site.warn(self.page_id, f"Galerie leer/nicht gefunden: {arg}")
                return ""
            if "reverse" in query:
                files = files[::-1]
            size = re.search(r"(\d+)x\d+", query)
            w = size.group(1) if size else "190"
            items = []
            for f in files:
                t = attr(rel(self.out_file, self.site.media_path(f)))
                items.append(f'<a href="{t}"><img src="{t}" alt="{attr(Path(f).name)}" width="{w}"></a>')
            return '<div class="gallery">' + "\n".join(items) + "</div>"
        if kind == "blog":
            ns = clean_id(arg).rstrip(":")
            ids = sorted(
                p for p in self.site.pages
                if p.rsplit(":", 1)[0] == ns and not p.endswith(":start")
            )
            lis = "\n".join(
                f'<li><a href="{attr(rel(self.out_file, self.site.out_path(p)))}">'
                f"{esc(self.site.titles[p])}</a></li>"
                for p in ids
            )
            return f"<ul>\n{lis}\n</ul>"
        if kind == "page":
            pid = self.site.resolve_page(arg, self.ns)
            if not pid or self.depth >= MAX_INCLUDE_DEPTH:
                self.site.warn(self.page_id, f"Include nicht moeglich: {arg}")
                return ""
            sub = Converter(self.site, pid, self.out_file, self.depth + 1)
            return sub.convert(self.site.pages[pid].read_text(encoding="utf-8", errors="replace"))
        return None

    # ---------- Inline ----------
    def inline(self, text):
        text = re.sub(
            r"%%(.*?)%%|<nowiki>(.*?)</nowiki>",
            lambda m: self.hold(esc(m.group(1) or m.group(2) or "")),
            text,
        )
        text = re.sub(r"''(.*?)''", lambda m: self.hold(f"<code>{esc(m.group(1))}</code>"), text)
        text = re.sub(r"~~[A-Z_]+~~", "", text)
        text = re.sub(r"</?(?:sub|sup|del)>", lambda m: self.hold(m.group(0)), text)

        def plug(m):
            r = self.plugin(m.group(1))
            return self.hold(r) if r is not None else m.group(0)

        text = re.sub(r"\{\{(\s*(?:youtube|gallery|blog|page)>.*?)\}\}", plug, text)
        text = re.sub(
            r"\[\[([^\]|]+?)(?:\|((?:\{\{.*?\}\}|[^\]])*?))?\]\]",
            lambda m: self.hold(self.link_html(m.group(1), m.group(2))),
            text,
        )
        text = re.sub(r"\{\{(.*?)\}\}", lambda m: self.hold(self.media_html(m.group(1))), text)
        text = re.sub(
            r"<(https?://[^>\s]+)>",
            lambda m: self.hold(f'<a href="{attr(m.group(1))}">{esc(m.group(1))}</a>'),
            text,
        )
        text = re.sub(
            r"(?<![\w(\"\[])(https?://[^\s<>)\]]+)",
            lambda m: self.hold(f'<a href="{attr(m.group(1))}">{esc(m.group(1))}</a>'),
            text,
        )
        text = esc(text)
        text = re.sub(r"\*\*(.+?)\*\*", r"<strong>\1</strong>", text)
        text = re.sub(r"(?<!:)//(.+?)(?<!:)//", r"<em>\1</em>", text)
        text = re.sub(r"__(.+?)__", r"<u>\1</u>", text)
        text = re.sub(r"\(\((.*?)\)\)", r" (\1)", text)
        text = re.sub(r"\\\\(\s|$)", "<br>", text)
        return self.restore(text)

    # ---------- Tabellen ----------
    def table(self, rows):
        html_rows = []
        for row in rows:
            held = re.sub(
                r"\[\[.*?\]\]|\{\{.*?\}\}|%%.*?%%|''.*?''", lambda m: self.hold(m.group(0)), row.strip()
            )
            parts = re.split(r"([\^|])", held)
            cells = []
            for k in range(1, len(parts), 2):
                sep = parts[k]
                content = parts[k + 1] if k + 1 < len(parts) else ""
                if k + 1 >= len(parts) - 1 and content == "" and k + 2 > len(parts) - 1:
                    break  # abschliessender Trenner
                if content == "" and cells:
                    cells[-1][2] += 1  # leere Zelle = colspan
                    continue
                cells.append([sep, content, 1])
            tds = []
            for sep, content, span in cells:
                tag = "th" if sep == "^" else "td"
                cs = f' colspan="{span}"' if span > 1 else ""
                tds.append(f"<{tag}{cs}>{self.inline(self.restore(content).strip())}</{tag}>")
            html_rows.append("<tr>" + "".join(tds) + "</tr>")
        return "<table>\n" + "\n".join(html_rows) + "\n</table>"

    # ---------- Listen ----------
    @staticmethod
    def render_list(items):
        out, stack = [], []
        for depth, tag, content in items:
            while stack and stack[-1][0] > depth:
                out.append(f"</li></{stack.pop()[1]}>")
            if stack and stack[-1][0] == depth:
                if stack[-1][1] != tag:
                    out.append(f"</li></{stack.pop()[1]}><{tag}><li>{content}")
                    stack.append((depth, tag))
                else:
                    out.append(f"</li><li>{content}")
            else:
                out.append(f"<{tag}><li>{content}")
                stack.append((depth, tag))
        while stack:
            out.append(f"</li></{stack.pop()[1]}>")
        return "".join(out)

    # ---------- Block-Ebene ----------
    def convert(self, source):
        lines = source.replace("\r\n", "\n").split("\n")
        out, para, items = [], [], []
        i = 0

        def flush():
            if para:
                out.append("<p>" + "\n".join(para) + "</p>")
                para.clear()
            if items:
                out.append(self.render_list(items))
                items.clear()

        while i < len(lines):
            line = lines[i]
            stripped = line.strip()

            m = re.match(r"^\s*<(code|file)(?:\s+(\w+))?[^>]*>(.*)$", line)
            if m:
                flush()
                kind, rest = m.group(1), m.group(3)
                end = f"</{kind}>"
                buf = []
                if end in rest:
                    buf.append(rest.split(end)[0])
                else:
                    if rest:
                        buf.append(rest)
                    i += 1
                    while i < len(lines) and end not in lines[i]:
                        buf.append(lines[i])
                        i += 1
                    if i < len(lines) and lines[i].split(end)[0]:
                        buf.append(lines[i].split(end)[0])
                out.append("<pre><code>" + esc("\n".join(buf)) + "</code></pre>")
                i += 1
                continue

            if stripped in ("", "//"):
                flush()
                i += 1
                continue

            m = re.match(r"^<WRAP\s*([^>]*)>$", stripped, re.I)
            if m:
                flush()
                classes = " ".join(["wrap"] + ["wrap-" + slug(c) for c in m.group(1).split()])
                out.append(f'<div class="{classes}">')
                i += 1
                continue
            if re.match(r"^</WRAP>$", stripped, re.I):
                flush()
                out.append("</div>")
                i += 1
                continue

            m = re.match(r"^\s*(={2,6})\s*(.*?)\s*=+\s*$", line)
            if m:
                flush()
                level = max(1, 7 - len(m.group(1)))
                title = m.group(2)
                out.append(f'<h{level} id="{slug(title)}">{self.inline(title)}</h{level}>')
                i += 1
                continue

            if re.match(r"^\s*-{4,}\s*$", line):
                flush()
                out.append("<hr>")
                i += 1
                continue

            if stripped[0] in "^|":
                flush()
                rows = []
                while i < len(lines) and lines[i].strip() and lines[i].strip()[0] in "^|":
                    rows.append(lines[i])
                    i += 1
                out.append(self.table(rows))
                continue

            m = re.match(r"^(\s{2,})([*-])\s+(.*)$", line)
            if m:
                if para:
                    flush()
                depth = max(0, len(m.group(1).replace("\t", "  ")) // 2 - 1)
                items.append((depth, "ul" if m.group(2) == "*" else "ol", self.inline(m.group(3))))
                i += 1
                continue

            if re.match(r"^(\s{2,}|\t)\S", line):
                if items:
                    d, t, c = items[-1]
                    items[-1] = (d, t, c + " " + self.inline(stripped))
                    i += 1
                    continue
                flush()
                buf = []
                while i < len(lines) and re.match(r"^(\s{2,}|\t)\S|^\s*$", lines[i]) and not re.match(
                    r"^\s{2,}[*-]\s", lines[i]
                ):
                    buf.append(re.sub(r"^(  |\t)", "", lines[i]))
                    i += 1
                while buf and not buf[-1].strip():
                    buf.pop()
                out.append("<pre>" + esc("\n".join(buf)) + "</pre>")
                continue

            if re.match(r"^>", line):
                flush()
                level = len(re.match(r"^>+", line).group(0))
                inner = self.inline(line.lstrip(">").strip())
                out.append("<blockquote>" * level + inner + "</blockquote>" * level)
                i += 1
                continue

            if items:
                flush()
            if re.match(r"^\{\{\s*(gallery|page|blog)>.*\}\}\s*$", stripped):
                flush()
                out.append(self.inline(stripped))
            else:
                para.append(self.inline(stripped))
            i += 1

        flush()
        return "\n".join(out)


def page_html(title, body, home_href):
    return (
        "<!DOCTYPE html>\n"
        '<html lang="en">\n<head>\n<meta charset="utf-8">\n'
        '<meta name="viewport" content="width=device-width, initial-scale=1">\n'
        f"<title>{esc(title)}</title>\n<style>{CSS}</style>\n</head>\n<body>\n"
        f'<nav><a href="{attr(home_href)}">Little World</a></nav>\n<main>\n{body}\n</main>\n</body>\n</html>\n'
    )


def main():
    root = Path(__file__).resolve().parent.parent
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--pages", type=Path, default=root / "docs/dokuwiki/pages")
    ap.add_argument("--media", type=Path, default=root / "docs/dokuwiki/media")
    ap.add_argument("--out", type=Path, default=root / "docs")
    ap.add_argument(
        "--extra-media", action="append", metavar="NS=DIR",
        default=None,
        help="zusaetzliche Medienwurzel, z.B. facebook=docs/facebook/media (Standard: diese)",
    )
    args = ap.parse_args()

    if not args.pages.is_dir():
        sys.exit(f"Pages-Verzeichnis nicht gefunden: {args.pages}")
    extra_spec = args.extra_media or [f"facebook={root / 'docs/facebook/media'}"]
    extra = []
    for spec in extra_spec:
        ns, _, d = spec.partition("=")
        extra.append((ns.strip(":").lower(), Path(d).resolve()))
    site = Site(args.pages.resolve(), args.media.resolve(), args.out.resolve(), extra)

    count = 0
    for pid, src in sorted(site.pages.items()):
        if pid == "start" and site.pages.get("index") == src:
            continue  # Alias auf index
        dst = site.out_path(pid)
        body = Converter(site, pid, dst).convert(src.read_text(encoding="utf-8", errors="replace"))
        dst.parent.mkdir(parents=True, exist_ok=True)
        home = rel(dst, site.out_path("index" if "index" in site.pages else "start"))
        dst.write_text(page_html(site.titles[pid], body, home), encoding="utf-8")
        count += 1

    print(f"{count} Seiten nach {site.out_dir} gerendert.")
    if site.warnings:
        print(f"\n{len(site.warnings)} Warnungen:", file=sys.stderr)
        for w in sorted(set(site.warnings)):
            print("  " + w, file=sys.stderr)


if __name__ == "__main__":
    main()
