#!/usr/bin/env python3
"""research-kit's shared tool: where the data lives, and the shared observation log.

  kit.py dir                     print the data directory
  kit.py add  < JSON lines       append observations (facts seen at a source, dated today)
  kit.py find [WORD] [--key K] [--kind K] [--since YYYY-MM-DD] [--json]

The data directory is $RESEARCH_KIT_DATA, else $XDG_DATA_HOME/research-kit
(default ~/.local/share/research-kit). Empty variables count as unset.

Observations live in <data>/observations/<source>.jsonl, append only. Every
research-* skill writes facts there and reads them back; judgments stay in each
skill's own folder. A line is {date, key, url, kind, title, value, quote, id}.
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
was counted) instead of "url": key <source>:count:<subject>.

add reads one JSON object per line: url, kind, value required; title, quote
(at most 280 characters), id optional. If any line is wrong nothing is written
and the exit code is 1. Bad usage exits 2.
"""
import argparse
import datetime
import json
import os
import re
import sys
from pathlib import Path
from urllib.parse import parse_qs, unquote, unquote_plus, urlsplit

KINDS = ("revenue", "rank", "stats", "count", "review", "post", "issue", "price")
SOURCES = ("appstore", "trustmrr", "reddit", "hn", "github", "x", "xianyu", "web",
           "npm", "pypi", "crates", "arxiv", "hf", "brew", "vscode")
FIELDS = ("date", "key", "url", "kind", "title", "value", "quote", "id")
INPUT = {"url", "kind", "value", "title", "quote", "id", "source", "subject"}
QUOTE_MAX = 280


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
    if url:
        key = key_from_url(url)
    elif kind == "count" and rec.get("source") in SOURCES and str(rec.get("subject") or "").strip():
        key = f"{rec['source']}:count:{squash(str(rec['subject']))}"
    else:
        return None, f"第 {n} 行：缺 url（没有链接的计数要填 source 和 subject，source 为 {'、'.join(SOURCES)} 之一）"
    item = rec.get("id")
    if item is not None and str(item).strip():
        key = f"{key}:{kind}:{str(item).strip()}"
    out = {
        "key": key, "url": url or None, "kind": kind, "title": rec.get("title"),
        "value": value, "quote": quote, "id": str(item).strip() if item is not None and str(item).strip() else None,
    }
    return out, None


def load() -> list[dict]:
    rows = []
    folder = obs_dir()
    if folder.is_dir():
        for path in sorted(folder.glob("*.jsonl")):
            for raw in path.read_text(encoding="utf-8").splitlines():
                if raw.strip():
                    rows.append(json.loads(raw))
    return rows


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
    today = datetime.date.today().isoformat()
    history: dict[str, list[str]] = {}
    for row in load():
        history.setdefault(row["key"], []).append(row["date"])
    folder = obs_dir()
    folder.mkdir(parents=True, exist_ok=True)
    report = []
    for rec in records:
        row = {"date": today, **rec}
        row = {f: row.get(f) for f in FIELDS}
        seen = history.setdefault(row["key"], [])
        report.append(f"{row['key']}  " + (f"第 {len(seen) + 1} 次（上次 {max(seen)}）" if seen else "新增"))
        seen.append(today)
        with open(folder / f"{source_of(row['key'])}.jsonl", "a", encoding="utf-8") as fh:
            fh.write(json.dumps(row, ensure_ascii=False) + "\n")
    print("\n".join(report))
    return 0


def cmd_find(args) -> int:
    word = (args.word or "").lower()
    rows = []
    for row in load():
        if args.key and row["key"] != args.key:
            continue
        if args.kind and row["kind"] != args.kind:
            continue
        if args.since and row["date"] < args.since:
            continue
        if word and word not in " ".join(str(row.get(f) or "") for f in ("key", "title", "value", "quote")).lower():
            continue
        rows.append(row)
    if not rows:
        print("无匹配", file=sys.stderr)
        return 0
    rows.sort(key=lambda r: (r["key"], r["date"]))
    if args.json:
        print("\n".join(json.dumps(r, ensure_ascii=False) for r in rows))
        return 0
    last = None
    for r in rows:
        if r["key"] != last:
            last = r["key"]
            print(" ".join(x for x in (r["key"], r.get("title") or "", r.get("url") or "") if x))
        quote = f"  「{r['quote']}」" if r.get("quote") else ""
        print(f"  {r['date']}  {r['kind']}  {r['value']}{quote}")
    return 0


def main() -> int:
    parser = argparse.ArgumentParser(description="research-kit: data directory and shared observations.")
    sub = parser.add_subparsers(dest="cmd", required=True)
    sub.add_parser("dir", help="print the data directory")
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
    if args.cmd == "add":
        return cmd_add()
    return cmd_find(args)


if __name__ == "__main__":
    sys.exit(main())
