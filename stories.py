#!/usr/bin/env python3
"""Fetch the next German story from LingoStories and publish it to an RSS feed
that KOReader's News Downloader can pull. German text first, English after.
Standard library only, no installs needed."""

import json
import re
import sys
import urllib.request
from datetime import datetime, timezone
from email.utils import format_datetime
from html import escape
from html.parser import HTMLParser
from pathlib import Path

BASE = "https://www.lingostories.app"
LEVELS = ["a1", "a2", "b1"]          # reading order: easiest first
FEED_SIZE = 7                       # how many recent stories the feed keeps
ROOT = Path(__file__).parent
STATE = ROOT / "state.json"
DOCS = ROOT / "docs"
UA = "Mozilla/5.0 (personal KOReader feed; one story per day)"


def get(url):
    req = urllib.request.Request(url, headers={"User-Agent": UA})
    with urllib.request.urlopen(req, timeout=30) as r:
        return r.read().decode("utf-8")


def story_paths():
    """All German story URLs from the sitemap, ordered A1 -> A2 -> B1."""
    sm = get(BASE + "/sitemap.xml")
    found = re.findall(r"<loc>https://www\.lingostories\.app(/de/stories/(a1|a2|b1)/[^<>/]+)</loc>", sm)
    return [p for lvl in LEVELS for p, l in found if l == lvl]


class IslandsParser(HTMLParser):
    """Pulls the JSON out of <script id="__islands">."""
    def __init__(self):
        super().__init__()
        self.inside, self.data = False, []

    def handle_starttag(self, tag, attrs):
        if tag == "script" and dict(attrs).get("id") == "__islands":
            self.inside = True

    def handle_endtag(self, tag):
        if tag == "script":
            self.inside = False

    def handle_data(self, d):
        if self.inside:
            self.data.append(d)


def parse_story(page_html):
    """Return dict(title, level, de=[...], en=[...]) or None if not a story page."""
    p = IslandsParser()
    p.feed(page_html)
    if not p.data:
        return None
    islands = json.loads("".join(p.data)).get("islands", [])
    for isl in islands:
        props = isl.get("p") or {}
        if "StoryWithVocabulary" in isl.get("c", "") and props.get("sentences"):
            s = sorted(props["sentences"], key=lambda x: x.get("position", 0))
            return {
                "title": props.get("storyTitle") or props.get("storySlug", "Geschichte"),
                "level": (props.get("storyLevel") or "").upper(),
                "de": [x["de"] for x in s if x.get("de")],
                "en": [x["en"] for x in s if x.get("en")],
            }
    return None


def paragraphs(sentences, size=5):
    return ["".join(f"{escape(t)} " for t in sentences[i:i + size]).strip()
            for i in range(0, len(sentences), size)]


def story_html(st, url):
    de = "\n".join(f"<p>{p}</p>" for p in paragraphs(st["de"]))
    en = "\n".join(f"<p>{p}</p>" for p in paragraphs(st["en"]))
    return (f"<h1>{escape(st['title'])}</h1>\n<p><i>Level {escape(st['level'])}</i></p>\n"
            f"{de}\n<hr/>\n<h2>English translation</h2>\n{en}\n"
            f'<p><small>Source: <a href="{escape(url)}">LingoStories</a></small></p>')


def write_feed(items):
    entries = []
    for it in items:
        entries.append(
            "<item>"
            f"<title>{escape(it['title'])}</title>"
            f"<link>{escape(it['url'])}</link>"
            f"<guid isPermaLink=\"false\">{escape(it['url'])}</guid>"
            f"<pubDate>{it['date']}</pubDate>"
            f"<description>{escape(it['html'])}</description>"
            "</item>")
    xml = ('<?xml version="1.0" encoding="UTF-8"?>\n<rss version="2.0"><channel>'
           "<title>Daily German Story</title><link>" + BASE + "/de/stories</link>"
           "<description>One LingoStories story per day, German then English</description>"
           + "".join(entries) + "</channel></rss>\n")
    DOCS.mkdir(exist_ok=True)
    (DOCS / "feed.xml").write_text(xml, encoding="utf-8")
    (DOCS / ".nojekyll").write_text("")


def main():
    state = json.loads(STATE.read_text()) if STATE.exists() else {"next": 0, "items": []}
    paths = story_paths()
    i = state["next"]
    while i < len(paths):
        url = BASE + paths[i]
        i += 1
        st = parse_story(get(url))
        if st and st["de"]:
            break  # category pages have no sentences and are skipped
    else:
        print("No more stories - all done!")
        return
    num = state.get("count", 0) + 1
    title = f"{num:03d} {st['title']} ({st['level']})"
    item = {"title": title, "url": url,
            "date": format_datetime(datetime.now(timezone.utc)),
            "html": story_html(st, url)}
    state["items"] = ([item] + state.get("items", []))[:FEED_SIZE]
    state.update(next=i, count=num)
    write_feed(state["items"])
    STATE.write_text(json.dumps(state, ensure_ascii=False, indent=1))
    print(f"Published: {title}  ({i}/{len(paths)})")


if __name__ == "__main__":
    sys.exit(main())
