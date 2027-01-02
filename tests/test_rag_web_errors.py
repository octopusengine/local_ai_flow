import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from urllib.error import URLError, HTTPError
from socket import gaierror
from ssl import SSLCertVerificationError

from lib.wrapp_web import fetch_url_text, WebFetchError
from lib.wrapp_vector import open_database, ingest, VectorError


class WebDiagnosis(unittest.TestCase):
    url = "https://example.test/article"

    def test_open(self):
        for exc, label in [(URLError(TimeoutError("timed out")), "timeout"),
                           (URLError(gaierror("bad host")), "DNS"),
                           (URLError(SSLCertVerificationError("invalid")), "TLS"),
                           (HTTPError(self.url, 403, "Forbidden", {}, None), "HTTP 403")]:
            with self.subTest(label=label), patch("lib.wrapp_web.urlopen", side_effect=exc):
                with self.assertRaisesRegex(WebFetchError, label + ".*opening URL.*elapsed=.*socket timeout=20s"):
                    fetch_url_text(self.url, timeout_seconds=20)

    def test_read(self):
        with patch("lib.wrapp_web.urlopen") as mock:
            mock.return_value.__enter__.return_value.read.side_effect = TimeoutError("timed out")
            with self.assertRaisesRegex(WebFetchError, "timeout while reading response body"):
                fetch_url_text(self.url)

    def test_overwrite_timeout(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root/"btc").mkdir()
            (root/"btc"/"web_src.json").write_text('{"intro":"https://example.test/article"}')
            db = open_database(root/"wiki.db")
            try:
                db.execute("CREATE TABLE previous(value TEXT)")
                db.commit()
                with patch("lib.wrapp_web.urlopen", side_effect=URLError(TimeoutError("timed out"))):
                    with self.assertRaises(VectorError) as caught:
                        ingest(db, root, "btc", "test", None, chunk_size=120, chunk_overlap=20,
                               overwrite=True, web_src_file="web_src.json")
                msg = str(caught.exception)
                for part in ("intro", self.url, "timeout", "20s", "No new index"):
                    self.assertIn(part, msg)
                self.assertNotIn("[]", msg)
                db.execute("SELECT * FROM previous")
            finally:
                db.close()

    def test_partial_rebuild_and_recovery(self):
        from lib.wrapp_vector import search_text, verify
        from lib.wrapp_web import WebFetchError
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            group = root / "btc"
            group.mkdir()
            (group / "local.txt").write_text("Local document", encoding="utf8")
            (group / "web_src.json").write_text(
                '{"first":"https://example.test/first","second":"https://example.test/second"}')
            db = open_database(root / "wiki.db")
            notices = []
            def build(responses, overwrite=True):
                with patch("lib.wrapp_vector.fetch_url_text", side_effect=responses):
                    result = ingest(db, root, "btc", "test", lambda texts: [[1.0, 2.0] for t in texts],
                                    chunk_size=120, chunk_overlap=20, overwrite=overwrite,
                                    web_src_file="web_src.json", on_web_result=lambda src, msg: notices.append(msg))
                self.assertEqual(verify(db), [])
                return result
            try:
                result = build([WebFetchError("timeout"), "Available page"])
                self.assertEqual((result["local_files"], result["web_failed"], result["web_pages"]), (1,1,1))
                self.assertIn("unavailable; skipped", notices[0])
                self.assertTrue(search_text(db, "Available", 3))
                self.assertTrue(search_text(db, "Local", 3))
                result = build(["Recovered", WebFetchError("HTTP 403")])
                self.assertEqual(result["web_retained"], 1)
                self.assertIn("kept previous content", notices[-1])
                self.assertTrue(search_text(db, "Available", 3))
                self.assertTrue(search_text(db, "Recovered", 3))
                result = build([WebFetchError("timeout"), "Updated"], overwrite=False)
                self.assertEqual(result["web_retained"], 1)
                self.assertTrue(search_text(db, "Recovered", 3))
                self.assertFalse(search_text(db, "Available", 3))
                self.assertTrue(search_text(db, "Updated", 3))
            finally:
                db.close()

    def test_cli_web_summary_and_timeout(self):
        import cli_vector
        import json
        from io import StringIO
        from contextlib import redirect_stdout
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            group = root / "rag_wiki/src/btc_cz"
            group.mkdir(parents=True)
            (group / "note.txt").write_text("Local document")
            urls = {"slow": "https://example.test/slow", "blocked": "https://example.test/blocked"}
            (group / "web_src.json").write_text(json.dumps(urls))
            (root / "rag_wiki/databases.json").write_text(json.dumps({"databases":{
                "btc_cz":{"file":"wiki_btc_cz.db","source_group":"btc_cz"}}}))
            config = json.loads((cli_vector.PROJECT_DIR / "cli_vector.json").read_text())
            path = root / "cli_vector.json"
            base = ["--config", str(path)]
            with patch.object(cli_vector, "PROJECT_DIR", root):
                for invalid in [0, -3, True, "5"]:
                    path.write_text(json.dumps(dict(config, web_timeout_seconds=invalid)))
                    with redirect_stdout(StringIO()) as out:
                        self.assertEqual(cli_vector.main(base + ["ingest-wiki","btc_cz"]), 2)
                    self.assertIn("web_timeout_seconds", out.getvalue())
                for seconds, cmd in [(37, ["ingest-wiki","btc_cz","--overwrite"]), (20, ["--json","ingest"]),
                                     (12, ["--warn-web","ingest-wiki","btc_cz"])]:
                    config.pop("web_timeout_seconds", None)
                    if seconds != 20:
                        config["web_timeout_seconds"] = seconds
                    path.write_text(json.dumps(config))
                    errors = [URLError(TimeoutError("timed out")), HTTPError(urls["blocked"],403,"Forbidden",{},None)]
                    with patch("lib.wrapp_web.urlopen", side_effect=errors) as fetch, redirect_stdout(StringIO()) as out:
                        code = cli_vector.main(base + cmd)
                    self.assertEqual(code, 3 if "--warn-web" in cmd else 0, out.getvalue())
                    self.assertEqual([x.kwargs["timeout"] for x in fetch.call_args_list], [seconds]*2)
                    text = out.getvalue()
                    if "--json" in cmd:
                        result = json.loads(text)
                        self.assertEqual([f["url"] for f in result["web_failures"]], list(urls.values()))
                    else:
                        text = text.split("Unavailable web sources (2):")[1]
                    for item in [*urls.values(), "timeout", "HTTP 403", "skipped"]:
                        self.assertIn(item, text)

