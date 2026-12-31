#!/usr/bin/env python3
"""Erzeugt aus dem Facebook-Export (profile_posts_1.html) DokuWiki-Textdateien.

Aufruf:
    python3 -I scripts/facebook_to_dokuwiki.py [--html FILE] [--pages DIR] [--ns blog:main]
                                               [--overview blog:facebook] [--media-ns facebook]

Standard (relativ zum Repo-Root, also dem Elternverzeichnis von scripts/):
    html:  docs/facebook/profile_posts_1.html
    pages: docs/dokuwiki/pages     -> <pages>/blog/main/<YYYYMMDD_HHMMSS>.txt (die Posts, im Blog)
                                      <pages>/blog/facebook.txt (Uebersicht, kein Blogpost)
    Das Dateidatum jeder Seite wird auf das Postdatum gesetzt.

Jeder Post wird eine eigene Seite. Die Seiten sind chronologisch (aelteste zuerst) verkettet:
oben und unten steht "Previous | Overview | Next". Die Uebersicht `<ns>:start` listet alle
Posts, neueste zuerst. Bilder werden NICHT kopiert, sie bleiben in <html-Ordner>/media. Sie
werden als {{:<media-ns>:<album>:<datei>?500}} (Kleinbuchstaben) referenziert, wobei der
Medien-Namensraum <media-ns> dem Ordner <html-Ordner>/media entspricht. render_docs.py bindet diesen Ordner
standardmaessig als Medien-Namensraum `facebook` ein.

Nur Standardbibliothek, keine Abhaengigkeiten.
"""
import argparse
import os
import re
import shutil
import sys
from datetime import datetime
from html.parser import HTMLParser
from pathlib import Path

VOID = {"br", "img", "meta", "link", "hr", "input", "source", "base"}
MONTHS = {"jan": 1, "feb": 2, "mär": 3, "mar": 3, "apr": 4, "mai": 5, "jun": 6,
          "jul": 7, "aug": 8, "sep": 9, "okt": 10, "nov": 11, "dez": 12}
IMAGE_EXT = {".png", ".jpg", ".jpeg", ".gif", ".webp", ".avif", ".bmp", ".svg"}
IMG_WIDTH = 500


# ---------- Mini-DOM ----------
class Node:
    def __init__(self, tag, attrs=None, parent=None):
        self.tag, self.attrs, self.parent, self.children = tag, dict(attrs or {}), parent, []

    def has_class(self, name):
        return name in (self.attrs.get("class") or "").split()

    def walk(self):
        for c in self.children:
            if isinstance(c, Node):
                yield c
                yield from c.walk()


class TreeBuilder(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.root = Node("root")
        self.stack = [self.root]

    def handle_starttag(self, tag, attrs):
        node = Node(tag, attrs, self.stack[-1])
        self.stack[-1].children.append(node)
        if tag not in VOID:
            self.stack.append(node)

    def handle_startendtag(self, tag, attrs):
        self.stack[-1].children.append(Node(tag, attrs, self.stack[-1]))

    def handle_endtag(self, tag):
        for i in range(len(self.stack) - 1, 0, -1):
            if self.stack[i].tag == tag:
                del self.stack[i:]
                return

    def handle_data(self, data):
        self.stack[-1].children.append(data)


def to_text(node):
    if isinstance(node, str):
        return node
    if node.tag == "br":
        return "\n"
    if node.tag == "a" and node.attrs.get("href"):
        return node.attrs["href"]
    return "".join(to_text(c) for c in node.children)


# ---------- Hilfsfunktionen ----------
def parse_date(s):
    m = re.match(r"^\s*([A-Za-zäöüÄÖÜ]+)\.?\s+(\d{1,2}),\s+(\d{4})\s+(\d{1,2}):(\d{2}):(\d{2})\s*(am|pm)", s)
    if not m:
        return None
    mon = MONTHS.get(m.group(1).lower()[:3])
    if not mon:
        return None
    h = int(m.group(4)) % 12 + (12 if m.group(7) == "pm" else 0)
    return datetime(int(m.group(3)), mon, int(m.group(2)), h, int(m.group(5)), int(m.group(6)))


def wiki_text(raw):
    """Facebook-Rohtext -> DokuWiki-Absaetze/-Listen."""
    lines = [l.strip() for l in raw.replace("\xa0", " ").split("\n")]
    out, block = [], []

    def flush():
        if block:
            out.append(" \\\\\n".join(block))
            block.clear()

    for l in lines:
        if not l:
            flush()
            out.append("")
            continue
        m = re.match(r"^[-*•]\s+(.*)$", l)
        if m:
            flush()
            out.append("  * " + m.group(1))
        else:
            block.append(l)
    flush()
    text = "\n".join(out)
    # Listenzeilen duerfen nicht von Leerzeilen unterbrochen werden, Absaetze schon
    return re.sub(r"\n{3,}", "\n\n", text).strip()


def make_title(text, fallback):
    first = next((l.strip() for l in text.split("\n") if l.strip()), "")
    first = re.sub(r"https?://\S+", "", first).strip(" -*•")
    first = first.replace("=", "").strip()
    if not first:
        return fallback
    if len(first) > 60:
        first = first[:60].rsplit(" ", 1)[0].rstrip(",.;:") + " …"
    return first


def main():
    root = Path(__file__).resolve().parent.parent
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--html", type=Path, default=root / "docs/facebook/profile_posts_1.html")
    ap.add_argument("--pages", type=Path, default=root / "docs/dokuwiki/pages")
    ap.add_argument("--ns", default="blog:main",
                    help="DokuWiki-Namensraum der Post-Seiten (Standard: blog:main, "
                         "dort liegen auch die uebrigen Blogposts)")
    ap.add_argument("--overview", default="blog:facebook",
                    help="Seiten-ID der Uebersicht (Standard: blog:facebook); liegt bewusst "
                         "ausserhalb von --ns, damit sie nicht selbst als Blogpost erscheint")
    ap.add_argument("--media-ns", default="facebook",
                    help="Medien-Namensraum fuer docs/facebook/media (Standard: facebook, "
                         "muss zu render_docs.py --extra-media passen)")
    args = ap.parse_args()

    if not args.html.is_file():
        sys.exit(f"HTML-Datei nicht gefunden: {args.html}")
    ns = args.ns.strip(":").lower()
    media_ns = args.media_ns.strip(":").lower()
    overview_id = args.overview.strip(":").lower()
    fb_dir = args.html.resolve().parent
    warnings = []

    tb = TreeBuilder()
    tb.feed(args.html.read_text(encoding="utf-8", errors="replace"))
    sections = [n for n in tb.root.walk() if n.tag == "section" and n.has_class("_a6-g")]

    posts, seen = [], set()
    for sec in sections:
        footer = next((n for n in sec.walk() if n.has_class("_a72d")), None)
        dt = parse_date(to_text(footer)) if footer else None
        if not dt:
            warnings.append("Post ohne lesbares Datum uebersprungen: " + to_text(sec)[:60].strip())
            continue
        pins = [n for n in sec.walk() if n.has_class("_2pin")]
        text = ""
        if len(pins) >= 2:
            first_div = next((c for c in pins[-1].children if isinstance(c, Node) and c.tag == "div"), None)
            if first_div:
                raw = to_text(first_div).strip()
                if not re.search(r"aktualisiert\s*$", raw):
                    text = wiki_text(raw)
        scope = pins[0] if pins else sec
        links = []
        for a in scope.walk():
            href = a.attrs.get("href") if a.tag == "a" else None
            if href and re.match(r"https?://", href) and href not in links and href not in text:
                links.append(href)
        media = []
        for n in scope.walk():
            src = n.attrs.get("src") if n.tag in ("img", "source", "video") else None
            if src and src not in media:
                media.append(src)
        if not (text or links or media):
            continue  # leerer Status-Update
        key = (dt, text, tuple(links), tuple(media))
        if key in seen:
            warnings.append(f"Duplikat uebersprungen: {dt:%Y-%m-%d %H:%M:%S} {make_title(text, 'Link')}")
            continue
        seen.add(key)
        posts.append({"dt": dt, "text": text, "links": links, "media": media})

    posts.sort(key=lambda p: p["dt"])  # Kette: aelteste zuerst

    used = set()
    for p in posts:
        pid = p["dt"].strftime("%Y%m%d_%H%M%S")
        base, n = pid, 2
        while pid in used:
            pid, n = f"{base}_{n}", n + 1
        used.add(pid)
        p["id"] = pid
        p["title"] = make_title(
            p["text"], "Photos" if p["media"] else "Shared link"
        )

    # Medien-IDs bilden (Dateien bleiben am Originalplatz)
    for p in posts:
        refs = []
        for src in p["media"]:
            m = re.search(r"/media/(.+)$", src.replace("\\", "/"))
            relp = m.group(1) if m else Path(src).name
            parts = [x.lower() for x in relp.split("/") if x]
            source = fb_dir / "media" / relp
            if not source.is_file():
                warnings.append(f"{p['id']}: Bild nicht gefunden: {source}")
                continue
            mid = ":".join([media_ns] + parts)
            refs.append((mid, Path(relp).suffix.lower() in IMAGE_EXT))
        p["refs"] = refs

    out_dir = args.pages / Path(*ns.split(":"))
    out_dir.mkdir(parents=True, exist_ok=True)

    for i, p in enumerate(posts):
        prev_l = f"[[:{ns}:{posts[i - 1]['id']}|« Previous]]" if i > 0 else "« Previous"
        next_l = f"[[:{ns}:{posts[i + 1]['id']}|Next »]]" if i + 1 < len(posts) else "Next »"
        nav = f"{prev_l} | [[:{overview_id}|Overview]] | {next_l}"
        body = [f"====== {p['title']} ======", f"//{p['dt']:%Y-%m-%d %H:%M}//", "", nav, ""]
        if p["text"]:
            body += [p["text"], ""]
        for url in p["links"]:
            body += [f"[[{url}|{url}]]", ""]
        for mid, is_img in p["refs"]:
            body += [f"{{{{:{mid}?{IMG_WIDTH}|}}}}" if is_img else f"{{{{:{mid}|}}}}", ""]
        body += ["----", nav, ""]
        page_file = out_dir / f"{p['id']}.txt"
        page_file.write_text("\n".join(body), encoding="utf-8")
        ts = p["dt"].timestamp()
        os.utime(page_file, (ts, ts))  # Dateidatum = Postdatum (fuer Sortierung nach Datum)

    overview = [f"====== Facebook Posts ======", "", "Chronologisch verkettet, neueste zuerst. "
                f"[[:{ns}:{posts[0]['id']}|Zum ersten Post]]" if posts else "", ""]
    for p in reversed(posts):
        overview.append(f"  * {p['dt']:%Y-%m-%d} [[:{ns}:{p['id']}|{p['title']}]]")
    overview_file = args.pages / Path(*overview_id.split(":"))
    overview_file = overview_file.with_name(overview_file.name + ".txt")
    overview_file.parent.mkdir(parents=True, exist_ok=True)
    overview_file.write_text("\n".join(overview) + "\n", encoding="utf-8")

    print(f"{len(posts)} Posts nach {out_dir} geschrieben.")
    if warnings:
        print(f"\n{len(warnings)} Hinweise:", file=sys.stderr)
        for w in warnings:
            print("  " + w, file=sys.stderr)


if __name__ == "__main__":
    main()
