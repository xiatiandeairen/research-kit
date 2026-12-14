#!/usr/bin/env python3
"""research-kit's hands: fetch, remember, remind. It never ranks, scores or decides.

  kit.py brief [WORD ...]        what is already known: profile, current verdicts, what is due,
                                 sites that refuse reading, stored facts matching the words
  kit.py read URL ... [--find WORD ...] [--links [N]] [--max N] [--again]
                                 public pages as plain text, many at once (robots.txt obeyed, 24 h
                                 cache). --find: only lines around these words. --max: characters
                                 per page (5000). --links: also list links. --again: skip the cache
                                 and retry sites that refused
  kit.py check FILE              open every link in an answer and show where the numbers beside it
                                 stand on that page, or that they are not there
  kit.py appstore search TERM [--country cn] [--mac] [--limit 15]
  kit.py appstore lookup ID ... [--country cn] [--max 600]
  kit.py appstore reviews ID [--country cn] [--pages 2] [--stars 2]
  kit.py appstore chart NAME [--country cn] [--genre ID] [--limit 15]
                                 App Store facts (country defaults to us); search counts and app
                                 stats are stored as observations by themselves
  kit.py keep --from PLACE --about TEXT [FILE ...]
                                 keep what the user brought back (screenshots, or text on stdin)
  kit.py add  < JSON lines       append observations (facts seen at a source, dated today)
  kit.py find [WORD] [--key K] [--kind K] [--since YYYY-MM-DD] [--json]
  kit.py topic [NAME [--verdict T] [--why T] [--next T] [--check YYYY-MM-DD] [--outcome T]]
                                 the one current verdict per topic, its history, and what happened
  kit.py dir                     print the data directory

The data directory is $RESEARCH_KIT_DATA, else $XDG_DATA_HOME/research-kit
(default ~/.local/share/research-kit). Pages read are cached under $RESEARCH_KIT_CACHE,
else $XDG_CACHE_HOME/research-kit. Empty variables count as unset.

Observations live in <data>/observations/<source>.jsonl, append only, shared by every
research-* skill. A line is {date, key, url, kind, title, value, quote, id, basis}.
The key names the item at its source and is derived from the url, so the same
item always gets the same key: trustmrr:<slug>, appstore:<id>,
appstore-search:<entity>:<country>:<term>, reddit:<post>[/<comment>], hn:<id>,
hn-search:<tags>:<query>,
github:<owner>/<repo>[#<n>], x:<id>, xianyu:<id>, npm:<package>, pypi:<package>,
crates:<crate> (registry, stats and deps.dev urls of one package share its key),
arxiv:<id>, hf:[datasets/|spaces/]<org>/<name>, brew:<formula|cask>/<name>,
vscode:<publisher.extension>, web:<host/path>.
An item without its own link (an App Store review) adds "id": key becomes
<key>:<kind>:<id>. A count without a link gives "source" and "subject" (how it
was counted) instead of "url": key <source>:count:<subject>. Something read off what the
user brought back gives "clip" (the id printed by keep) instead of "url": key clip:<id>.

add reads one JSON object per line: url, kind, value required; title, quote
(at most 280 characters), id optional. kind: revenue, rank, stats, count, review, post,
issue, price, job (a hiring or outsourcing ad) or rule (law, licence, platform terms). basis is worked out, not given: "quote" (the quote
is in the page kit.py read), "page" (the page was read), "clip", or null (kit.py never
saw the page). A quote that is not in the page it read is refused. If any line is wrong
nothing is written and the exit code is 1. Bad usage exits 2.
"""
from __future__ import annotations

import argparse
import datetime
import hashlib
import json
import os
import re
import shutil
import sys
from pathlib import Path
from urllib.parse import parse_qs, unquote, unquote_plus, urlsplit

import fetch

KINDS = ("revenue", "rank", "stats", "count", "review", "post", "issue", "price", "job", "rule")
SOURCES = ("appstore", "trustmrr", "reddit", "hn", "github", "x", "xianyu", "web",
           "npm", "pypi", "crates", "arxiv", "hf", "brew", "vscode", "xiaohongshu", "douyin")
FIELDS = ("date", "key", "url", "kind", "title", "value", "quote", "id", "basis")
INPUT = {"url", "kind", "value", "title", "quote", "id", "source", "subject", "clip"}
QUOTE_MAX = 280
RETRY_DAYS = 30


def data_dir() -> Path:
    if custom := os.environ.get("RESEARCH_KIT_DATA"):
        return Path(custom).expanduser()
    return Path(os.environ.get("XDG_DATA_HOME") or "~/.local/share").expanduser() / "research-kit"


def obs_dir() -> Path:
    return data_dir() / "observations"


def squash(text: str) -> str:
    """Lowercase, whitespace runs become "+": keys never contain spaces."""
    return "+".join(text.split()).lower()


def package_key(system: str, name: str) -> str:
    """One key per package, whichever page or API the url came from."""
    name = unquote(name).strip("/")
    if system == "pypi":
        return "pypi:" + re.sub(r"[-_.]+", "-", name).lower()
    if system in ("crates", "cargo"):
        return "crates:" + name.replace("_", "-").lower()
    return "npm:" + name.lower()


def npm_name(segs: list[str]) -> str:
    return "/".join(segs[:2]) if segs and segs[0].startswith("@") else (segs[0] if segs else "")


def key_from_url(url: str) -> str:
    parts = urlsplit(url.strip())
    host = parts.netloc.lower().split("@")[-1].split(":")[0]
    host = re.sub(r"^(www|m|old|mobile|h5\.m|h5)\.", "", host)
    path = parts.path.rstrip("/")
    query = parse_qs(parts.query)
    segs = [s for s in path.split("/") if s]

    if host == "trustmrr.com" and len(segs) >= 2 and segs[0] == "startup":
        return "trustmrr:" + segs[1].removesuffix(".md").lower()
    if host in ("apps.apple.com", "itunes.apple.com"):
        if segs and segs[-1] == "search" and "term" in query:
            entity = query.get("entity", ["software"])[0].lower()
            country = query.get("country", ["us"])[0].lower()
            return f"appstore-search:{entity}:{country}:{squash(unquote_plus(query['term'][0]))}"
        if m := re.search(r"/id(\d+)", path) or re.search(r"/id=(\d+)", path):
            return "appstore:" + m.group(1)
        if "id" in query and query["id"][0].isdigit():
            return "appstore:" + query["id"][0]
    if host == "reddit.com" and "comments" in segs:
        rest = segs[segs.index("comments") + 1:]
        if rest:
            return "reddit:" + rest[0].lower() + (f"/{rest[2].lower()}" if len(rest) >= 3 else "")
    if host == "redd.it" and segs:
        return "reddit:" + segs[0].lower()
    if host == "hn.algolia.com" and "query" in query:
        tags = query.get("tags", ["all"])[0].lower()
        return f"hn-search:{tags}:{squash(query['query'][0])}"
    if host == "news.ycombinator.com" and "id" in query:
        return "hn:" + query["id"][0]
    if host == "github.com" and len(segs) >= 2:
        repo = f"{segs[0]}/{segs[1]}".lower()
        if len(segs) >= 4 and segs[2] in ("issues", "pull", "discussions"):
            return f"github:{repo}#{segs[3]}"
        return "github:" + repo
    if host in ("x.com", "twitter.com") and segs:
        if len(segs) >= 3 and segs[1] == "status":
            return "x:" + segs[2]
        return "x:@" + segs[0].lower()
    if host in ("goofish.com", "2.taobao.com") and "id" in query:
        return "xianyu:" + query["id"][0]
    if host == "npmjs.com" and len(segs) >= 2 and segs[0] == "package":
        return package_key("npm", npm_name(segs[1:]))
    if host == "api.npmjs.org" and len(segs) >= 4 and segs[0] == "downloads":
        return package_key("npm", npm_name(segs[3:]))
    if host == "registry.npmjs.org" and segs:
        return package_key("npm", npm_name([unquote(s) for s in segs]))
    if host == "pypi.org" and len(segs) >= 2 and segs[0] in ("project", "pypi"):
        return package_key("pypi", segs[1])
    if host == "pypistats.org" and segs:
        rest = segs[2:] if segs[:2] == ["api", "packages"] else segs[1:] if segs[0] == "packages" else []
        if rest:
            return package_key("pypi", rest[0])
    if host == "crates.io" and segs:
        rest = segs[3:] if segs[:3] == ["api", "v1", "crates"] else segs[1:] if segs[0] == "crates" else []
        if rest:
            return package_key("crates", rest[0])
    if host in ("deps.dev", "api.deps.dev"):
        if host == "api.deps.dev" and len(segs) >= 5 and segs[1] == "systems" and segs[3] == "packages":
            system, name = segs[2].lower(), segs[4]
        elif host == "deps.dev" and len(segs) >= 2:
            system, name = segs[0].lower(), segs[1]
        else:
            system = name = ""
        if system in ("npm", "pypi", "cargo"):
            return package_key(system, name)
    if host in ("arxiv.org", "export.arxiv.org") and len(segs) >= 2 and segs[0] in ("abs", "pdf"):
        return "arxiv:" + re.sub(r"v\d+$", "", segs[1].removesuffix(".pdf"))
    if host == "huggingface.co" and len(segs) >= 2:
        rest = segs[1:] if segs[0] == "api" else segs
        kind = rest[0] if rest and rest[0] in ("models", "datasets", "spaces") else None
        if kind:
            rest = rest[1:]
        if len(rest) >= 2:
            return "hf:" + ("" if kind in (None, "models") else kind + "/") + f"{rest[0]}/{rest[1]}".lower()
    if host == "formulae.brew.sh":
        rest = segs[1:] if segs and segs[0] == "api" else segs
        if len(rest) >= 2 and rest[0] in ("formula", "cask"):
            return f"brew:{rest[0]}/" + rest[1].removesuffix(".json").lower()
    if host == "marketplace.visualstudio.com" and "itemName" in query:
        return "vscode:" + query["itemName"][0].lower()
    return "web:" + host + path


def source_of(key: str) -> str:
    head = key.split(":", 1)[0]
    return head.split("-", 1)[0]


def check(n: int, raw: str):
    try:
        rec = json.loads(raw)
    except json.JSONDecodeError as e:
        return None, f"第 {n} 行：不是 JSON（{e.msg}）"
    if not isinstance(rec, dict):
        return None, f"第 {n} 行：应为 JSON 对象"
    if extra := set(rec) - INPUT:
        return None, f"第 {n} 行：不认识的字段 {sorted(extra)}"
    kind = rec.get("kind")
    if kind not in KINDS:
        return None, f"第 {n} 行：kind 应为 {'、'.join(KINDS)} 之一，收到 {kind!r}"
    value = rec.get("value")
    if not isinstance(value, (str, int, float)) or isinstance(value, bool) or str(value).strip() == "":
        return None, f"第 {n} 行：缺 value"
    quote = rec.get("quote")
    if quote is not None and (not isinstance(quote, str) or len(quote) > QUOTE_MAX):
        return None, f"第 {n} 行：quote 最多 {QUOTE_MAX} 字，收到 {len(str(quote))} 字"
    url = (rec.get("url") or "").strip()
    clip = str(rec.get("clip") or "").strip()
    basis = None
    if url:
        key = key_from_url(url)
        if page := fetch.cached(url):
            basis = "page"
            if quote and flat(quote) in flat(page["title"] + page["text"]):
                basis = "quote"
            elif quote and not page.get("file"):
                return None, f"第 {n} 行：这句引文不在读到的原文里，照抄原文或去掉 quote（{url}）"
    elif clip:
        if clip not in {c["id"] for c in rows_of("clips.jsonl")}:
            return None, f"第 {n} 行：没有编号为 {clip} 的材料，先用 keep 存"
        key, basis = f"clip:{clip}", "clip"
    elif kind == "count" and rec.get("source") in SOURCES and str(rec.get("subject") or "").strip():
        key = f"{rec['source']}:count:{squash(str(rec['subject']))}"
    else:
        return None, f"第 {n} 行：缺 url（用户带回的材料填 clip；没有链接的计数要填 source 和 subject，source 为 {'、'.join(SOURCES)} 之一）"
    item = rec.get("id")
    if item is not None and str(item).strip():
        key = f"{key}:{kind}:{str(item).strip()}"
    out = {
        "key": key, "url": url or None, "kind": kind, "title": rec.get("title"),
        "value": value, "quote": quote, "id": str(item).strip() if item is not None and str(item).strip() else None,
        "basis": basis,
    }
    return out, None


def flat(text: str) -> str:
    """For comparing quotes: layout, full-width and curly punctuation differ between copies."""
    text = text.translate(str.maketrans("，。！？：；（）“”‘’「」", ",.!?:;()\"\"''\"\""))
    return re.sub(r"\s+", "", text).lower()


def rows_of(name: str) -> list[dict]:
    path = data_dir() / name
    if not path.is_file():
        return []
    return [json.loads(x) for x in path.read_text(encoding="utf-8").splitlines() if x.strip()]


def append(name: str, row: dict) -> None:
    path = data_dir() / name
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "a", encoding="utf-8") as fh:
        fh.write(json.dumps(row, ensure_ascii=False) + "\n")


def today() -> str:
    return datetime.date.today().isoformat()


def load() -> list[dict]:
    rows = []
    folder = obs_dir()
    if folder.is_dir():
        for path in sorted(folder.glob("*.jsonl")):
            for raw in path.read_text(encoding="utf-8").splitlines():
                if raw.strip():
                    rows.append(json.loads(raw))
    return rows


def store(records: list[dict]) -> list[str]:
    history: dict[str, list[str]] = {}
    for row in load():
        history.setdefault(row["key"], []).append(row["date"])
    report = []
    for rec in records:
        row = {"date": today(), **rec}
        row = {f: row.get(f) for f in FIELDS}
        seen = history.setdefault(row["key"], [])
        report.append(f"{row['key']}  " + (f"第 {len(seen) + 1} 次（上次 {max(seen)}）" if seen else "新增"))
        seen.append(today())
        append(f"observations/{source_of(row['key'])}.jsonl", row)
    return report


def cmd_add() -> int:
    records, errors = [], []
    for n, raw in enumerate(sys.stdin.read().splitlines(), 1):
        if not raw.strip():
            continue
        rec, err = check(n, raw)
        (errors.append(err) if err else records.append(rec))
    if errors:
        print("没有写入任何一行：\n" + "\n".join(errors), file=sys.stderr)
        return 1
    if not records:
        print("标准输入里没有观察", file=sys.stderr)
        return 1
    print("\n".join(store(records)))
    return 0


# ---------- read ----------

def refused() -> dict[str, dict]:
    """Sites that refused reading in the last RETRY_DAYS days and have not answered since."""
    latest: dict[str, dict] = {}
    for row in rows_of("access.jsonl"):
        latest[row["host"]] = row
    since = (datetime.date.today() - datetime.timedelta(days=RETRY_DAYS)).isoformat()
    return {h: r for h, r in latest.items() if not r["ok"] and r["date"] >= since}


def cmd_read(args) -> int:
    # "--find WORD URL": the option swallows the links that follow it, so take them back.
    args.urls += [w for w in args.find or [] if re.match(r"https?://", w)]
    args.find = [w for w in args.find or [] if not re.match(r"https?://", w)]
    if not args.urls:
        print("没有给网址", file=sys.stderr)
        return 2
    known, results, todo = refused(), {}, []
    for url in args.urls:
        row = known.get(urlsplit(url).netloc.lower())
        if row and not args.again and not fetch.cached(url, fetch.PAGE_TTL):
            results[url] = fetch.Blocked(f"{row['reason']}（{row['date']} 试过，没再读；--again 重试）")
        else:
            todo.append(url)
    fetched = dict(fetch.read_many(todo, args.again))
    last = {r["host"]: r["ok"] for r in rows_of("access.jsonl")}
    for url, got in fetched.items():
        host = urlsplit(url).netloc.lower()
        ok = isinstance(got, dict)
        # One refused page on a site that does answer says nothing about the site.
        if (ok and last.get(host) is not True) or (isinstance(got, fetch.Blocked) and got.whole_site and (last.get(host) is None or args.again and not last[host])):
            append("access.jsonl", {"date": today(), "host": host, "ok": ok, "reason": None if ok else str(got)})
            last[host] = ok
    results.update(fetched)
    good = 0
    for url in args.urls:
        got = results[url]
        if not isinstance(got, dict):
            print(f"=== {url}\n读不了：{got}\n")
            continue
        good += 1
        head = [got["title"], f"发布 {got['published']}" if got.get("published") else "没标发布日期", f"读于 {got['read']}", f"全文 {len(got['text'])} 字"]
        print(f"=== {got['url']}\n[{' · '.join(x for x in head if x)}]")
        if got.get("note"):
            print(f"注意：{got['note']}")
        print(excerpt(got["text"], args.find, args.max))
        if args.links:
            print("\n链接：\n" + "\n".join(f"- {label} {link}" for label, link in got["links"][:args.links]))
        print()
    return 0 if good else 1


def excerpt(text: str, words: list[str] | None, limit: int) -> str:
    if words:
        lines = text.split("\n")
        hits = [i for i, x in enumerate(lines) if any(w.lower() in x.lower() for w in words)]
        if not hits:
            return f"（全文里没有：{'、'.join(words)}）"
        keep = sorted({j for i in hits for j in (i - 1, i, i + 1) if 0 <= j < len(lines)})
        text = "\n".join(("…\n" if n and keep[n - 1] != j - 1 else "") + lines[j] for n, j in enumerate(keep))
    return text if len(text) <= limit else text[:limit] + f"\n…（还有 {len(text) - limit} 字，用 --max 或 --find 看）"


# ---------- check ----------

LINK = re.compile(r"\[([^\]]*)\]\((https?://[^)\s]+)\)")
NUMBER = re.compile(r"(\d[\d,]*(?:\.\d+)?)\s*(万|亿|million|billion|[年月日号%]|折)?")
SPELLED = re.compile(r"[一二三四五六七八九]成|[万千百]分之[一二三四五六七八九十]+|[一二两三四五六七八九十百千]{2,}[万亿元倍位家人]")
SCALE = {"万": 10**4, "亿": 10**8, "million": 10**6, "billion": 10**9}


def spellings(digits: str, unit: str | None) -> set[str]:
    """How the same number may be written on the page: 5000 万 = 50000000 = 50 million."""
    plain = digits.replace(",", "")
    out = {plain}
    if unit in SCALE:
        full = round(float(plain) * SCALE[unit])
        out |= {str(full)} | {f"{full / n:.10g}" for n in SCALE.values() if full >= n} | {f"{full / 1000:.10g}"}
    return out


def numbers_beside(line: str, start: int, end: int, label: str) -> list[tuple[str, set[str]]]:
    """Numbers in the link's own words and the rest of its sentence or table cell, up to the neighbouring links.
    Dates and 1-9 are noise. Numbers written in Chinese come back with no spellings: shown, not looked up."""
    spans = [m.span() for m in LINK.finditer(line)]
    left = max([line.rfind(c, 0, start) + 1 for c in "。；;|"] + [e for _, e in spans if e <= start] + [0])
    right = min([i for i in (line.find(c, end) for c in "。；;|") if i >= 0] + [b for b, _ in spans if b >= end] + [len(line)])
    found = []
    for text in (label, line[end:right], line[left:start]):
        found += [(m.group(0).strip(), spellings(m.group(1), m.group(2))) for m in NUMBER.finditer(text)
                  if m.group(2) not in ("年", "月", "日", "号") and float(m.group(1).replace(",", "")) * SCALE.get(m.group(2), 1) >= 10]
        found += [(m.group(0), set()) for m in SPELLED.finditer(text)]
    return found


def cmd_check(args) -> int:
    path = Path(args.file).expanduser()
    if not path.is_file():
        print(f"没有这个文件：{args.file}", file=sys.stderr)
        return 1
    claims: dict[str, list] = {}
    for line in path.read_text(encoding="utf-8").splitlines():
        for m in LINK.finditer(line):
            claims.setdefault(m.group(2), []).extend(numbers_beside(line, m.start(), m.end(), m.group(1)))
    if not claims:
        print("没有链接")
        return 0
    for url, page in fetch.read_many(list(claims)):
        if not isinstance(page, dict):
            print(f"打不开  {url}  {page}")
            continue
        if page.get("note"):
            print(f"正文空  {url}")
            continue
        # Finding the number does not prove the sentence: print its surroundings for the reader to judge.
        text = re.sub(r"(?<=\d),(?=\d)", "", " ".join((page["title"] + "\n" + page["text"]).split()))
        found = {shown: next((m for w in sorted(ways) if (m := re.search(rf"(?<![\d.]){re.escape(w)}(?!\d)", text))), None) for shown, ways in claims[url]}
        unread = {shown for shown, ways in claims[url] if not ways}
        print(("有缺的  " if any(not m for shown, m in found.items() if shown not in unread) else "数字在  " if found else "没数字  ") + url)
        for shown, m in found.items():
            print(f"    {shown}：" + (f"…{text[max(0, m.start() - 45):m.end() + 45]}…" if m else "没核，自己看原文" if shown in unread else "这页没有"))
    return 0


# ---------- App Store ----------

def app_line(a: dict) -> str:
    return f"{a['id']}  {a['name']} | {a['seller']} | {a['price']} | {a['ratings']} 个评分 {a['stars']} 星 | 首发 {a['released']} 更新 {a['updated']} | {a['genre']}"


def cmd_appstore(args) -> int:
    what, words, country = args.what, args.words, args.country
    if what == "search":
        term = " ".join(words)
        url, apps = fetch.app_search(term, country, args.mac)
        year = str(datetime.date.today().year)
        value = f"resultCount {len(apps)} / {year} 年首发 {sum(a['released'].startswith(year) for a in apps)}"
        store([{"key": key_from_url(url), "url": url, "kind": "count", "title": f"{term}（{'Mac' if args.mac else 'iPhone'}，{country}）", "value": value, "basis": "page"}])
        print(f"{value}（搜索会混进不相关的 app，最多 200 个）")
        print("\n".join(app_line(a) for a in apps[:args.limit]))
    elif what == "lookup":
        apps = fetch.app_lookup(words, country)
        store([{"key": f"appstore:{a['id']}", "url": a["url"], "kind": "stats", "title": a["name"], "basis": "page",
                "value": f"{country} · {a['price']} · {a['ratings']} 个评分 {a['stars']} 星 · 首发 {a['released']} · 更新 {a['updated']}"} for a in apps])
        for a in apps:
            print(app_line(a) + "\n" + a["description"][:args.max] + "\n")
        if missing := set(words) - {str(a["id"]) for a in apps}:
            print(f"{country} 区没有：{'、'.join(sorted(missing))}")
    elif what == "reviews":
        rows = fetch.app_reviews(words[0], country, args.pages)
        low = [r for r in rows if r["stars"] <= args.stars]
        print(f"读到最近 {len(rows)} 条，{args.stars} 星及以下 {len(low)} 条")
        for r in low:
            print(f"- {r['date']} {r['stars']} 星 id={r['id']} {r['title']}：{' '.join(r['text'].split())[:400]}")
    else:
        for a in fetch.app_chart(words[0], country, args.genre, args.limit):
            print(f"{a['rank']}. {a['id']} {a['name']} | {a['seller']} | {a['price']} | 首发 {a['released']}")
    return 0


# ---------- what the user brings back ----------

def cmd_keep(args) -> int:
    items = []
    for name in args.files:
        path = Path(name).expanduser()
        if not path.is_file():
            print(f"没有这个文件：{name}（什么都没存）", file=sys.stderr)
            return 1
        items.append((path.read_bytes(), path.suffix.lower() or ".txt", path))
    if not items:
        text = sys.stdin.read().strip()
        if not text:
            print("没有文件，标准输入也是空的", file=sys.stderr)
            return 1
        items.append((text.encode(), ".txt", None))
    have = {c["id"]: c for c in rows_of("clips.jsonl")}
    for body, ext, path in items:
        cid = hashlib.sha1(body).hexdigest()[:8]
        if cid in have:
            print(f"{cid}  已经存过（{have[cid]['date']}，{have[cid]['from']}）  {data_dir() / have[cid]['file']}")
            continue
        row = {"id": cid, "date": today(), "from": args.source, "about": args.about, "file": f"clips/{today()}-{cid}{ext}"}
        target = data_dir() / row["file"]
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(path, target) if path else target.write_bytes(body)
        append("clips.jsonl", row)
        have[cid] = row
        print(f"{cid}  新增  {target}")
    return 0


# ---------- topics: the current verdict ----------

TOPIC_FOLDERS = ("money", "product")


def topics() -> dict[str, list[dict]]:
    found: dict[str, list[dict]] = {}
    for row in rows_of("topics.jsonl"):
        found.setdefault(row["topic"], []).append(row)
    for kind in TOPIC_FOLDERS:
        for path in sorted((data_dir() / kind).glob("*/")):
            if path.name != "scans":
                found.setdefault(path.name, [])
    return found


def current(history: list[dict]) -> dict:
    """Latest value of each field. An outcome answers the check date before it; a later date asks again."""
    now: dict = {}
    for row in history:
        if row.get("verdict"):
            now = {}
        if row.get("outcome"):
            now.pop("check", None)
        now.update({k: v for k, v in row.items() if v})
    return now


def topic_files(name: str) -> list[Path]:
    return [p for kind in TOPIC_FOLDERS for p in sorted((data_dir() / kind / name).glob("*.md"))]


def topic_line(name: str, history: list[dict]) -> str:
    now = current(history)
    if not now:
        newest = max(topic_files(name), key=lambda p: p.name if p.name[:2] == "20" else "", default=None)
        if not newest:
            return f"- {name}：只有旧文件，没记当前判断"
        title = next((x.lstrip("# ").strip() for x in newest.read_text(encoding="utf-8").splitlines() if x.strip()), "")
        return f"- {name}：没记当前判断，旧文件 {newest.relative_to(data_dir())}「{title[:60]}」"
    parts = [f"- {name}（{now['date']}）：{now.get('verdict', '没写判断')}"]
    if now.get("next"):
        parts.append(f"  下一步：{now['next']}")
    if now.get("outcome"):
        parts.append(f"  动手结果：{now['outcome']}")
    if now.get("check"):
        parts.append(f"  {now['check']} 复查" + ("，到期了" if now["check"] <= today() else ""))
    return "\n".join(parts)


def cmd_topic(args) -> int:
    known = topics()
    if not args.name:
        print("\n".join(topic_line(n, h) for n, h in known.items()) or "还没有主题")
        return 0
    if not re.fullmatch(r"\w+(-\w+)*", args.name):
        print("主题名只用文字、数字和短横线，如 uae-chinese 或 阿联酋华人", file=sys.stderr)
        return 2
    if args.check:
        try:
            datetime.date.fromisoformat(args.check)
        except ValueError:
            print("--check 写成 YYYY-MM-DD", file=sys.stderr)
            return 2
    change = {k: getattr(args, k) for k in ("verdict", "why", "next", "check", "outcome") if getattr(args, k)}
    if change:
        append("topics.jsonl", {"date": today(), "topic": args.name, **change})
        known = topics()
    if args.name not in known:
        print(f"没有这个主题。已有：{'、'.join(known) or '无'}", file=sys.stderr)
        return 1
    print(topic_line(args.name, known[args.name]))
    print(f"历史 {len(known[args.name])} 条：" if len(known[args.name]) > 1 else "依据：" + (current(known[args.name]).get("why") or "没写"))
    for row in known[args.name] if len(known[args.name]) > 1 else []:
        print(f"  {row['date']}  " + "；".join(f"{k}: {row[k]}" for k in ("verdict", "why", "next", "check", "outcome") if row.get(k)))
    for path in topic_files(args.name):
        print(f"  文件 {path}")
    if not args.name in {p.parent.name for p in topic_files(args.name)}:
        print(f"  写报告放这里：{data_dir() / 'money' / args.name}/")
    return 0


# ---------- brief ----------

def cmd_brief(args) -> int:
    profile = data_dir() / "profile.md"
    print(f"数据目录：{data_dir()}\n")
    print("## 这个人\n" + (profile.read_text(encoding="utf-8").strip() if profile.is_file() else "还没有 profile.md"))
    known = topics()
    due = [n for n, h in known.items() if (c := current(h)).get("check", "9") <= today()]
    if due:
        print("\n## 到期该问结果的\n" + "\n".join(topic_line(n, known[n]) for n in due))
    rest = [n for n in known if n not in due]
    print("\n## 研究过的主题\n" + ("\n".join(topic_line(n, known[n]) for n in rest) or "没有"))
    if blocked := refused():
        print(f"\n## {RETRY_DAYS} 天内不让读的网站\n" + "\n".join(f"- {h}：{r['reason']}（{r['date']}）" for h, r in blocked.items()))
    notes = data_dir() / "sources.md"
    if notes.is_file():
        print("\n## 取数经验（sources.md）\n" + notes.read_text(encoding="utf-8").strip())
    if args.words:
        rows = [r for r in load() if any(hit(r, w) for w in args.words)]
        print(f"\n## 存过的事实，含 {'、'.join(args.words)}：{len(rows)} 条" + ("，最近 30 条" if len(rows) > 30 else ""))
        show(sorted(rows, key=lambda r: r["date"])[-30:])
    return 0


def hit(row: dict, word: str) -> bool:
    return word.lower() in " ".join(str(row.get(f) or "") for f in ("key", "title", "value", "quote")).lower()


BASIS = {"quote": "引文核对过", "page": "读过原文", "clip": "用户带回"}


def show(rows: list[dict]) -> None:
    last = None
    for r in sorted(rows, key=lambda r: (r["key"], r["date"])):
        if r["key"] != last:
            last = r["key"]
            print(" ".join(x for x in (r["key"], r.get("title") or "", r.get("url") or "") if x))
        quote = f"  「{r['quote']}」" if r.get("quote") else ""
        # Rows from before basis existed say nothing about it; new ones without it were never opened by kit.py.
        basis = f"  （{BASIS.get(r['basis'], '没用 kit 读过原文')}）" if "basis" in r else ""
        print(f"  {r['date']}  {r['kind']}  {r['value']}{quote}{basis}")


def cmd_find(args) -> int:
    rows = []
    for row in load():
        if args.key and row["key"] != args.key:
            continue
        if args.kind and row["kind"] != args.kind:
            continue
        if args.since and row["date"] < args.since:
            continue
        if args.word and not hit(row, args.word):
            continue
        rows.append(row)
    if not rows:
        print("无匹配", file=sys.stderr)
        return 0
    rows.sort(key=lambda r: (r["key"], r["date"]))
    if args.json:
        print("\n".join(json.dumps(r, ensure_ascii=False) for r in rows))
        return 0
    show(rows)
    return 0


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = parser.add_subparsers(dest="cmd", required=True)
    sub.add_parser("dir", help="print the data directory")
    brief = sub.add_parser("brief", help="what is already known")
    brief.add_argument("words", nargs="*", help="also list stored facts matching any of these")
    read = sub.add_parser("read", help="public pages as plain text")
    read.add_argument("urls", nargs="*")
    read.add_argument("--find", nargs="+", metavar="WORD", help="only the lines around these words")
    read.add_argument("--links", nargs="?", const=60, type=int, default=0, metavar="N", help="also list up to N links (60)")
    read.add_argument("--max", type=int, default=5000, help="characters per page (5000)")
    read.add_argument("--again", action="store_true", help="skip the cache, retry sites that refused")
    check_ = sub.add_parser("check", help="do the links in an answer show the numbers beside them")
    check_.add_argument("file")
    store_ = sub.add_parser("appstore", help="App Store facts")
    store_.add_argument("what", choices=("search", "lookup", "reviews", "chart"))
    store_.add_argument("words", nargs="+", help="search words, app ids, or a chart name such as toppaidapplications")
    store_.add_argument("--country", default="us")
    store_.add_argument("--mac", action="store_true", help="search Mac apps")
    store_.add_argument("--limit", type=int, default=15)
    store_.add_argument("--genre", help="chart: genre id")
    store_.add_argument("--pages", type=int, default=2, help="reviews: pages of 50, at most 10")
    store_.add_argument("--stars", type=int, default=2, help="reviews: show this many stars or fewer")
    store_.add_argument("--max", type=int, default=600, help="lookup: characters of description")
    keep = sub.add_parser("keep", help="keep screenshots or text the user brought back")
    keep.add_argument("files", nargs="*", help="image or text files; none: text on stdin")
    keep.add_argument("--from", dest="source", required=True, help="which app or site, e.g. 小红书")
    keep.add_argument("--about", required=True, help="the search words used, or what it shows")
    topic = sub.add_parser("topic", help="current verdict per topic")
    topic.add_argument("name", nargs="?")
    for flag, text in (("verdict", "replaces the current verdict"), ("why", "what it rests on"), ("next", "the next action"),
                       ("check", "YYYY-MM-DD to ask how it went"), ("outcome", "what really happened")):
        topic.add_argument(f"--{flag}", help=text)
    sub.add_parser("add", help="append observations: one JSON object per line on stdin")
    find = sub.add_parser("find", help="search observations")
    find.add_argument("word", nargs="?", help="matches key, title, value, quote (case-insensitive)")
    find.add_argument("--key", help="exact key")
    find.add_argument("--kind", choices=KINDS)
    find.add_argument("--since", help="YYYY-MM-DD, inclusive")
    find.add_argument("--json", action="store_true", help="raw lines instead of grouped text")
    args = parser.parse_args()
    if args.cmd == "dir":
        print(data_dir())
        return 0
    run = {"add": lambda a: cmd_add(), "find": cmd_find, "brief": cmd_brief, "read": cmd_read, "check": cmd_check,
           "appstore": cmd_appstore, "keep": cmd_keep, "topic": cmd_topic}[args.cmd]
    try:
        return run(args)
    except (fetch.Blocked, fetch.Failed) as e:
        print(f"没拿到：{e}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
