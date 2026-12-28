"""Run `python3 preview.py` for a local overlay on the published Hexo site."""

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
      <a href="/tags/">Browse by tags ↗</a>
    </nav>
    {"".join(section(year, items) for year, items in years)}"""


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
          <a href="/#recent">Categories</a>
          <a href="/tags/">Tags</a>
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
        if not is_home and url.path not in ("/archives/", "/archives/index.html", "/archive"):
            return super().send_head()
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
