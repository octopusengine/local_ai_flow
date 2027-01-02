import json
from pathlib import Path
import unittest
from unittest.mock import patch

import james
from lib.extended_plus import plus_tools, download, BTC_URL

ROOT = Path(__file__).resolve().parents[1]
URL = "https://example.org/article"


class PlusTests(unittest.TestCase):
    def test_profiles(self):
        config = james.load_james_config()
        agents = james.load_cowork_agents_config()
        for hw in ("mac36", "cpu16", "cpu32"):
            config["hardware"] = hw
            for name in ("code32", "code64"):
                session = james.cowork_session_from_profile(ROOT, agents[name], config)
                plus = hw == "mac36" and name == "code64"
                self.assertEqual(session.tool_schema_profile, "extended_plus" if plus else "extended")
                schema = james.load_tool_schema(james.AGENT_TOOL_SCHEMA_PATH, session.tool_schema_profile)
                tools = james.build_file_tools(james.ProjectToolScope(ROOT))
                if plus:
                    tools.update(plus_tools("", ROOT))
                self.assertEqual(len(james.tools_for_schema(schema, tools)), 25 if plus else 19)

    @patch("lib.extended_plus.download")
    def test_exact_url_only(self, get):
        get.return_value = "<p>Hello</p><script>hidden</script><a href='/next'>link</a>"
        tools = plus_tools("Read " + URL, ROOT)
        for name in ("web_fetch", "http_get"):
            for other in (URL + "/next", URL + "?x=1", "https://example.org/", BTC_URL):
                with self.assertRaises(ValueError):
                    tools[name].function(other)
            with self.assertRaises(ValueError):
                plus_tools("continue", ROOT)[name].function(URL)
        with self.assertRaises(ValueError):
            tools["bitcoin_price"].function()
        get.assert_not_called()
        self.assertEqual(json.loads(tools["web_fetch"].function(URL))["untrusted_content"], "Hello link")
        get.assert_called_once_with(URL)
        self.assertIn("<p>", tools["http_get"].function(URL))

    @patch("lib.extended_plus.urllib3.HTTPSConnectionPool")
    @patch("lib.extended_plus.socket.getaddrinfo")
    def test_redirect_and_local(self, resolve, pool):
        resolve.return_value = [(None, None, None, None, ("127.0.0.1", 443))]
        with self.assertRaises(ValueError):
            download(URL)
        pool.assert_not_called()
        resolve.return_value = [(None, None, None, None, ("1.1.1.1", 443))]
        request = pool.return_value.urlopen
        request.return_value.status = 302
        with self.assertRaises(ValueError):
            download(URL)
        request.assert_called_once()
        self.assertFalse(request.call_args.kwargs["redirect"])

    @patch("lib.extended_plus.download")
    def test_btc(self, get):
        get.return_value = json.dumps(dict(id="btc-bitcoin", last_updated="date",
            quotes={c: {"price": 1} for c in ("USD", "EUR", "CZK")}))
        result = plus_tools("Zjisti kurz BTC", ROOT)["bitcoin_price"].function()
        self.assertEqual(json.loads(result)["BTC"]["CZK"], 1)
        get.assert_called_once_with(BTC_URL)
