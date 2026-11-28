#!/usr/bin/env python3
"""Genera un RSS en español con noticias públicas de FC Barcelona."""
import html
import re
import time
import xml.etree.ElementTree as ET
from datetime import datetime, timezone
from email.utils import format_datetime
from urllib.parse import urlparse
from urllib.request import Request, urlopen

SITEMAP_URL = "https://www.fcbarcelona.es/es/sitemap/articles/detailed.xml"
BASE = "https://www.fcbarcelona.es"
OUT = "public/feed.xml"
MAX_ITEMS = 80
UA = "Mozilla/5.0 (compatible; BarcaRSS/1.0; +https://github.com/ismaelgomezprado-dev/barca-rss)"

def fetch(url):
    req = Request(url, headers={"User-Agent": UA})
    with urlopen(req, timeout=25) as response:
        return response.read()

def local_name(tag):
    return tag.rsplit("}", 1)[-1]

def text_of(root, name):
    for el in root.iter():
        if local_name(el.tag).lower() == name.lower() and el.text:
            return el.text.strip()
    return ""

def get_sitemap_urls(url):
    root = ET.fromstring(fetch(url))
    urls = []
    for node in root:
        kind = local_name(node.tag)
        loc = text_of(node, "loc")
        if kind == "sitemap" and loc:
            try:
                urls.extend(get_sitemap_urls(loc))
            except Exception as exc:
                print(f"No se pudo leer sitemap {loc}: {exc}")
        elif kind == "url" and loc:
            urls.append(loc)
    return urls

def meta_value(source, key):
    patterns = [
        rf'<meta[^>]+(?:property|name)=["\']{re.escape(key)}["\'][^>]+content=["\']([^"\']*)["\']',
        rf'<meta[^>]+content=["\']([^"\']*)["\'][^>]+(?:property|name)=["\']{re.escape(key)}["\']',
    ]
    for pattern in patterns:
        match = re.search(pattern, source, re.I)
        if match:
            return html.unescape(match.group(1)).strip()
    return ""

def classify(url, title):
    s = (url + " " + title).lower()
    if any(x in s for x in ("femen", "femeni", "women")):
        return "Fútbol femenino"
    if any(x in s for x in ("basket", "bàsquet", "baloncesto")):
        return "Baloncesto"
    if any(x in s for x in ("handbol", "balonmano")):
        return "Balonmano"
    if any(x in s for x in ("futsal", "fútbol sala")):
        return "Fútbol sala"
    if any(x in s for x in ("hoquei", "hockey")):
        return "Hockey"
    if any(x in s for x in ("masia", "academy", "cantera")):
        return "La Masia"
    if any(x in s for x in ("primer equipo", "first team")):
        return "Fútbol masculino"
    return "FC Barcelona"

def rss_escape(value):
    return html.escape(value or "", quote=True)

def main():
    urls = get_sitemap_urls(SITEMAP_URL)
    urls = [u for u in urls if urlparse(u).netloc.endswith("fcbarcelona.es") and "/es/" in u]
    urls = list(dict.fromkeys(urls))[-MAX_ITEMS:]
    items = []
    for i, url in enumerate(reversed(urls)):
        try:
            page = fetch(url).decode("utf-8", "replace")
            title = meta_value(page, "og:title") or meta_value(page, "twitter:title")
            description = meta_value(page, "og:description") or meta_value(page, "description")
            image = meta_value(page, "og:image")
            if not title:
                match = re.search(r"<title[^>]*>(.*?)</title>", page, re.I | re.S)
                title = html.unescape(re.sub(r"\s+", " ", match.group(1))).strip() if match else url
            published = meta_value(page, "article:published_time")
            try:
                dt = datetime.fromisoformat(published.replace("Z", "+00:00"))
                if dt.tzinfo is None:
                    dt = dt.replace(tzinfo=timezone.utc)
            except Exception:
                dt = datetime.now(timezone.utc)
            items.append((url, title, description, image, dt, classify(url, title)))
            print(f"OK {title[:90]}")
        except Exception as exc:
            print(f"Error en {url}: {exc}")
        time.sleep(0.25)

    now = format_datetime(datetime.now(timezone.utc), usegmt=True)
    chunks = [
        '<?xml version="1.0" encoding="UTF-8"?>',
        '<rss version="2.0" xmlns:atom="http://www.w3.org/2005/Atom" xmlns:media="http://search.yahoo.com/mrss/">',
        '<channel>',
        '<title>Barça – Noticias oficiales</title>',
        '<link>https://www.fcbarcelona.es/es/</link>',
        '<description>Noticias publicadas en la web oficial del FC Barcelona. Feed independiente generado automáticamente.</description>',
        '<language>es</language>',
        f'<lastBuildDate>{now}</lastBuildDate>',
        f'<atom:link href="https://ismaelgomezprado-dev.github.io/barca-rss/feed.xml" rel="self" type="application/rss+xml"/>',
    ]
    seen = set()
    for url, title, description, image, dt, category in items:
        if url in seen:
            continue
        seen.add(url)
        chunks.extend([
            '<item>',
            f'<title>{rss_escape(title)}</title>',
            f'<link>{rss_escape(url)}</link>',
            f'<guid isPermaLink="true">{rss_escape(url)}</guid>',
            f'<description>{rss_escape(description)}</description>',
            f'<pubDate>{format_datetime(dt)}</pubDate>',
            f'<category>{rss_escape(category)}</category>',
        ])
        if image:
            chunks.append(f'<enclosure url="{rss_escape(image)}" type="image/jpeg"/>')
            chunks.append(f'<media:content url="{rss_escape(image)}" medium="image"/>')
        chunks.append('</item>')
    chunks.extend(['</channel>', '</rss>'])
    from pathlib import Path
    Path(OUT).parent.mkdir(parents=True, exist_ok=True)
    Path(OUT).write_text("\n".join(chunks), encoding="utf-8")
    print(f"RSS creado: {OUT} ({len(seen)} artículos)")

if __name__ == "__main__":
    main()
