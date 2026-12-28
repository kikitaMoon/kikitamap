"""Run `python3 preview.py` for a local overlay on the published Hexo site."""

from base64 import b64decode
from collections import Counter
from html import escape
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from io import BytesIO
from itertools import groupby
from pathlib import Path
from urllib.parse import parse_qs, urlencode, urlsplit
from xml.etree import ElementTree


ROOT = Path(__file__).resolve().parent
POSTS = sorted(
    ElementTree.parse(ROOT / "search.xml").getroot(),
    key=lambda post: post.findtext("url")[1:11],
    reverse=True,
)
CATEGORIES = sorted({post.findtext("categories/category") for post in POSTS})
TAG_COUNTS = Counter(tag.text for post in POSTS for tag in post.findall("tags/tag"))


def entries(posts):
    for post in posts:
        url = post.findtext("url")
        date = url[1:11]
        yield f"""<li><a href="{escape(url)}">
            <span>{escape(post.findtext("title"))}</span>
            <time datetime="{date.replace('/', '-')}">{date.replace('/', '.')}</time>
        </a></li>"""


def section(title, posts):
    return f'<section><h2>{title}</h2><ul>{"".join(entries(posts))}</ul></section>'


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


def home(selected, posts):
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
    <nav id="recent" aria-label="Recent writing by category">
      {category_links(selected, recent=True)}
    </nav>
    {section("近作", posts[:6])}
    <a class="more" href="/archives/{category_query(selected)}">{escape(selected)} Archive →</a>"""


def archive(selected, posts):
    years = groupby(posts, key=lambda post: post.findtext("url")[1:5])
    return f"""
    <h1>Archive</h1>
    <nav class="filters" aria-label="Categories">{category_links(selected)}
      <a href="/tags/#tags">Browse by tags ↗</a>
    </nav>
    {"".join(section(year, items) for year, items in years)}"""


def published_fragment(directory, css_class):
    # Keep the published NexT links and nesting rather than rebuilding slugs.
    html = (ROOT / directory / "index.html").read_text(encoding="utf-8")
    start = f'<div class="{css_class}">'
    return html.split(start, 1)[1].split("</div>", 1)[0].strip()


def browse():
    categories = published_fragment("categories", "category-all")
    cloud = published_fragment("tags", "tag-cloud-tags")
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


def about():
    fragment = published_fragment("about", "post-body").replace("<br>", "<br/>")
    body = ElementTree.fromstring(f'<div class="about">{fragment}</div>')
    # NexT normally restores these links and lazy-loaded images with its own scripts.
    for link in body.findall('.//span[@class="exturl"]'):
        href = b64decode(link.attrib["data-url"], validate=True).decode()
        link.tag = "a"
        link.attrib = {"href": href}
        link[:] = []
    for image in body.findall("img"):
        src = image.attrib.pop("data-src")
        image.set("src", src)
        image.set("alt", "Kikita" if src.endswith("profile.jpg") else "微信公众号「木工开物」二维码")
    return '<h1>About</h1>' + ElementTree.tostring(body, encoding="unicode", method="html")


def page(title, content, *, searchable=False):
    button = """
        <button id="open-search" aria-label="搜索文章 / Search" aria-haspopup="dialog">
          <svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor"
               stroke-width="1.6" stroke-linecap="round" aria-hidden="true">
            <circle cx="10" cy="10" r="7"/><path d="M15 15l6 6"/>
          </svg>
        </button>""" if searchable else ""
    search = """
      <dialog id="search" aria-label="搜索文章 / Search">
        <div role="search">
          <input type="search" autofocus aria-label="搜索标题和正文" placeholder="搜索标题和正文">
          <button id="clear-search">清空</button>
          <button id="close-search">关闭</button>
        </div>
        <div role="status"></div>
        <ul></ul>
      </dialog>
      <script src="/journal-search.js" defer></script>""" if searchable else ""
    return f"""<!doctype html>
    <html lang="zh-CN"><head>
      <meta charset="utf-8">
      <meta name="viewport" content="width=device-width,initial-scale=1">
      <title>{title}</title>
      <link rel="stylesheet" href="/journal.css">
    </head><body>
      <header><a href="/">KikitaMap</a>
        <nav aria-label="Main" lang="en">
          <a href="/">Home</a>
          <a href="/categories/">Categories &amp; Tags</a>
          <a href="/archives/">Archive</a>
          <a href="/about/">About</a>
          <a href="/en/">EN</a>
        </nav>
        {button}
      </header>
      {search}
      <main>{content}</main>
      <footer>© KikitaMap</footer>
    </body></html>""".encode()


class Preview(SimpleHTTPRequestHandler):
    def send_head(self):
        url = urlsplit(self.path)
        path = Path(self.translate_path(self.path)).resolve()
        if not path.is_relative_to(ROOT) or ".git" in path.parts:
            self.send_error(404)
            return
        is_home = url.path in ("/", "/index.html")
        if url.path in ("/about/", "/about/index.html"):
            body = page("About · KikitaMap", about())
        elif url.path in ("/categories/", "/categories/index.html", "/tags/", "/tags/index.html"):
            body = page("Categories &amp; Tags · KikitaMap", browse())
        elif is_home or url.path in ("/archives/", "/archives/index.html", "/archive"):
            category = parse_qs(url.query).get("category", [""])[0]
            if category and category not in CATEGORIES:
                self.send_error(404, "Unknown category")
                return
            posts = [post for post in POSTS
                     if not category or post.findtext("categories/category") == category]
            if is_home:
                body = page("KikitaMap", home(category, posts), searchable=True)
            else:
                body = page("Archive · KikitaMap", archive(category, posts))
        else:
            return super().send_head()
        self.send_response(200)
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
