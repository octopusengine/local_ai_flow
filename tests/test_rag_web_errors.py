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
