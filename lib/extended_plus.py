"""Tools for a single mac36 code64 turn. No shared HTTP session or URL history."""
import ipaddress
import json
import os
import platform
import re
import shutil
import socket
import subprocess
from html.parser import HTMLParser
from urllib.parse import urlsplit

import requests
import urllib3

from .wrapp_agent import AgentTool

BTC_URL = "https://api.coinpaprika.com/v1/tickers/btc-bitcoin?quotes=USD,EUR,CZK"
MAX_BYTES = 512 * 1024
URL = re.compile(r"""(?<![\w=/])https?://[^\s<>"'«»“”]+""")


class PageText(HTMLParser):
    def __init__(self):
        super().__init__()
        self.hidden = 0
        self.parts = []

    def handle_starttag(self, tag, attrs):
        if tag in {"script", "style", "template", "noscript"}:
            self.hidden += 1

    def handle_endtag(self, tag):
        if tag in {"script", "style", "template", "noscript"}:
            self.hidden = max(0, self.hidden - 1)

    def handle_data(self, data):
        if not self.hidden:
            self.parts.append(data)


def download(url):
    parsed = urlsplit(url)
    secure = parsed.scheme == "https"
    host = parsed.hostname
    port = parsed.port or (443 if secure else 80)
    if (parsed.scheme not in {"http", "https"} or not host or parsed.username is not None
            or "\\" in url or "%" in host or port not in (80, 443)):
        raise ValueError("Only public HTTP(S) URLs without credentials on ports 80/443.")
    # Pin the validated IP, preserving TLS hostname verification and SNI.
    addresses = socket.getaddrinfo(host, port, type=socket.SOCK_STREAM)
    ip = ipaddress.ip_address(addresses[0][4][0])
    if not ip.is_global or ip.is_multicast or getattr(ip, "ipv4_mapped", None):
        raise ValueError("Non-public address refused.")
    pool = (urllib3.HTTPSConnectionPool(str(ip), port, server_hostname=host,
            assert_hostname=host, cert_reqs="CERT_REQUIRED", ca_certs=requests.certs.where())
            if secure else urllib3.HTTPConnectionPool(str(ip), port))
    with pool:
        response = pool.urlopen("GET", (parsed.path or "/") + ("?" + parsed.query if parsed.query else ""),
            headers={"Host": parsed.netloc, "Accept-Encoding": "identity"},
            redirect=False, retries=False, preload_content=False, timeout=10)
        try:
            if response.status != 200:
                raise ValueError(f"HTTP {response.status}. Redirects disabled.")
            mime = response.headers.get("Content-Type", "").split(";")[0].lower()
            if not (mime.startswith("text/") or mime in {"application/json", "application/xml", "application/xhtml+xml"} or mime.endswith("+json")):
                raise ValueError("Unsupported content type.")
            body = response.read(MAX_BYTES + 1, decode_content=False)
            if len(body) > MAX_BYTES or response.headers.get("Content-Encoding", "identity") != "identity":
                raise ValueError("Oversized or compressed response.")
            return body.decode((requests.utils.get_encoding_from_headers(response.headers) if "charset=" in response.headers.get("Content-Type", "").lower() else None) or "utf-8", "replace")
        finally:
            response.close()


def system_info(root):
    ram = None
    if platform.system() == "Darwin":
        ram = int(subprocess.check_output(["/usr/sbin/sysctl", "-n", "hw.memsize"], timeout=3))
    elif hasattr(os, "sysconf"):
        ram = os.sysconf("SC_PHYS_PAGES") * os.sysconf("SC_PAGE_SIZE")
    return json.dumps(dict(os=platform.platform(), cpu=platform.processor() or platform.machine(),
                           logical_cpus=os.cpu_count(), ram_bytes=ram, free_disk_bytes=shutil.disk_usage(root).free))


def plus_tools(prompt, root, *, inbox=None):
    allowed = set(URL.findall(prompt))

    # Only the host's key-filtered inbox can supply additional request URLs.
    def authorized_reader(tool):
        from functools import wraps

        @wraps(tool.function)
        def read(**kwargs):
            result = tool.function(**kwargs)
            data = json.loads(result)
            records = data["messages"] if "messages" in data else [data["message"]]
            for record in records:
                if record["local_status"] == "pending":
                    allowed.update(URL.findall(record["content"]))
            return result
        return AgentTool(tool.name, read, tool.safety)

    def fetch(url, page):
        if url not in allowed:
            raise ValueError("Use only an exact URL supplied in the current user request.")
        content = download(url)
        if page:
            parser = PageText()
            parser.feed(content)
            parser.close()
            content = " ".join(" ".join(parser.parts).split())
        return json.dumps({"untrusted_content": content}, ensure_ascii=False)

    def bitcoin_price():
        data = json.loads(download(BTC_URL))
        if data["id"] != "btc-bitcoin":
            raise ValueError("Unexpected ticker.")
        return json.dumps({"source": "CoinPaprika", "last_updated": data["last_updated"],
                           "BTC": {c: data["quotes"][c]["price"] for c in ("USD", "EUR", "CZK")}})

    tools = {
        "http_get": AgentTool("http_get", lambda url: fetch(url, False), "network"),
        "web_fetch": AgentTool("web_fetch", lambda url: fetch(url, True), "network"),
        "bitcoin_price": AgentTool("bitcoin_price", bitcoin_price, "network"),
        "system_info": AgentTool("system_info", lambda: system_info(root), "read"),
    }
    if inbox is not None:
        for name in ("nostr_list_messages", "nostr_get_message"):
            tools[name] = authorized_reader(inbox[name])
    return tools

