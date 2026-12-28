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


def home():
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
    {section("近作", POSTS[:6])}
    <a class="more" href="/archives/">Archive →</a>"""


def archive(selected):
    links = []
    for category in ["", *CATEGORIES]:
        query = "?" + urlencode({"category": category}) if category else ""
        current = ' aria-current="page"' if selected == category else ""
        links.append(f'<a href="/archives/{query}"{current}>{escape(category or "All")}</a>')
    posts = (post for post in POSTS
             if not selected or post.findtext("categories/category") == selected)
    years = groupby(posts, key=lambda post: post.findtext("url")[1:5])
    return f"""
    <h1>Archive</h1>
    <nav class="filters" aria-label="Categories">{"".join(links)}
      <a href="/tags/">Browse by tags ↗</a>
    </nav>
    {"".join(section(year, items) for year, items in years)}"""


def page(title, content):
    return f"""<!doctype html>
    <html lang="zh-CN"><head>
      <meta charset="utf-8">
      <meta name="viewport" content="width=device-width,initial-scale=1">
      <title>{title}</title>
      <link rel="stylesheet" href="/journal.css">
    </head><body>
      <header><a href="/">KikitaMap</a>
        <nav aria-label="Main"><a href="/archives/">Archive</a>
          <a href="/about/">About</a><a href="/en/" lang="en">EN</a></nav>
      </header>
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
        if url.path in ("/", "/index.html"):
            body = page("KikitaMap", home())
        elif url.path in ("/archives/", "/archives/index.html", "/archive"):
            category = parse_qs(url.query).get("category", [""])[0]
            if category and category not in CATEGORIES:
                self.send_error(404, "Unknown category")
                return
            body = page("Archive · KikitaMap", archive(category))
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
