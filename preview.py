"""Run `python3 preview.py` for a local overlay on the published Hexo site."""

import re
from base64 import b64decode
from collections import Counter
from hashlib import sha256
from html import escape
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from io import BytesIO
from itertools import groupby
from pathlib import Path
from urllib.parse import parse_qs, unquote, urlencode, urlsplit
from xml.etree import ElementTree


ROOT = Path(__file__).resolve().parent
POSTS = sorted(
    ElementTree.parse(ROOT / "search.xml").getroot(),
    key=lambda post: post.findtext("url")[1:11],
    reverse=True,
)
TAG_COUNTS = Counter(tag.text for post in POSTS for tag in post.findall("tags/tag"))
CATEGORY_COUNTS = Counter(post.findtext("categories/category") for post in POSTS)
CATEGORIES = sorted(CATEGORY_COUNTS)
POST_FILES = {ROOT / unquote(post.findtext("url")).strip("/") / "index.html" for post in POSTS}
EN_INDEX = ROOT / "en/index.html"
HOME_INDEX = ROOT / "index.html"
OLDER_PAGES = set((ROOT / "page").glob("*/index.html"))


def excerpts():
    result = {}
    for path in [HOME_INDEX, *OLDER_PAGES, EN_INDEX]:
        for article in re.findall(r"<article\b.*?</article>", path.read_text(encoding="utf-8"), re.S):
            if 'class="post-button"' not in article:
                continue
            url = re.search(r'<a href="([^"]+)" class="post-title-link"', article)[1]
            excerpt = article.split('itemprop="articleBody">', 1)[1].split("<!--noindex-->", 1)[0]
            result[ROOT / unquote(url).strip("/") / "index.html"] = excerpt.strip()
    return result


EXCERPTS = excerpts()


def entries(posts, *, grouped=False):
    for post in posts:
        url = post.findtext("url")
        date = url[1:11].replace("/", "-")
        label = date[5:] if grouped else date.replace("-", ".")
        yield f"""<li><a href="{escape(url)}">
            <span>{escape(post.findtext("title"))}</span>
            <time datetime="{date}">{label}</time>
        </a></li>"""


def section(title, rows):
    return f'<section><h2>{title}</h2><ul>{"".join(rows)}</ul></section>'


def pagination(html):
    pager = re.search(r'<nav class="pagination">.*?</nav>', html, re.S)
    return pager[0] if pager else ""


def published_years(html):
    # Keep the published page boundaries, order and local publication dates, including ties.
    for group in html.split('<div class="collection-year">')[1:]:
        year = re.search(r'<span class="collection-header">(.*?)</span>\s*</div>', group, re.S)[1]
        rows = []
        for article in re.findall(r"<article\b.*?</article>", group, re.S):
            time = re.search(r"<time .*?</time>", article, re.S)[0]
            link = re.search(r'<a class="post-title-link".*?</a>', article, re.S)[0]
            rows.append(f'<li>{link.removesuffix("</a>")}{time}</a></li>')
        yield section(year, rows)


def filtered_years(posts):
    for year, items in groupby(posts, key=lambda post: post.findtext("url")[1:5]):
        items = list(items)
        heading = f'{year}<span class="collection-year-count">{len(items)}</span>'
        yield section(heading, entries(items, grouped=True))


def collection(path, *, selected="", posts=None):
    html = path.read_text(encoding="utf-8")
    family, *parts = path.relative_to(ROOT).parts[:-1]
    if "page" in parts:
        parts = parts[:parts.index("page")]
    if family == "archives":
        title = "Archive" + (" · " + ".".join(parts) if parts else "")
        label = re.search(r'<span class="collection-header">([^<]+)</span>', html)[1]
        heading = f'<h1>{title}</h1><div class="collection-note">{label}</div>{archive_filters(selected)}'
    else:
        title, kind = re.search(r'<h1 class="collection-header">(.*?)\s*<small>(.*?)</small>', html, re.S).groups()
        counts = CATEGORY_COUNTS if family == "categories" else TAG_COUNTS
        heading = f"""<div class="collection-note">
          <a href="/{family}/#{family}">{kind}</a> · {counts[title]}
        </div><h1>{title}</h1>"""

    years = published_years(html) if posts is None else filtered_years(posts)
    pager = pagination(html) if posts is None else ""
    return page(f"{title} · KikitaMap",
                f'<div class="collection">{heading}{"".join(years)}{pager}</div>')


def category_query(category):
    return "?" + urlencode({"category": category}) if category else ""


def category_links(selected, *, recent=False):
    categories = sorted(CATEGORIES, key=lambda name: name != "Tech Notes") if recent else CATEGORIES
    links = []
    for category in ["", *categories]:
        query = category_query(category)
        href = f"/{query}#recent" if recent else f"/archives/{query}"
        current = ' aria-current="page"' if selected == category else ""
        links.append(f'<a href="{href}"{current}>{escape(category or "All")}</a>')
    return "".join(links)


def home(selected, posts, pager=""):
    essay = "/2022/02/13/theSummerPalace/"
    return f"""
    <article>
      <div>
        <time datetime="2022-02-13">2022.02.13</time>
        <h1><a href="{essay}">the Summer Palace</a></h1>
        <p>比起紫禁城的庄严肃穆<br>颐和园更惬意怡然<br>北京大雪不算寻常<br>皇家园林的雪景大美</p>
        <a class="read" href="{essay}">读全文 ↗</a>
      </div>
      <figure>
        <a href="{essay}"><img src="/images/blogImg/XJL_theSummerPalace_0.jpg"
          width="210" height="373" alt="北京颐和园雪景"></a>
        <figcaption>Beijing</figcaption>
      </figure>
    </article>
    <div class="recent">
      <nav id="recent" aria-label="Recent writing by category">
        {category_links(selected, recent=True)}
      </nav>
      {section("近作", entries(posts))}
      <a class="more" href="/archives/{category_query(selected)}">{escape(selected)} Archive →</a>
      {pager}
    </div>"""


def archive_filters(selected):
    return f"""<nav class="filters" aria-label="Categories">{category_links(selected)}
      <a href="/tags/#tags">Browse by tags ↗</a>
    </nav>"""


def published_fragment(path, css_class):
    # Keep the published NexT links and nesting rather than rebuilding slugs.
    html = path.read_text(encoding="utf-8")
    start = f'<div class="{css_class}">'
    return html.split(start, 1)[1].split("</div>", 1)[0].strip()


def browse(root=ROOT):
    categories = published_fragment(root / "categories/index.html", "category-all")
    cloud = published_fragment(root / "tags/index.html", "tag-cloud-tags")
    links = ElementTree.fromstring(f"<div>{cloud}</div>")
    tags = []
    for link in links.findall("a"):
        name = link.text
        href = escape(link.attrib["href"])
        tags.append(f'<li><a href="{href}"><span>{escape(name)}</span>'
                    f'<small>{TAG_COUNTS[name]}</small></a></li>')
    return f"""
    <div class="browse" lang="en">
      <h1>Categories &amp; Tags</h1>
      <section id="categories">
        <h2>Categories <small>{len(CATEGORIES)}</small></h2>
        {categories}
      </section>
      <section id="tags">
        <h2>Tags <small>{len(tags)}</small></h2>
        <ul>{"".join(tags)}</ul>
      </section>
    </div>"""


def about(path):
    fragment = published_fragment(path, "post-body").replace("<br>", "<br/>")
    body = ElementTree.fromstring(f'<div class="about">{fragment}</div>')
    # NexT normally restores these links and lazy-loaded images with its own scripts.
    for link in body.findall('.//span[@class="exturl"]'):
        href = b64decode(link.attrib["data-url"], validate=True).decode()
        link.tag = "a"
        link.attrib = {"href": href}
        link[:] = []
    qr = "Wechat Official Account - 木工开物" if path.parent.name == "en" else "微信公众号「木工开物」二维码"
    for image in body.findall("img"):
        src = image.attrib.pop("data-src")
        image.set("src", src)
        image.set("alt", "Kikita" if src.endswith("profile.jpg") else qr)
    return '<h1>About</h1>' + ElementTree.tostring(body, encoding="unicode", method="html")


def external_link(match):
    url, attrs, text = match.groups()
    href = escape(b64decode(url, validate=True).decode())
    return f'<a href="{href}"{attrs} target="_blank" rel="noopener external nofollow noreferrer">{text}</a>'


def edition(html):
    brand = html.split('<div class="site-meta">', 1)[1].split("</div>", 1)[0]
    author = re.search(r'<div class="site-author animated".*?</div>\s*</div>', html, re.S)[0]
    menu = html.split('<ul class="main-menu menu">', 1)[1].split("</ul>", 1)[0]
    links = re.findall(r'<a href="/(?:tags|schedule|app)/".*?</a>', menu)
    for url, name in re.findall(r'data-url="([^"]+)" title="([^"]+?) → ', html):
        links.append(f'<a href="{escape(b64decode(url, validate=True).decode())}">{name}</a>')
    stats = html.split('<nav class="site-state">', 1)[1].split("</nav>", 1)[0]
    credits = re.search(r'<div class="footer-inner">.*?</footer>', html, re.S)[0].removesuffix("</footer>")
    return (f'<div class="edition">{brand}</div>',
            f'<aside class="byline">{author}<div class="stats">{stats}</div>{" ".join(links)}{credits}</aside>')


def special_page(path):
    html = path.read_text(encoding="utf-8")
    title = html.split("<title>", 1)[1].split("</title>", 1)[0].strip()
    heading = re.search(r'<h1 class="post-title"[^>]*>(.*?)</h1>', html, re.S)[1].strip()
    if path.parent.name == "schedule":
        content = re.search(r'<div class="event-list">.*?</script>', html, re.S)[0]
    else:
        content = published_fragment(path, "post-body")
        content = re.sub(r"<style>.*?</style>", "", content, flags=re.S).replace("<img data-src=", "<img src=")
        description = re.search(r'<div class="post-description">.*?</div>', html)
        if description:
            content = description[0] + content
    head = html[html.index('<script class="next-config"'):html.index("<title>")]
    comments = re.search(r'<div class="comments".*?</div>', html, re.S)
    if comments:
        content += comments[0] + '<script src="/js/utils.js"></script>'
        content += html[html.index('<script class="next-config" data-name="disqus"'):html.index("</body>")]
    return page(title, f'<div class="special"><h1>{heading}</h1>{content}</div>',
                lang="zh-CN" if path == ROOT / "404.html" else "en", head=head)


def asset_url(name):
    version = sha256((ROOT / name).read_bytes()).hexdigest()[:16]
    return f"/{name}?v={version}"


def reading_page(path):
    html = path.read_text(encoding="utf-8")
    # Keep NexT's canonical metadata, page config and article fragments, not its layout.
    head = html[html.index('<script class="next-config"'):html.index("<title>")]
    title = html.split("<title>", 1)[1].split("</title>", 1)[0]
    articles = re.findall(r"<article\b.*?</article>", html, re.S)
    intro = ""
    if path == EN_INDEX:
        english = True
        intro, extra = edition(html)
    elif path in OLDER_PAGES:
        english = False
        extra = pagination(html)
    else:
        # The published theme marks every post "en", including Chinese posts.
        prose = articles[0].split('itemprop="articleBody">', 1)[1].split("<footer", 1)[0]
        english = not re.search(r"[\u4e00-\u9fff]", re.sub("<[^>]+>", "", prose))
        # The published Read more links have no corresponding fragment in the posts.
        excerpt = EXCERPTS.get(path)
        if excerpt and 'id="more"' not in prose:
            # NexT normalizes some legacy inline spans only on listing pages.
            if excerpt not in prose:
                excerpt = "\n".join(prose.lstrip().split("\n")[:excerpt.count("\n") + 1])
            articles[0] = articles[0].replace(excerpt, excerpt + '<span id="more"></span>', 1)
        toc = re.search(r'<div class="post-toc animated"><ol .*?</div>', html, re.S)
        if toc:
            contents = f'<details><summary>Table of Contents</summary>{toc[0]}</details>'
            articles[0] = articles[0].replace("</header>", "</header>" + contents, 1)
        extra = re.search(r'<div class="comments".*?</div>', html, re.S)[0]

    content = intro + "".join(articles) + extra
    # Only rewrite NexT's generated media and external-link markers, never the prose.
    content = content.replace('<img data-src=', '<img loading="lazy" src=')
    content = re.sub(r'<span class="exturl" data-url="([^"]+)"([^>]*)>(.*?)'
                     r'<i class="fa fa-external-link-alt"></i></span>', external_link, content, flags=re.S)
    if path in POST_FILES and not english:
        content = content.replace('class="post-content" lang="en"', 'class="post-content" lang="zh-CN"')
    gallery = re.search(r'<link [^>]+/fancybox/[^>]+>', html)[0]
    gallery_js = re.search(r'<script src="[^"]+/fancybox/.*?</script>', html)[0]
    disqus = html[html.index('<script class="next-config" data-name="disqus"'):html.index("</body>")]
    scripts = f"""
      <script src="/js/utils.js"></script>
      {gallery_js.replace('<script ', '<script defer ')}
      <script src="{asset_url('journal-reading.js')}"></script>
      {disqus}"""
    if path in POST_FILES:
        scripts += '<script src="/js/third-party/addtoany.js"></script>'
    return page(title, f'<div class="reading">{content}</div>{scripts}',
                lang="en" if english else "zh-CN",
                head=head + gallery + f'<link rel="stylesheet" href="{asset_url("journal-reading.css")}">',
                landing=path == EN_INDEX)


def page(title, content, *, lang="zh-CN", head="", landing=False):
    return f"""<!doctype html>
    <html lang="{lang}"><head>
      <meta charset="utf-8">
      <meta name="viewport" content="width=device-width,initial-scale=1">
      <link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
      <link rel="stylesheet" href="https://fonts.googleapis.com/css2?family=Crimson+Pro:ital,wght@0,400;0,600;1,400&amp;display=swap">
      {head}<title>{title}</title>
      <link rel="stylesheet" href="{asset_url('journal.css')}">
    </head><body>
      <header><a href="/">KikitaMap</a>
        <nav aria-label="Main" lang="en">
          <a href="/">Home</a>
          <a href="/categories/">Categories</a>
          <a href="/archives/">Archive</a>
          <a href="/about/">About</a>
          <a href="/en/"{' aria-current="page"' if landing else ''}>EN</a>
        </nav>
        <button id="open-search" aria-label="搜索文章 / Search" aria-haspopup="dialog">
          <svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor"
               stroke-width="1.6" stroke-linecap="round" aria-hidden="true">
            <circle cx="10" cy="10" r="7"/><path d="M15 15l6 6"/>
          </svg>
        </button>
      </header>
      <dialog id="search" lang="zh-CN" aria-label="搜索文章 / Search">
        <div role="search">
          <input type="search" autofocus aria-label="搜索标题和正文" placeholder="搜索标题和正文">
          <button id="clear-search">清空</button>
          <button id="close-search">关闭</button>
        </div>
        <div role="status"></div>
        <ul></ul>
      </dialog>
      <script src="{asset_url('journal-search.js')}" defer></script>
      <main>{content}</main>
      <footer>© KikitaMap <a href="/schedule/">Schedule</a> <a href="/app/">Apps</a></footer>
    </body></html>""".encode()


class Preview(SimpleHTTPRequestHandler):
    no_store = True

    def end_headers(self):
        if self.no_store:
            self.send_header("Cache-Control", "no-store")
        super().end_headers()

    def send_head(self):
        self.no_store = True
        url = urlsplit(self.path)
        path = Path(self.translate_path(self.path)).resolve()
        if not path.is_relative_to(ROOT) or ".git" in path.parts:
            self.send_error(404)
            return
        status = 200
        index = path / "index.html" if url.path.endswith("/") else path
        route = index.relative_to(ROOT).as_posix()
        if index == EN_INDEX or index in POST_FILES or index in OLDER_PAGES:
            body = reading_page(index)
        elif route in ("about/index.html", "en/about.html"):
            body = page("About · KikitaMap", about(index), lang="en" if route.startswith("en/") else "zh-CN")
        elif route in ("categories/index.html", "tags/index.html", "en/categories/index.html", "en/tags/index.html"):
            title = "Categories" if index.parent.name == "categories" else "Categories &amp; Tags"
            body = page(f"{title} · KikitaMap", browse(index.parent.parent), lang="en")
        elif route in ("schedule/index.html", "en/schedule/index.html", "404.html", "en/404.html", "app/index.html"):
            body = special_page(index)
        elif index == HOME_INDEX or route in ("archives/index.html", "archive"):
            category = parse_qs(url.query).get("category", [""])[0]
            if category and category not in CATEGORIES:
                status = 404
                body = special_page(ROOT / "404.html")
            elif index == HOME_INDEX and not category:
                html = HOME_INDEX.read_text(encoding="utf-8")
                by_url = {post.findtext("url"): post for post in POSTS}
                recent = [by_url[url] for url in re.findall(r'<a href="([^"]+)" class="post-title-link"', html)]
                body = page("KikitaMap", home("", recent, pagination(html)))
            elif route == "archives/index.html" and not category:
                body = collection(index)
            else:
                posts = [post for post in POSTS
                         if not category or post.findtext("categories/category") == category]
                if index == HOME_INDEX:
                    body = page("KikitaMap", home(category, posts[:6]))
                else:
                    body = collection(ROOT / "archives/index.html", selected=category, posts=posts)
        elif (route.startswith(("categories/", "tags/", "archives/"))
              and index.name == "index.html" and index.is_file()):
            body = collection(index)
        elif not path.exists() and (url.path.endswith("/") or path.suffix in ("", ".html")):
            status = 404
            body = special_page(ROOT / ("en/404.html" if route.startswith("en/") else "404.html"))
        else:
            self.no_store = index.suffix in (".html", ".htm") or (
                route.startswith("journal") and index.suffix in (".css", ".js")
            )
            return super().send_head()
        self.send_response(status)
        self.send_header("Content-Type", "text/html; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        return BytesIO(body)

    def list_directory(self, path):
        self.send_error(404)


if __name__ == "__main__":
    from functools import partial

    handler = partial(Preview, directory=str(ROOT))
    ThreadingHTTPServer(("127.0.0.1", 43821), handler).serve_forever()
