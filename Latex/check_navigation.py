"""Check clickable tables of contents in the full, compiled textbook.

Run python3 Latex/check_navigation.py path/to/book.pdf with qpdf 11+ and
Poppler's pdftotext installed. Run after the LuaLaTeX references converge.
"""

import argparse
from functools import lru_cache
from xml.etree import ElementTree as xml
from collections import defaultdict
import json
import re
import subprocess


def require(ok, message):
    if not ok:
        raise ValueError(message)


def read_navigation(pdf):
    raw = subprocess.check_output([
        "qpdf", "--json", "--json-stream-data=none", "--json-key=pages",
        "--json-key=outlines", "--json-key=qpdf", pdf])
    data = json.loads(raw)
    objects = data["qpdf"][1]
    pages = {page["object"]: i for i, page in enumerate(data["pages"], 1)}

    def resolve(ref):
        if isinstance(ref, str) and re.fullmatch(r"\d+ \d+ R", ref):
            return objects["obj:" + ref]["value"]
        return ref

    def destinations(ref):
        node = resolve(ref)
        for kid in node.get("/Kids", []):
            yield from destinations(kid)
        names = resolve(node.get("/Names", []))
        require(len(names) % 2 == 0, "incomplete destination name tree")
        for key, dest in zip(names[::2], names[1::2]):
            target = resolve(dest)
            if isinstance(target, dict):
                target = resolve(target["/D"])
            require(target[0] in pages, f"missing page for {key}")
            yield key, pages[target[0]]

    def bookmarks(nodes):
        for node in nodes:
            page = node["destpageposfrom1"]
            require(page and 1 <= page <= len(pages), f"broken bookmark {node['title']}")
            yield node["title"], page
            yield from bookmarks(node["kids"])

    outline = list(bookmarks(data["outlines"]))
    require(outline, "no PDF outline")
    catalog = resolve(objects["trailer"]["value"]["/Root"])
    named = dict(destinations(resolve(catalog["/Names"])["/Dests"]))
    links = defaultdict(list)
    for ref, n in pages.items():
        for item in resolve(resolve(ref).get("/Annots", [])):
            annot = resolve(item)
            if annot["/Subtype"] != "/Link":
                continue
            action = resolve(annot.get("/A", {}))
            if action.get("/S", "/GoTo") != "/GoTo":
                continue
            key = resolve(action.get("/D", annot.get("/Dest")))
            if isinstance(key, list):
                require(key[0] in pages, f"broken explicit target on page {n}")
                continue
            require(key in named, f"broken link on page {n} to {key}")
            x, y, right, top = resolve(annot["/Rect"])
            require(right > x and top > y, f"empty link on page {n}")
            links[key].append((n, x, y, right, top))
    return named, outline, links


@lru_cache(maxsize=None)
def words(pdf, page):
    """Poppler word centers in PDF coordinates (origin at lower left)."""
    raw = subprocess.check_output(["pdftotext", "-f", str(page), "-l", str(page),
                                   "-bbox", pdf, "-"])
    root = xml.fromstring(raw[raw.index(b"<page "):raw.index(b"</page>") + 7])
    height = float(root.get("height"))
    result = []
    for word in root.iter("word"):
        x = (float(word.get("xMin")) + float(word.get("xMax"))) / 2
        y = (float(word.get("yMin")) + float(word.get("yMax"))) / 2
        result.append((x, height - y, word.text or ""))
    return result


def check_hitboxes(pdf, links, named, key, start, end):
    # Separate regions must cover the heading and its actual printed page.
    # A duplicate annotation over the heading alone cannot satisfy the test.
    titles, numbers = set(), set()
    for n, left, bottom, right, top in links[key]:
        if start <= n < end:
            for x, y, word in words(pdf, n):
                if left <= x <= right and bottom <= y <= top:
                    if any(c.isalpha() for c in word):
                        titles.add((n, right))
                    if word.isdecimal() and named.get("u:page." + word) == named[key]:
                        numbers.add((n, left))
    require(any(a == b and right < left for a, right in titles for b, left in numbers),
            f"missing title or page link to {key} in contents starting on {start}")


def check(pdf, text, named, outline, links):
    first = next(i for i in text if text[i].startswith("Chapter 1\n"))
    short = next(i for i in text if text[i].startswith("Contents\n"))
    long = next(i for i in text if text[i].startswith("Contents (detailed)\n"))
    require(short < long < first, "cannot identify both global contents tables")
    chapters = {m[1]: n for n, page in text.items()
                if (m := re.match(r"Chapter (\d+)\n", page))}
    require({"1", "16", "19", "20", "21"} <= chapters.keys(), "missing chapters")
    for num, start in chapters.items():
        for kind, number in (("chapter", num), ("section", num + ".1")):
            key = f"u:{kind}.{number}"
            # Chapter 7 is a short summary without numbered sections.
            if key == "u:section.7.1" and key not in named:
                continue
            require(key in named, f"missing destination {key}")
            target = named[key]
            if kind == "chapter":
                require(target == start, f"{key} points to {target}, expected {start}")
            else:
                heading = r"^\s*" + re.escape(number) + r"\s+\S"
                require(re.search(heading, text[target], re.M),
                        f"{key} lacks a heading on page {target}")
                check_hitboxes(pdf, links, named, key, start, start + 1)
            require(any(n == target and title.startswith(number + " ")
                        for title, n in outline), f"incorrect outline for {key}")
            for a, b in ((short, long), (long, first)):
                check_hitboxes(pdf, links, named, key, a, b)
    # Title-page numbering must not capture references to main-matter page 1.
    for key in ("u:page.1", "u:page.i"):
        require(key in named, f"missing page destination {key}")
    require(short < named["u:page.1"] <= first and named["u:page.i"] < short,
            "unnumbered title page captured a numbered destination")
    print(f"{len(text)} pages, {len(chapters)} chapter checks, {len(outline)} bookmarks,"
          f" {sum(map(len, links.values()))} named links")
    print("Chapter starts", chapters)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("pdf")
    path = parser.parse_args().pdf
    subprocess.run(["qpdf", "--check", path], check=True, stdout=subprocess.DEVNULL)
    nav = read_navigation(path)
    raw = subprocess.check_output(["pdftotext", "-layout", path, "-"]).decode()
    check(path, {n: p.strip() for n, p in enumerate(raw.split("\f")[:-1], 1)}, *nav)
