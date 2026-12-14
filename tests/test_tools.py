import datetime
import json
import os
import socket
import subprocess
import sys
import tempfile
import threading
import time
import unittest
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import urlsplit

ROOT = Path(__file__).resolve().parent.parent
KIT = ROOT / "tools" / "kit.py"


def run(*args, env=None, stdin=None):
    base = {k: v for k, v in os.environ.items() if k not in ("RESEARCH_KIT_DATA", "XDG_DATA_HOME")}
    base.update(env or {})
    return subprocess.run([sys.executable, str(KIT), *args], capture_output=True, text=True, env=base, input=stdin)


def lines(*records):
    return "".join(json.dumps(r, ensure_ascii=False) + "\n" for r in records)


class DataDir(unittest.TestCase):
    def test_research_kit_data_wins_and_expands_home(self):
        r = run("dir", env={"RESEARCH_KIT_DATA": "~/rk", "XDG_DATA_HOME": "/xdg"})
        self.assertEqual(r.returncode, 0)
        self.assertEqual(r.stdout.strip(), str(Path.home() / "rk"))

    def test_xdg_data_home(self):
        r = run("dir", env={"XDG_DATA_HOME": "/xdg"})
        self.assertEqual(r.stdout.strip(), "/xdg/research-kit")

    def test_default_when_unset_or_empty(self):
        expected = str(Path.home() / ".local/share/research-kit")
        self.assertEqual(run("dir").stdout.strip(), expected)
        self.assertEqual(run("dir", env={"XDG_DATA_HOME": "", "RESEARCH_KIT_DATA": ""}).stdout.strip(), expected)

    def test_bad_usage_fails_with_usage(self):
        for args in ([], ["nope"]):
            r = run(*args)
            self.assertEqual(r.returncode, 2)
            self.assertIn("usage", r.stderr.lower())


class ObservationCase(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.env = {"RESEARCH_KIT_DATA": self.tmp.name}
        self.obs = Path(self.tmp.name) / "observations"
        self.today = datetime.date.today().isoformat()

    def tearDown(self):
        self.tmp.cleanup()

    def add(self, *records):
        return run("add", env=self.env, stdin=lines(*records))

    def key_of(self, **record):
        record.setdefault("kind", "post")
        record.setdefault("value", "v")
        r = self.add(record)
        self.assertEqual(r.returncode, 0, r.stderr)
        return r.stdout.split()[0]


class Observations(ObservationCase):
    def test_key_is_derived_from_each_source_url(self):
        cases = {
            "https://trustmrr.com/startup/pokey": "trustmrr:pokey",
            "https://trustmrr.com/startup/pokey.md": "trustmrr:pokey",
            "https://apps.apple.com/us/app/copyclip-clipboard-history/id595191960?mt=12": "appstore:595191960",
            "https://itunes.apple.com/lookup?id=595191960&country=us": "appstore:595191960",
            "https://itunes.apple.com/search?term=Clipboard%20Manager&entity=macSoftware&country=us&limit=200":
                "appstore-search:macsoftware:us:clipboard+manager",
            "https://www.reddit.com/r/macapps/comments/1wv8rak/what_clipboard_manager/": "reddit:1wv8rak",
            "https://www.reddit.com/r/macapps/comments/1wv8rak/what_clipboard_manager/kq2x9ab/": "reddit:1wv8rak/kq2x9ab",
            "https://news.ycombinator.com/item?id=42001234": "hn:42001234",
            "https://hn.algolia.com/api/v1/search?query=Clipboard%20Sync&tags=comment&numericFilters=created_at_i%3E1": "hn-search:comment:clipboard+sync",
            "https://github.com/p0deje/Maccy/issues/123": "github:p0deje/maccy#123",
            "https://github.com/p0deje/Maccy": "github:p0deje/maccy",
            "https://x.com/someone/status/1860000000000000000": "x:1860000000000000000",
            "https://www.goofish.com/item?id=812345678901": "xianyu:812345678901",
            "https://pasteapp.io/pricing?utm_source=x#plans": "web:pasteapp.io/pricing",
        }
        for url, key in cases.items():
            with self.subTest(url=url):
                self.assertEqual(self.key_of(url=url), key)

    def test_url_variants_give_the_same_key(self):
        variants = [
            "https://www.reddit.com/r/macapps/comments/1wv8rak/what_clipboard_manager/",
            "https://m.reddit.com/r/macapps/comments/1wv8rak/x?utm_source=share",
            "https://old.reddit.com/r/macapps/comments/1wv8rak/",
        ]
        self.assertEqual({self.key_of(url=u) for u in variants}, {"reddit:1wv8rak"})
        self.assertEqual(self.key_of(url="https://twitter.com/a/status/99"), self.key_of(url="https://x.com/b/status/99"))

    def test_item_id_and_counts_without_url(self):
        review = self.key_of(url="https://itunes.apple.com/us/review?id=595191960", kind="review", id="14889194268")
        self.assertEqual(review, "appstore:595191960:review:14889194268")
        count = self.key_of(kind="count", source="xianyu", subject="Mac 剪贴板  同款卖家数", value="12")
        self.assertEqual(count, "xianyu:count:mac+剪贴板+同款卖家数")

    def test_second_add_reports_repeat_and_find_lists_history(self):
        rec = {"url": "https://trustmrr.com/startup/pokey", "kind": "revenue", "title": "Pokey", "value": "last30 $2,641"}
        self.assertIn("新增", self.add(rec).stdout)
        r = self.add(dict(rec, value="last30 $900"))
        self.assertIn(f"第 2 次（上次 {self.today}）", r.stdout)
        f = run("find", "--key", "trustmrr:pokey", "--json", env=self.env)
        rows = [json.loads(x) for x in f.stdout.splitlines()]
        self.assertEqual([x["value"] for x in rows], ["last30 $2,641", "last30 $900"])
        self.assertEqual(rows[0]["date"], self.today)
        stored = (self.obs / "trustmrr.jsonl").read_text().splitlines()
        self.assertEqual(len(stored), 2)
        self.assertEqual(set(json.loads(stored[0])), {"date", "key", "url", "kind", "title", "value", "quote", "id", "basis"})

    def test_find_matches_across_sources_and_filters(self):
        self.add(
            {"url": "https://trustmrr.com/startup/pokey", "kind": "revenue", "title": "Pokey", "value": "$2,641"},
            {"url": "https://www.reddit.com/r/macapps/comments/abc123/x/", "kind": "post", "title": "cursor apps",
             "value": "recommends POKEY", "quote": "Pokey is great"},
            {"url": "https://github.com/p0deje/Maccy", "kind": "stats", "title": "Maccy", "value": "22659 stars"},
        )
        text = run("find", "pokey", env=self.env).stdout
        self.assertIn("trustmrr:pokey", text)
        self.assertIn("reddit:abc123", text)
        self.assertNotIn("maccy", text.lower())
        kinds = run("find", "pokey", "--kind", "revenue", "--json", env=self.env).stdout.splitlines()
        self.assertEqual([json.loads(x)["key"] for x in kinds], ["trustmrr:pokey"])
        later = run("find", "--since", "2999-01-01", env=self.env)
        self.assertEqual((later.returncode, later.stdout), (0, ""))
        self.assertIn("无匹配", later.stderr)

    def test_bad_batch_writes_nothing(self):
        good = {"url": "https://trustmrr.com/startup/pokey", "kind": "revenue", "value": "$1"}
        bad_rows = [
            {"url": "https://x.com/a/status/1", "kind": "tweet", "value": "v"},
            {"url": "https://x.com/a/status/1", "kind": "post", "value": "v", "quote": "长" * 281},
            {"url": "https://x.com/a/status/1", "kind": "post"},
            {"kind": "post", "value": "v"},
            {"url": "https://x.com/a/status/1", "kind": "post", "value": "v", "metrics": {"a": 1}},
        ]
        for bad in bad_rows:
            with self.subTest(bad=bad):
                r = self.add(good, bad, good)
                self.assertEqual(r.returncode, 1)
                self.assertIn("第 2 行", r.stderr)
                self.assertFalse(self.obs.exists() and any(self.obs.iterdir()))


class TechSources(ObservationCase):
    """Package registries, papers, models and installs: the sources research-tech counts."""

    def test_key_is_derived_from_each_tech_source_url(self):
        cases = {
            "https://www.npmjs.com/package/@modelcontextprotocol/sdk": "npm:@modelcontextprotocol/sdk",
            "https://api.npmjs.org/downloads/range/2026-11-01:2026-11-30/@modelcontextprotocol/sdk": "npm:@modelcontextprotocol/sdk",
            "https://api.npmjs.org/downloads/point/last-week/react": "npm:react",
            "https://pypi.org/project/LangGraph/": "pypi:langgraph",
            "https://pypistats.org/api/packages/llama-index/overall?mirrors=false": "pypi:llama-index",
            "https://crates.io/crates/rmcp": "crates:rmcp",
            "https://crates.io/api/v1/crates/rmcp/downloads": "crates:rmcp",
            "https://arxiv.org/abs/2512.01234": "arxiv:2512.01234",
            "https://huggingface.co/Qwen/Qwen4-35B-A3B": "hf:qwen/qwen4-35b-a3b",
            "https://huggingface.co/api/models/Qwen/Qwen4-35B-A3B": "hf:qwen/qwen4-35b-a3b",
            "https://huggingface.co/datasets/org/set": "hf:datasets/org/set",
            "https://formulae.brew.sh/formula/llama.cpp": "brew:formula/llama.cpp",
            "https://formulae.brew.sh/api/cask/claude-code.json": "brew:cask/claude-code",
            "https://marketplace.visualstudio.com/items?itemName=saoudrizwan.claude-dev": "vscode:saoudrizwan.claude-dev",
        }
        for url, key in cases.items():
            with self.subTest(url=url):
                self.assertEqual(self.key_of(url=url), key)

    def test_one_package_has_one_key_across_registry_stats_and_deps_dev(self):
        same = {
            "npm:@modelcontextprotocol/sdk": [
                "https://www.npmjs.com/package/@modelcontextprotocol/sdk",
                "https://deps.dev/npm/%40modelcontextprotocol%2Fsdk",
                "https://api.deps.dev/v3alpha/systems/npm/packages/%40modelcontextprotocol%2Fsdk/versions/1.32.2:dependents",
            ],
            "pypi:llama-index": [
                "https://pypi.org/project/llama_index/",
                "https://pypistats.org/packages/Llama.Index",
                "https://deps.dev/pypi/llama-index",
            ],
            "crates:tree-sitter": ["https://crates.io/crates/tree_sitter", "https://deps.dev/cargo/tree-sitter"],
            "arxiv:2512.01234": ["https://arxiv.org/abs/2512.01234v2", "https://arxiv.org/pdf/2512.01234v1"],
        }
        for key, urls in same.items():
            with self.subTest(key=key):
                self.assertEqual({self.key_of(url=u) for u in urls}, {key})

    def test_counts_without_url_accept_tech_sources(self):
        for source in ("npm", "pypi", "crates", "arxiv", "hf", "brew", "vscode"):
            with self.subTest(source=source):
                self.assertEqual(self.key_of(kind="count", source=source, subject="x 月度", value="1"), f"{source}:count:x+月度")
        r = self.add({"kind": "count", "source": "nosuch", "subject": "x", "value": "1"})
        self.assertEqual(r.returncode, 1)


class Site(BaseHTTPRequestHandler):
    """A tiny stand-in for the web: pages, a refusing page, robots.txt and the App Store endpoints."""
    robots = "User-agent: *\nDisallow: /private\nAllow: /private/open$\n"
    seen: list[str] = []
    busy = 0

    def log_message(self, *args):
        pass

    def reply(self, status, body, kind="text/html; charset=utf-8", **headers):
        data = body if isinstance(body, bytes) else body.encode()
        self.send_response(status)
        self.send_header("Content-Type", kind)
        self.send_header("Content-Length", str(len(data)))
        for k, v in headers.items():
            self.send_header(k, v)
        self.end_headers()
        self.wfile.write(data)

    def do_GET(self):
        Site.seen.append(self.path)
        parts = urlsplit(self.path)
        if parts.path == "/robots.txt":
            return self.reply(200, Site.robots, "text/plain")
        if parts.path == "/search":
            if Site.busy:
                Site.busy -= 1
                return self.reply(403, "slow down")
            year = datetime.date.today().year
            apps = [{"trackId": 1, "trackName": "谷子本", "sellerName": "A", "formattedPrice": "¥3.00", "userRatingCount": 7,
                     "averageUserRating": 4.5, "releaseDate": f"{year}-02-01T00:00:00Z", "currentVersionReleaseDate": f"{year}-03-01T00:00:00Z"},
                    {"trackId": 2, "trackName": "Old", "sellerName": "B", "releaseDate": "2019-02-01T00:00:00Z"}]
            return self.reply(200, json.dumps({"resultCount": 2, "results": apps}), "text/javascript")
        pages = {
            "/price": "<html><head><title>价目表</title><meta property='article:published_time' content='2026-11-02T08:00:00Z'></head>"
                      "<body><script>var x='隐藏'</script><h1>套餐</h1><p>" + "说明文字。" * 60 + "</p><p>每月 <b>300</b> 元，含 10 篇。</p><a href='/order'>下单</a></body></html>",
            "/private/open": "<p>" + "开放。" * 100 + "</p>",
            "/empty": "<html><head><title>App</title><meta name='description' content='只有一句简介'></head><body><div id=root></div></body></html>",
            "/check": "<title>正在进行安全检测...</title><body>请稍候</body>",
        }
        if parts.path in pages:
            return self.reply(200, pages[parts.path])
        if parts.path == "/gbk":
            return self.reply(200, ("<meta charset=gb2312><p>" + "报价单" * 80 + "</p>").encode("gbk"), "text/html")
        if parts.path == "/jump":
            return self.reply(302, "", Location="/private/secret")
        if parts.path == "/denied":
            return self.reply(403, "no")
        if parts.path == "/busy":
            return self.reply(429, "later")
        return self.reply(404, "gone")


class WebCase(ObservationCase):
    def setUp(self):
        super().setUp()
        Site.seen, Site.busy = [], 0
        self.server = ThreadingHTTPServer(("127.0.0.1", 0), Site)
        threading.Thread(target=self.server.serve_forever, daemon=True).start()
        self.base = f"http://127.0.0.1:{self.server.server_port}"
        self.env |= {"RESEARCH_KIT_CACHE": self.tmp.name + "/cache", "RESEARCH_KIT_PAUSE": "0",
                     "RESEARCH_KIT_ITUNES": self.base, "RESEARCH_KIT_ITUNES_GAP": "0"}

    def tearDown(self):
        self.server.shutdown()
        self.server.server_close()
        super().tearDown()

    def kit(self, *args, stdin=None):
        return run(*args, env=self.env, stdin=stdin)

    def hits(self, path):
        return sum(x.split("?")[0] == path for x in Site.seen)


class Reading(WebCase):
    def test_page_becomes_text_with_title_date_and_links(self):
        out = self.kit("read", self.base + "/price", "--links").stdout
        for part in ("价目表", "发布 2026-11-02", "# 套餐", "每月 300 元", "- 下单 " + self.base + "/order"):
            self.assertIn(part, out)
        self.assertNotIn("隐藏", out)

    def test_find_shows_only_lines_around_the_word(self):
        out = self.kit("read", self.base + "/price", "--find", "300").stdout
        self.assertIn("300", out)
        self.assertNotIn("# 套餐", out)
        self.assertIn("300", self.kit("read", "--find", "300", self.base + "/price").stdout)
        self.assertEqual(self.kit("read", "--find", "300").returncode, 2)
        self.assertIn("全文里没有：没这词", self.kit("read", self.base + "/price", "--find", "没这词").stdout)

    def test_robots_is_obeyed_also_after_a_redirect(self):
        for path in ("/private/secret", "/jump"):
            r = self.kit("read", self.base + path, "--again")
            self.assertEqual(r.returncode, 1)
            self.assertIn("robots.txt 不许", r.stdout)
        self.assertEqual(self.hits("/private/secret"), 0)
        self.assertEqual(self.kit("read", self.base + "/private/open", "--again").returncode, 0)

    def test_refusing_site_is_remembered_until_asked_again(self):
        self.assertIn("HTTP 403", self.kit("read", self.base + "/denied").stdout)
        r = self.kit("read", self.base + "/denied")
        self.assertIn("没再读", r.stdout)
        self.assertEqual(self.hits("/denied"), 1)
        self.assertIn("127.0.0.1", self.kit("brief").stdout)
        self.kit("read", self.base + "/price", "--again")
        self.assertNotIn("不让读的网站", self.kit("brief").stdout)

    def test_a_path_closed_by_robots_does_not_close_the_site(self):
        self.kit("read", self.base + "/private/secret")
        self.assertEqual(self.kit("read", self.base + "/price").returncode, 0)

    def test_a_site_that_does_not_answer_is_waited_for_once(self):
        hole = socket.socket()
        hole.bind(("127.0.0.1", 0))
        hole.listen(5)
        self.addCleanup(hole.close)
        dead = f"http://127.0.0.1:{hole.getsockname()[1]}"
        start = time.monotonic()
        out = self.kit("read", dead + "/a", dead + "/b", dead + "/c", self.base + "/price").stdout
        self.assertLess(time.monotonic() - start, 18)
        self.assertIn("没再读", out)
        self.assertIn("300", out)

    def test_too_many_requests_is_not_a_refusal(self):
        self.assertIn("429", self.kit("read", self.base + "/busy").stdout)
        self.assertEqual(self.kit("read", self.base + "/price").returncode, 0)
        self.assertNotIn("不让读的网站", self.kit("brief").stdout)

    def test_one_refused_page_does_not_close_a_site_that_answers(self):
        self.kit("read", self.base + "/price")
        self.kit("read", self.base + "/denied")
        self.assertEqual(self.kit("read", self.base + "/private/open").returncode, 0)

    def test_missing_page_is_not_held_against_the_site(self):
        self.assertIn("HTTP 404", self.kit("read", self.base + "/nothing").stdout)
        self.assertEqual(self.kit("read", self.base + "/price").returncode, 0)

    def test_check_page_empty_page_and_old_encoding(self):
        self.assertIn("验证码", self.kit("read", self.base + "/check").stdout)
        empty = self.kit("read", self.base + "/empty", "--again").stdout
        self.assertIn("跑脚本", empty)
        self.assertIn("只有一句简介", empty)
        self.assertIn("报价单报价单", self.kit("read", self.base + "/gbk").stdout)

    def test_second_read_uses_the_copy(self):
        self.kit("read", self.base + "/price")
        self.kit("read", self.base + "/price")
        self.assertEqual(self.hits("/price"), 1)


class Check(WebCase):
    def test_numbers_beside_a_link_are_looked_up_on_that_page(self):
        answer = Path(self.tmp.name) / "a.md"
        answer.write_text(f"每月 [300 元]({self.base}/price)，12 月 13 日查。\n| 别家 [0.03 万元]({self.base}/price?b) | 99 篇 |\n"
                          f"另一家 [450 元]({self.base}/price?c)。打不开的 [20 元]({self.base}/private/x)\n")
        rows = self.kit("check", str(answer)).stdout.splitlines()
        self.assertEqual([r.strip().split("：")[0].split()[0] for r in rows], ["数字在", "300", "数字在", "0.03", "有缺的", "450", "打不开"])
        self.assertIn("300", rows[3])
        self.assertIn("这页没有", rows[5])
        answer.write_text(f"标价 [300 元]({self.base}/price)，自称服务二三十位，转化 77%\n")
        out = self.kit("check", str(answer)).stdout
        self.assertIn("二三十位：没核", out)
        self.assertIn("77%：这页没有", out)
        self.assertEqual(self.kit("check", "/no/file").returncode, 1)


class Basis(WebCase):
    def test_quote_is_checked_against_the_page_that_was_read(self):
        url = self.base + "/price"
        rec = {"url": url, "kind": "price", "value": "300 元/月"}
        self.add(rec)
        self.kit("read", url)
        self.add(dict(rec, quote="每月300元,含 10 篇。"))
        bad = self.add(dict(rec, quote="每月 200 元"))
        self.assertEqual(bad.returncode, 1)
        self.assertIn("不在读到的原文里", bad.stderr)
        rows = [json.loads(x) for x in self.kit("find", "--json").stdout.splitlines()]
        self.assertEqual([r["basis"] for r in rows], [None, "quote"])
        text = self.kit("find").stdout
        self.assertIn("没用 kit 读过原文", text)
        self.assertIn("引文核对过", text)

    def test_rows_written_before_basis_existed_still_read(self):
        self.obs.mkdir()
        (self.obs / "web.jsonl").write_text(json.dumps({"date": "2026-01-01", "key": "web:a.com", "url": "https://a.com", "kind": "post",
                                                        "title": "旧", "value": "v", "quote": None, "id": None}) + "\n")
        r = self.kit("find", "旧")
        self.assertIn("2026-01-01", r.stdout)
        self.assertNotIn("原文", r.stdout)


class AppStore(WebCase):
    def test_search_prints_apps_and_stores_the_count(self):
        out = self.kit("appstore", "search", "谷子", "--country", "cn").stdout
        self.assertIn("谷子本 | A | ¥3.00 | 7 个评分", out)
        rows = [json.loads(x) for x in self.kit("find", "--kind", "count", "--json").stdout.splitlines()]
        self.assertEqual(rows[0]["key"], "appstore-search:software:cn:谷子")
        self.assertEqual(rows[0]["value"], f"resultCount 2 / {datetime.date.today().year} 年首发 1")

    def test_waits_and_retries_when_told_to_slow_down(self):
        Site.busy = 1
        self.assertEqual(self.kit("appstore", "search", "x").returncode, 0)
        Site.busy = 9
        r = self.kit("appstore", "search", "x")
        self.assertEqual(r.returncode, 1)
        self.assertIn("请求太多", r.stderr)


class Clips(WebCase):
    def test_keep_text_and_file_then_cite_them(self):
        r = self.kit("keep", "--from", "小红书", "--about", "约稿 价格", stdin="头像 80 元")
        cid = r.stdout.split()[0]
        self.assertIn("已经存过", self.kit("keep", "--from", "小红书", "--about", "约稿 价格", stdin="头像 80 元").stdout)
        shot = Path(self.tmp.name) / "a.PNG"
        shot.write_bytes(b"\x89PNG demo")
        kept = self.kit("keep", str(shot), "--from", "闲鱼", "--about", "q").stdout.split()
        self.assertEqual(Path(kept[2]).read_bytes(), b"\x89PNG demo")
        self.assertEqual(self.add({"clip": cid, "kind": "price", "value": "80 元"}).stdout.split()[0], f"clip:{cid}")
        self.assertIn("用户带回", self.kit("find", "80").stdout)
        self.assertEqual(self.add({"clip": "nope", "kind": "price", "value": "1"}).returncode, 1)

    def test_keep_stores_nothing_when_a_file_is_missing_or_input_empty(self):
        self.assertEqual(self.kit("keep", "/no/such.png", "--from", "x", "--about", "y").returncode, 1)
        self.assertEqual(self.kit("keep", "--from", "x", "--about", "y", stdin="  ").returncode, 1)
        self.assertFalse((Path(self.tmp.name) / "clips.jsonl").exists())


class Topics(WebCase):
    def test_latest_verdict_wins_and_history_stays(self):
        self.kit("topic", "uae-chinese", "--verdict", "先试 A", "--why", "两家标价", "--next", "发 5 条报价", "--check", "2026-01-05")
        self.assertIn("到期了", self.kit("brief").stdout)
        self.kit("topic", "uae-chinese", "--outcome", "5 家都没回")
        now = self.kit("brief").stdout
        self.assertNotIn("到期", now)
        self.assertIn("动手结果：5 家都没回", now)
        self.kit("topic", "uae-chinese", "--check", "2026-01-06")
        now = self.kit("brief").stdout
        self.assertIn("到期了", now)
        self.assertIn("动手结果：5 家都没回", now)
        self.kit("topic", "uae-chinese", "--verdict", "不做 A")
        now = self.kit("topic").stdout
        self.assertIn("不做 A", now)
        self.assertNotIn("先试 A", now)
        self.assertNotIn("5 家都没回", now)
        self.assertIn("先试 A", self.kit("topic", "uae-chinese").stdout)

    def test_folders_without_a_verdict_are_listed(self):
        for sub in ("money/old-path", "product/clipboard", "money/scans"):
            (Path(self.tmp.name) / sub).mkdir(parents=True)
        (Path(self.tmp.name) / "money/old-path/2026-12-01.md").write_text("# 旧题目\n正文")
        out = self.kit("topic").stdout
        self.assertIn("old-path：没记当前判断", out)
        self.assertIn("money/old-path/2026-12-01.md「旧题目」", out)
        self.assertIn("clipboard", out)
        self.assertNotIn("scans", out)

    def test_bad_input_is_refused(self):
        for name in ("坏 名字", "../x", "a/b", "."):
            self.assertEqual(self.kit("topic", name, "--verdict", "x").returncode, 2)
        self.assertEqual(self.kit("topic", "阿联酋华人", "--verdict", "x").returncode, 0)
        self.assertEqual(self.kit("topic", "ok", "--check", "下周").returncode, 2)
        self.assertEqual(self.kit("topic", "unknown").returncode, 1)


class Brief(WebCase):
    def test_empty_directory_and_matching_facts(self):
        self.assertIn("还没有 profile.md", self.kit("brief").stdout)
        (Path(self.tmp.name) / "profile.md").write_text("- 语言：中文")
        self.add({"url": "https://a.com/x", "kind": "price", "value": "养老 30 元"}, {"url": "https://a.com/y", "kind": "price", "value": "别的"})
        out = self.kit("brief", "养老").stdout
        self.assertIn("语言：中文", out)
        self.assertIn("养老 30 元", out)
        self.assertNotIn("别的", out)


if __name__ == "__main__":
    unittest.main()
