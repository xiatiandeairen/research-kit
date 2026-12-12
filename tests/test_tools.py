import datetime
import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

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
        self.assertEqual(set(json.loads(stored[0])), {"date", "key", "url", "kind", "title", "value", "quote", "id"})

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


if __name__ == "__main__":
    unittest.main()
