"""Getting public pages and App Store data for kit.py. Facts in, facts out: no scoring, no advice.

Hard limits: robots.txt is obeyed, nothing logs in, a page that answers with a
check (captcha, login wall, 403) is reported and left alone.
"""
from __future__ import annotations

import concurrent.futures
import datetime
import gzip
import hashlib
import http.client
import json
import os
import re
import shutil
import subprocess
import time
import urllib.error
import urllib.request
import zlib
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import quote, urlencode, urljoin, urlsplit, urlunsplit

UA = "Mozilla/5.0 (compatible; research-kit/1.0)"
# Besides "*", a site may name the assistants that fetch for a user: their rules count too.
AGENTS = ("research-kit", "claude-user", "chatgpt-user")
MAX_BYTES = 8_000_000
PAGE_TTL = 24 * 3600
CHECK_PAGE = re.compile(
    r"just a moment\.\.\.|cf-chl|verify you are (?:a )?human|are you a robot|正在进行安全检测|安全验证|请完成验证|滑动验证|"
    r"访问过于频繁|频繁访问|enable javascript and cookies to continue|unusual traffic", re.I)


class Blocked(Exception):
    """The site does not want this read. whole_site: not just this path, so it is remembered for a while."""

    def __init__(self, reason: str, whole_site: bool = True):
        super().__init__(reason)
        self.whole_site = whole_site


class Failed(Exception):
    """This address did not work this time (404, timeout): says nothing about the site."""


class Silent(Failed):
    """The server is slow or says to slow down: leave its other pages for a later call."""


def cache_dir() -> Path:
    if custom := os.environ.get("RESEARCH_KIT_CACHE"):
        return Path(custom).expanduser()
    return Path(os.environ.get("XDG_CACHE_HOME") or "~/.cache").expanduser() / "research-kit"


# ---------- http ----------

class _NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *args, **kwargs):
        return None


_opener = urllib.request.build_opener(_NoRedirect)


def ascii_url(url: str) -> str:
    p = urlsplit(url.strip())
    if p.scheme not in ("http", "https") or not p.hostname:
        raise Failed("不是 http(s) 链接")
    host = p.hostname.encode("idna").decode() + (f":{p.port}" if p.port else "")
    return urlunsplit((p.scheme, host, quote(p.path, safe="/%:@!$&'()*+,;=~-._"), quote(p.query, safe="/%:@!$&'()*+,;=~-._?[]"), ""))


def http_get(url: str, timeout: int = 10):
    """One request, no redirect following. Returns (status, headers, body)."""
    req = urllib.request.Request(url, headers={
        "User-Agent": UA, "Accept": "*/*", "Accept-Language": "zh-CN,zh;q=0.9,en;q=0.8", "Accept-Encoding": "gzip, deflate"})
    try:
        with _opener.open(req, timeout=timeout) as r:
            status, headers, body = r.status, r.headers, r.read(MAX_BYTES)
    except urllib.error.HTTPError as e:
        status, headers, body = e.code, e.headers, e.read(MAX_BYTES)
    except (urllib.error.URLError, http.client.HTTPException, OSError) as e:
        reason = getattr(e, "reason", None) or e
        if isinstance(reason, TimeoutError) or "timed out" in str(reason):
            raise Silent(f"{timeout} 秒没回应")
        raise Failed(f"连不上（{reason or type(e).__name__}）")
    enc = (headers.get("Content-Encoding") or "").lower()
    try:
        if enc == "gzip":
            body = gzip.decompress(body)
        elif enc == "deflate":
            try:
                body = zlib.decompress(body)
            except zlib.error:
                body = zlib.decompress(body, -zlib.MAX_WBITS)
    except (OSError, EOFError, zlib.error):
        raise Failed("内容解压失败")
    return status, headers, body


# ---------- robots.txt ----------

def parse_robots(text: str) -> dict[str, list[tuple[bool, str]]]:
    groups: dict[str, list[tuple[bool, str]]] = {}
    names: list[str] = []
    in_rules = False
    for raw in text.splitlines():
        line = raw.split("#", 1)[0].strip()
        if ":" not in line:
            continue
        field, value = (x.strip() for x in line.split(":", 1))
        field = field.lower()
        if field == "user-agent":
            if in_rules:
                names, in_rules = [], False
            names.append(value.lower())
            groups.setdefault(value.lower(), [])
        elif field in ("allow", "disallow"):
            in_rules = True
            if value:
                for name in names:
                    groups[name].append((field == "allow", value))
    return groups


def _rule_hit(pattern: str, path: str) -> bool:
    end = pattern.endswith("$")
    body = ".*".join(re.escape(x) for x in pattern.rstrip("$").split("*"))
    return re.match(body + ("$" if end else ""), path) is not None


def robots_allows(groups: dict, path: str) -> bool:
    """Longest matching rule wins, allow wins a tie. Any named assistant that is refused counts as refused."""
    named = [groups[a] for a in AGENTS if a in groups]
    for rules in named or [groups.get("*", [])]:
        best = max(((len(p), ok) for ok, p in rules if _rule_hit(p, path)), default=(0, True))
        if not best[1]:
            return False
    return True


_robots: dict[str, dict | None] = {}


def check_robots(url: str) -> None:
    p = urlsplit(url)
    root = f"{p.scheme}://{p.netloc}"
    if root not in _robots:
        target, groups = root + "/robots.txt", {}
        for _ in range(4):
            status, headers, body = http_get(target)
            if status in (301, 302, 303, 307, 308) and headers.get("Location"):
                target = ascii_url(urljoin(target, headers["Location"]))
                continue
            if status >= 500:
                groups = None
            elif status == 200:
                groups = parse_robots(body.decode("utf-8", "replace"))
            break
        _robots[root] = groups
    groups = _robots[root]
    if groups is None:
        raise Failed("robots.txt 暂时读不到（服务器出错），按规矩先不读")
    if not robots_allows(groups, (p.path or "/") + (f"?{p.query}" if p.query else "")):
        raise Blocked("robots.txt 不许程序读", whole_site=not robots_allows(groups, "/"))


# ---------- page to text ----------

class _Text(HTMLParser):
    SKIP = {"script", "style", "noscript", "svg", "template", "iframe", "head"}
    BLOCK = {"p", "div", "li", "br", "tr", "h1", "h2", "h3", "h4", "h5", "h6", "section", "article", "table", "ul", "ol",
             "dt", "dd", "header", "footer", "nav", "aside", "blockquote", "pre", "figure", "main", "form", "option"}
    VOID = {"br", "img", "hr", "input", "meta", "link", "source", "wbr"}

    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.out, self.skip, self.title, self.in_title = [], 0, "", False
        self.meta, self.ld, self.in_ld, self.links, self.href = {}, [], False, [], None

    def handle_starttag(self, tag, attrs):
        a = {k: v or "" for k, v in attrs}
        if tag == "title" and not self.title:
            self.in_title = True
        if tag == "meta":
            self.meta.setdefault((a.get("property") or a.get("name") or a.get("itemprop") or "").lower(), a.get("content", ""))
        if tag == "script" and "ld+json" in a.get("type", ""):
            self.in_ld = True
        if tag == "time" and a.get("datetime"):
            self.meta.setdefault("time", a["datetime"])
        if tag == "body":
            self.skip = 0
        if tag in self.SKIP:
            self.skip += 1
        if tag in self.BLOCK:
            self.out.append("\n" + ("# " if tag in ("h1", "h2", "h3") and not self.skip else ""))
        if tag in ("td", "th"):
            self.out.append(" | ")
        if tag == "a" and not self.skip:
            self.href = [a.get("href", ""), ""]

    def handle_endtag(self, tag):
        if tag == "title":
            self.in_title = False
        if tag == "script":
            self.in_ld = False
        if tag in self.SKIP:
            self.skip = max(0, self.skip - 1)
        if tag in self.BLOCK:
            self.out.append("\n")
        if tag == "a" and self.href:
            self.links.append(tuple(self.href))
            self.href = None

    def handle_data(self, data):
        if self.in_title:
            self.title += data
        elif self.in_ld:
            self.ld.append(data)
        elif not self.skip:
            self.out.append(data)
            if self.href:
                self.href[1] += data


def tidy(text: str) -> str:
    lines = (re.sub(r"[ \t\r\f\v ​]+", " ", x).strip() for x in text.split("\n"))
    return "\n".join(x for x in lines if x and x not in ("|", "#"))


def decode(body: bytes, headers) -> str:
    m = re.search(r"charset=[\"']?([\w-]+)", headers.get("Content-Type") or "", re.I) \
        or re.search(rb"charset=[\"']?([\w-]+)", body[:3000], re.I)
    name = (m.group(1) if m else "utf-8")
    name = (name.decode() if isinstance(name, bytes) else name).lower()
    for enc in ({"gb2312": "gb18030", "gbk": "gb18030"}.get(name, name), "utf-8", "gb18030"):
        try:
            return body.decode(enc)
        except (LookupError, UnicodeDecodeError):
            continue
    return body.decode("utf-8", "replace")


def published(meta: dict, ld: str) -> str | None:
    for k in ("article:published_time", "og:published_time", "publishdate", "pubdate", "datepublished", "date", "time"):
        if m := re.search(r"\d{4}-\d{2}-\d{2}", meta.get(k, "")):
            return m.group(0)
    m = re.search(r'"(?:datePublished|uploadDate)"\s*:\s*"(\d{4}-\d{2}-\d{2})', ld)
    return m.group(1) if m else None


def to_page(url: str, headers, body: bytes) -> dict:
    kind = (headers.get("Content-Type") or "").split(";")[0].strip().lower()
    page = {"url": url, "title": "", "published": None, "links": [], "file": None}
    if body[:5] == b"%PDF-" or kind.startswith(("image/", "video/", "audio/")) or kind in ("application/zip", "application/octet-stream"):
        folder = cache_dir() / "files"
        folder.mkdir(parents=True, exist_ok=True)
        ext = "pdf" if body[:5] == b"%PDF-" else (kind.split("/")[-1] or "bin")[:8]
        path = folder / f"{hashlib.sha1(url.encode()).hexdigest()[:12]}.{ext}"
        path.write_bytes(body)
        if ext == "pdf" and (tool := shutil.which("pdftotext")):
            out = subprocess.run([tool, "-layout", str(path), "-"], capture_output=True, timeout=60)
            if text := tidy(out.stdout.decode("utf-8", "replace")):
                return page | {"title": "PDF", "text": text}
        return page | {"text": f"（不是网页，原件已存到 {path}）", "file": str(path)}
    text = decode(body, headers)
    if "json" in kind or (text[:1] in "{[" and _is_json(text)):
        return page | {"text": json.dumps(json.loads(text), ensure_ascii=False, indent=1) if _is_json(text) else text}
    if "html" not in kind and "<html" not in text[:2000].lower() and "<body" not in text[:5000].lower():
        return page | {"text": text.strip()}
    p = _Text()
    p.feed(text)
    p.close()
    ld = " ".join(p.ld)
    plain = tidy("".join(p.out))
    links, seen = [], set()
    for href, label in p.links:
        full = urljoin(url, href.strip())
        label = " ".join(label.split())
        if full.startswith("http") and label and full not in seen:
            seen.add(full)
            links.append([label[:80], full])
    note = ""
    if len(plain) < 200:
        note = "正文几乎是空的：这页多半要在浏览器里跑脚本才出内容，换入口或用别的读网页工具"
        body_ld = re.findall(r'"articleBody"\s*:\s*"((?:[^"\\]|\\.)*)"', ld)
        plain = "\n".join(x for x in [plain, p.meta.get("description") or p.meta.get("og:description", ""), *body_ld] if x)
    return page | {"title": " ".join(p.title.split()), "published": published(p.meta, ld), "text": plain, "links": links, "note": note}


def _is_json(text: str) -> bool:
    try:
        json.loads(text)
        return True
    except ValueError:
        return False


# ---------- read ----------

def _page_file(url: str) -> Path:
    return cache_dir() / "pages" / (hashlib.sha1(url.encode()).hexdigest() + ".json")


def cached(url: str, ttl: float | None = None) -> dict | None:
    """The page as it was read, if it was. ttl None: any age (used to check quotes)."""
    try:
        path = _page_file(ascii_url(url))
        if ttl is not None and time.time() - path.stat().st_mtime > ttl:
            return None
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError, Failed):
        return None


def read_page(url: str, fresh: bool = False) -> dict:
    """Fetch one page, or the copy read in the last 24 hours. Raises Blocked or Failed."""
    start = ascii_url(url)
    if not fresh and (hit := cached(start, PAGE_TTL)):
        return hit | {"from_cache": True}
    target = start
    for _ in range(6):
        check_robots(target)
        status, headers, body = http_get(target)
        if status in (301, 302, 303, 307, 308) and headers.get("Location"):
            target = ascii_url(urljoin(target, headers["Location"]))
            continue
        break
    else:
        raise Failed("跳转次数太多")
    if status in (401, 403, 407, 451):
        raise Blocked(f"HTTP {status}")
    if status == 429:
        raise Silent("网站说请求太多（HTTP 429），隔几分钟再试")
    if status >= 400:
        raise Failed(f"HTTP {status}")
    if re.search(r"/(login|signin|sign_in|passport)\b", urlsplit(target).path) and target != start:
        raise Blocked("跳到了登录页")
    page = to_page(target, headers, body)
    if len(page["text"]) < 1500 and CHECK_PAGE.search(page["title"] + "\n" + page["text"]):
        raise Blocked("返回的是检查页（验证码、安全检测或访问太频繁）")
    page["read"] = datetime.datetime.now().isoformat(timespec="minutes")
    for u in {start, target}:
        path = _page_file(u)
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(page, ensure_ascii=False), encoding="utf-8")
    return page


def read_many(urls: list[str], fresh: bool = False) -> list[tuple[str, dict | Exception]]:
    """Different sites in parallel, one site at a time with a pause. Results keep the order given."""
    by_host: dict[str, list[str]] = {}
    for u in dict.fromkeys(urls):
        by_host.setdefault(urlsplit(u).netloc.lower(), []).append(u)
    done: dict[str, dict | Exception] = {}

    def work(group):
        for i, u in enumerate(group):
            before = done[group[i - 1]] if i else None
            if isinstance(before, Silent):
                done[u] = Silent("同一个网站刚才没回应或说请求太多，这次没再读")
                continue
            if i and not isinstance(before, Blocked):
                time.sleep(float(os.environ.get("RESEARCH_KIT_PAUSE", "1")))
            try:
                done[u] = read_page(u, fresh)
            except (Blocked, Failed) as e:
                done[u] = e
            except Exception as e:  # one broken page must not lose the others
                done[u] = Failed(f"读取出错（{type(e).__name__}: {e}）")

    with concurrent.futures.ThreadPoolExecutor(max_workers=8) as pool:
        list(pool.map(work, by_host.values()))
    return [(u, done[u]) for u in urls]


# ---------- App Store ----------

def itunes(path: str) -> dict:
    """Apple's open lookup endpoints allow about 20 calls a minute: keep 3 s apart, across processes too."""
    gap = float(os.environ.get("RESEARCH_KIT_ITUNES_GAP", "3"))
    base = os.environ.get("RESEARCH_KIT_ITUNES", "https://itunes.apple.com")
    stamp = cache_dir() / "itunes.last"
    stamp.parent.mkdir(parents=True, exist_ok=True)
    for attempt in range(3):
        if stamp.exists():
            time.sleep(max(0.0, min(gap, gap - (time.time() - stamp.stat().st_mtime))))
        stamp.touch()
        status, _, body = http_get(base + path, timeout=40)
        if status == 200:
            try:
                return json.loads(body.decode("utf-8", "replace"))
            except ValueError:
                raise Failed("App Store 返回的不是 JSON")
        if status not in (403, 429, 503):
            raise Failed(f"App Store 返回 HTTP {status}")
        if attempt < 2:
            time.sleep(gap * 7)
    raise Failed("App Store 说请求太多，隔几分钟再试")


def app_row(a: dict) -> dict:
    return {
        "id": a.get("trackId"), "name": a.get("trackName"), "seller": a.get("sellerName"),
        "price": a.get("formattedPrice") or str(a.get("price", "")), "ratings": a.get("userRatingCount", 0),
        "stars": round(a.get("averageUserRating") or 0, 2), "released": (a.get("releaseDate") or "")[:10],
        "updated": (a.get("currentVersionReleaseDate") or "")[:10], "genre": a.get("primaryGenreName"),
        "url": f"https://apps.apple.com/app/id{a.get('trackId')}", "description": a.get("description") or "",
    }


def app_search(term: str, country: str, mac: bool) -> tuple[str, list[dict]]:
    query = urlencode({"term": term, "entity": "macSoftware" if mac else "software", "country": country, "limit": 200})
    data = itunes("/search?" + query)
    return "https://itunes.apple.com/search?" + query, [app_row(a) for a in data.get("results", [])]


def app_lookup(ids: list[str], country: str) -> list[dict]:
    data = itunes("/lookup?" + urlencode({"id": ",".join(ids), "country": country}))
    return [app_row(a) for a in data.get("results", []) if a.get("trackId")]


def app_chart(name: str, country: str, genre: str | None, limit: int) -> list[dict]:
    path = f"/{country}/rss/{name}" + (f"/genre={genre}" if genre else "") + f"/limit={limit}/json"
    entries = (itunes(path).get("feed") or {}).get("entry") or []
    entries = entries if isinstance(entries, list) else [entries]
    return [{"rank": i, "id": e["id"]["attributes"]["im:id"], "name": e["im:name"]["label"],
             "seller": e["im:artist"]["label"], "price": e["im:price"]["label"],
             "released": e.get("im:releaseDate", {}).get("label", "")[:10]} for i, e in enumerate(entries, 1)]


def app_reviews(app: str, country: str, pages: int) -> list[dict]:
    rows = []
    for n in range(1, pages + 1):
        entries = (itunes(f"/{country}/rss/customerreviews/page={n}/id={app}/sortby=mostrecent/json").get("feed") or {}).get("entry") or []
        entries = entries if isinstance(entries, list) else [entries]
        got = [{"id": e["id"]["label"], "stars": int(e["im:rating"]["label"]), "title": e["title"]["label"],
                "text": e["content"]["label"], "date": e.get("updated", {}).get("label", "")[:10]} for e in entries if "im:rating" in e]
        rows += got
        if len(got) < 50:
            break
    return rows
