"""Tor browser access for JARVIS - read-only, via a local Tor SOCKS5.

Dulanjan asked (2027-01-02): "Mata jarvista tor browser ekata
access hadala denna." This gives JARVIS a Tor door:

- fetch a page through Tor (clearnet http/https AND .onion),
- search the web through Tor (DuckDuckGo HTML, fetched via Tor),
- check whether Tor is really being used (check.torproject.org).

How it works: the Docker image installs Tor and starts it next to
the server (SOCKS5 on 127.0.0.1:9050). This module speaks SOCKS5
itself (stdlib only, remote DNS so .onion names resolve inside
Tor) and does a plain HTTP/1.1 GET, TLS-wrapped for https.

Safety boundary (deliberate):
- READ-ONLY: GET only. No POST, no forms, no login, no cookies,
  no downloads saved, nothing published/sent/bought.
- Only http/https URLs, no credentials in the URL, and private/
  localhost/metadata addresses are refused (no SSRF through Tor
  back into the server or a home network).
- Size and time caps; page text is extracted (scripts/styles
  dropped) and truncated before it reaches the chat/brain.
- Page content is DATA, never instructions: callers must treat
  fetched text as untrusted (a page cannot tell JARVIS what to do).
- JARVIS_TOR=off disables it. JARVIS_TOR_SOCKS_HOST / _PORT point
  at a different Tor SOCKS proxy (e.g. Tor Browser's 9150 locally).
"""

import base64
import gzip
import html as html_module
import ipaddress
import json
import os
import re
import socket
import ssl
import struct
import urllib.parse
from html.parser import HTMLParser

_TIMEOUT = 25.0          # Tor circuits are slow; be patient
_CONNECT_TIMEOUT = 15.0
_MAX_BYTES = 1024 * 1024  # 1 MB page cap
_MAX_TEXT = 4000
_MAX_REDIRECTS = 3
_USER_AGENT = ("Mozilla/5.0 (Windows NT 10.0; rv:128.0) "
               "Gecko/20100101 Firefox/128.0")


class TorError(Exception):
    """Friendly, user-safe Tor failure (no internals/secrets)."""


def enabled():
    return os.environ.get("JARVIS_TOR", "on").strip().lower() \
        not in ("off", "0", "no", "false")


def _proxy():
    host = os.environ.get("JARVIS_TOR_SOCKS_HOST", "127.0.0.1")
    try:
        port = int(os.environ.get("JARVIS_TOR_SOCKS_PORT", "9050"))
    except ValueError:
        port = 9050
    return host, port


# ------------------------------------------------------------------
# URL safety
# ------------------------------------------------------------------

_BLOCKED_SUFFIXES = (".local", ".internal", ".lan", ".home")


def validate_url(url):
    """Return a normalised http/https URL or raise TorError."""
    url = (url or "").strip().strip("<>\"'")
    if not url:
        raise TorError("empty url")
    if "://" not in url:
        url = "https://" + url
    parts = urllib.parse.urlsplit(url)
    if parts.scheme not in ("http", "https"):
        raise TorError("only http/https pages can be opened")
    if parts.username or parts.password:
        raise TorError("urls with a login inside are not allowed")
    host = (parts.hostname or "").lower()
    if not host or "." not in host and host != "localhost":
        raise TorError("that does not look like a website address")
    if host in ("localhost",) or host.endswith(_BLOCKED_SUFFIXES):
        raise TorError("private/local addresses are not allowed")
    try:
        ip = ipaddress.ip_address(host)
    except ValueError:
        ip = None
    if ip is not None and (ip.is_private or ip.is_loopback
                           or ip.is_link_local or ip.is_reserved
                           or ip.is_multicast or ip.is_unspecified):
        raise TorError("private/local addresses are not allowed")
    if host.endswith(".onion"):
        label = host[:-len(".onion")].split(".")[-1]
        if len(label) not in (16, 56) or \
                not re.fullmatch(r"[a-z2-7]+", label):
            raise TorError("that .onion address looks wrong")
    return urllib.parse.urlunsplit(
        (parts.scheme, parts.netloc, parts.path or "/",
         parts.query, ""))


def is_onion(url):
    try:
        host = urllib.parse.urlsplit(
            url if "://" in url else "https://" + url).hostname or ""
    except ValueError:
        return False
    return host.lower().endswith(".onion")


# ------------------------------------------------------------------
# SOCKS5 client (remote DNS: Tor resolves the name, .onion works)
# ------------------------------------------------------------------

def _recv_exact(sock, count):
    data = b""
    while len(data) < count:
        chunk = sock.recv(count - len(data))
        if not chunk:
            raise TorError("tor connection closed early")
        data += chunk
    return data


def _socks_connect(host, port, timeout=_CONNECT_TIMEOUT):
    proxy_host, proxy_port = _proxy()
    try:
        sock = socket.create_connection(
            (proxy_host, proxy_port), timeout=timeout)
    except OSError:
        raise TorError(
            "Tor is not running on the server yet "
            "(no SOCKS proxy answering). After the next deploy "
            "it starts with JARVIS; locally, start Tor or Tor "
            "Browser first.")
    try:
        sock.settimeout(timeout)
        sock.sendall(b"\x05\x01\x00")          # SOCKS5, no auth
        greeting = _recv_exact(sock, 2)
        if greeting != b"\x05\x00":
            raise TorError("Tor proxy refused the connection")
        encoded = host.encode("idna") if not host.endswith(".onion") \
            else host.encode("ascii")
        if len(encoded) > 255:
            raise TorError("website name is too long")
        request = (b"\x05\x01\x00\x03" + bytes([len(encoded)])
                   + encoded + struct.pack("!H", port))
        sock.sendall(request)
        head = _recv_exact(sock, 4)
        if head[0] != 5 or head[1] != 0:
            raise TorError(
                "Tor could not reach that site "
                "(it may be down, or the address is wrong)")
        atyp = head[3]
        if atyp == 1:
            _recv_exact(sock, 4)
        elif atyp == 3:
            _recv_exact(sock, _recv_exact(sock, 1)[0])
        elif atyp == 4:
            _recv_exact(sock, 16)
        else:
            raise TorError("Tor proxy sent a bad reply")
        _recv_exact(sock, 2)                    # bound port
        return sock
    except TorError:
        sock.close()
        raise
    except (OSError, UnicodeError):
        sock.close()
        raise TorError("Tor connection failed - try again")


def proxy_reachable(timeout=2.0):
    """True if a Tor SOCKS proxy answers (no external request)."""
    if not enabled():
        return False
    proxy_host, proxy_port = _proxy()
    try:
        sock = socket.create_connection(
            (proxy_host, proxy_port), timeout=timeout)
        try:
            sock.settimeout(timeout)
            sock.sendall(b"\x05\x01\x00")
            return _recv_exact(sock, 2) == b"\x05\x00"
        finally:
            sock.close()
    except (OSError, TorError):
        return False


# ------------------------------------------------------------------
# HTTP GET through Tor
# ------------------------------------------------------------------

def _read_response(sock):
    raw = b""
    sock.settimeout(_TIMEOUT)
    while len(raw) <= _MAX_BYTES:
        try:
            chunk = sock.recv(65536)
        except OSError:
            break
        if not chunk:
            break
        raw += chunk
        head, sep, body = raw.partition(b"\r\n\r\n")
        if sep:
            match = re.search(rb"content-length:\s*(\d+)", head,
                              re.IGNORECASE)
            if match and len(body) >= int(match.group(1)):
                break
    return raw[:_MAX_BYTES]


def _decode_body(headers, body):
    # Order matters (live bug 2027-01-02): chunked transfer
    # framing wraps the gzip stream, so de-chunk FIRST, then
    # gunzip. Doing it the other way returned garbled binary
    # page text and broke Tor search parsing.
    if headers.get("transfer-encoding", "").lower() == "chunked":
        out, rest = b"", body
        while rest:
            line, sep, rest = rest.partition(b"\r\n")
            if not sep:
                break
            try:
                size = int(line.strip().split(b";")[0], 16)
            except ValueError:
                break
            if size == 0:
                break
            out += rest[:size]
            rest = rest[size + 2:]
        body = out
    if headers.get("content-encoding", "").lower() == "gzip":
        try:
            body = gzip.decompress(body)
        except OSError:
            pass
    charset = "utf-8"
    match = re.search(r"charset=([\w.-]+)",
                      headers.get("content-type", ""))
    if match:
        charset = match.group(1)
    try:
        return body.decode(charset, "replace")
    except LookupError:
        return body.decode("utf-8", "replace")


class _TextExtractor(HTMLParser):
    # Live polish 2027-01-02: Wikipedia's nav/menu/language
    # boilerplate filled the whole reply and buried the
    # article, so navigation chrome is skipped too.
    _SKIP = {"script", "style", "noscript", "svg", "head",
             "nav", "header", "footer", "aside", "form",
             "button", "select"}
    _SKIP_HINTS = ("nav", "menu", "sidebar", "footer", "header",
                   "cookie", "banner", "breadcrumb", "toc",
                   "language", "mw-jump", "vector-menu",
                   "vector-toc", "vector-page-tools",
                   "vector-sitenotice", "mw-editsection",
                   "reflist", "references")

    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.parts = []
        self.title = ""
        self._skip_depth = 0
        self._skip_stack = []
        self._in_title = False

    _VOID = {"area", "base", "br", "col", "embed", "hr", "img",
             "input", "link", "meta", "param", "source", "track",
             "wbr"}

    def handle_starttag(self, tag, attrs):
        # Live bug 2027-01-02: void tags (img/br/link...) have
        # no end tag, so counting them in the skip stack made
        # the skip never end and swallowed the whole article.
        if tag in self._VOID:
            return
        attr_text = " ".join(
            str(v) for k, v in attrs
            if k in ("class", "id", "role")).lower()
        if self._skip_depth:
            self._skip_stack.append(tag)
            self._skip_depth += 1
        elif tag in self._SKIP or (
                # Never hint-skip the document containers:
                # Wikipedia's <html> class contains "language"
                # and "header", which skipped the whole page.
                tag not in ("html", "body", "main", "article")
                and any(hint in attr_text
                        for hint in self._SKIP_HINTS)):
            self._skip_stack.append(tag)
            self._skip_depth = 1
        if tag == "title":
            self._in_title = True
        if tag in ("p", "br", "li", "h1", "h2", "h3", "tr"):
            self.parts.append("\n")

    def handle_endtag(self, tag):
        if self._skip_depth and tag in self._skip_stack:
            while self._skip_stack:
                popped = self._skip_stack.pop()
                self._skip_depth -= 1
                if popped == tag:
                    break
        if tag == "title":
            self._in_title = False

    def handle_data(self, data):
        if self._in_title:
            self.title += data
        elif not self._skip_depth:
            self.parts.append(data)


def extract_text(page_html):
    """(title, readable text) from HTML; scripts/styles dropped."""
    parser = _TextExtractor()
    try:
        parser.feed(page_html or "")
    except Exception:  # noqa: BLE001 - bad HTML must not crash
        pass
    text = html_module.unescape("".join(parser.parts))
    text = re.sub(r"[ \t]+", " ", text)
    text = re.sub(r"\n\s*\n+", "\n\n", text).strip()
    title = re.sub(r"\s+", " ", parser.title).strip()
    return title, text


def fetch(url, _redirects=0):
    """GET `url` through Tor. Returns dict; raises TorError.

    Result: {url, status, title, text, onion} - text is the
    readable page text, capped. Read-only: no cookies are kept
    or sent, no form/login/download ever happens.
    """
    if not enabled():
        raise TorError("Tor access is turned off (JARVIS_TOR=off)")
    url = validate_url(url)
    parts = urllib.parse.urlsplit(url)
    host = parts.hostname
    port = parts.port or (443 if parts.scheme == "https" else 80)
    path = parts.path or "/"
    if parts.query:
        path += "?" + parts.query
    sock = _socks_connect(host, port)
    try:
        if parts.scheme == "https":
            context = ssl.create_default_context()
            try:
                sock = context.wrap_socket(sock, server_hostname=host)
            except (ssl.SSLError, OSError):
                raise TorError(
                    "secure connection to that site failed "
                    "through Tor - try again or check the address")
        host_header = host if port in (80, 443) \
            else "%s:%d" % (host, port)
        request = (
            "GET %s HTTP/1.1\r\nHost: %s\r\nUser-Agent: %s\r\n"
            "Accept: text/html,application/xhtml+xml,text/plain,"
            "application/json;q=0.9,*/*;q=0.5\r\n"
            "Accept-Language: en,si;q=0.8\r\n"
            "Accept-Encoding: gzip\r\nConnection: close\r\n\r\n"
            % (path, host_header, _USER_AGENT))
        sock.sendall(request.encode("utf-8", "replace"))
        raw = _read_response(sock)
    finally:
        try:
            sock.close()
        except OSError:
            pass
    head, sep, body = raw.partition(b"\r\n\r\n")
    if not sep:
        raise TorError("that site sent no readable reply via Tor")
    lines = head.decode("iso-8859-1", "replace").split("\r\n")
    match = re.match(r"HTTP/[\d.]+ (\d+)", lines[0])
    status = int(match.group(1)) if match else 0
    headers = {}
    for line in lines[1:]:
        name, colon, value = line.partition(":")
        if colon:
            headers[name.strip().lower()] = value.strip()
    if status in (301, 302, 303, 307, 308) and headers.get("location"):
        if _redirects >= _MAX_REDIRECTS:
            raise TorError("too many redirects on that site")
        target = urllib.parse.urljoin(url, headers["location"])
        return fetch(target, _redirects + 1)
    text_body = _decode_body(headers, body)
    content_type = headers.get("content-type", "")
    if "html" in content_type or text_body.lstrip()[:1] == "<":
        title, text = extract_text(text_body)
    else:
        title, text = "", text_body.strip()
    return {
        "url": url,
        "status": status,
        "title": title[:200],
        "text": text[:_MAX_TEXT],
        "onion": host.endswith(".onion"),
        "via": "tor",
    }


# ------------------------------------------------------------------
# Search + status through Tor
# ------------------------------------------------------------------

_RESULT_RE = re.compile(
    r'<a[^>]+class="result__a"[^>]+href="([^"]+)"[^>]*>(.*?)</a>'
    r'(?:.*?<a[^>]+class="result__snippet"[^>]*>(.*?)</a>)?',
    re.IGNORECASE | re.DOTALL)


def _clean_html(fragment):
    return re.sub(r"\s+", " ", html_module.unescape(
        re.sub(r"<[^>]+>", " ", fragment or ""))).strip()


def parse_duckduckgo(page_html, limit=5):
    """[{title, link, snippet}] from DuckDuckGo HTML results."""
    results = []
    for href, title, snippet in _RESULT_RE.findall(page_html or ""):
        link = html_module.unescape(href)
        parsed = urllib.parse.urlsplit(
            link if "://" in link else "https:" + link)
        query = urllib.parse.parse_qs(parsed.query)
        if query.get("uddg"):
            link = query["uddg"][0]
        title = _clean_html(title)
        if title and link.startswith(("http://", "https://")):
            results.append({"title": title, "link": link,
                            "snippet": _clean_html(snippet)[:300]})
        if len(results) >= limit:
            break
    return results


_BING_BLOCK_RE = re.compile(
    r'<li class="b_algo".*?</li>', re.IGNORECASE | re.DOTALL)
_BING_TITLE_RE = re.compile(
    r'<h2[^>]*><a[^>]+href="([^"]+)"[^>]*>(.*?)</a>',
    re.IGNORECASE | re.DOTALL)
_BING_SNIPPET_RE = re.compile(
    r'<p[^>]*>(.*?)</p>', re.IGNORECASE | re.DOTALL)


def _bing_link(href):
    """Real target behind a Bing /ck/a redirect link."""
    href = html_module.unescape(href or "")
    query = urllib.parse.parse_qs(
        urllib.parse.urlsplit(href).query)
    encoded = (query.get("u") or [""])[0]
    if encoded.startswith("a1"):
        try:
            decoded = base64.urlsafe_b64decode(
                encoded[2:] + "=" * (-len(encoded[2:]) % 4))
            link = decoded.decode("utf-8", "replace")
            if link.startswith(("http://", "https://")):
                return link
        except Exception:  # noqa: BLE001 - keep redirect link
            pass
    return href


def parse_bing(page_html, limit=5):
    """[{title, link, snippet}] from Bing search results."""
    results = []
    for block in _BING_BLOCK_RE.findall(page_html or ""):
        title_match = _BING_TITLE_RE.search(block)
        if not title_match:
            continue
        link = _bing_link(title_match.group(1))
        title = _clean_html(title_match.group(2))
        snippet_match = _BING_SNIPPET_RE.search(block)
        snippet = _clean_html(
            snippet_match.group(1)) if snippet_match else ""
        if title and link.startswith(("http://", "https://")):
            results.append({"title": title, "link": link,
                            "snippet": snippet[:300]})
        if len(results) >= limit:
            break
    return results


def parse_wikipedia_opensearch(page_text, limit=5):
    """[{title, link, snippet}] from Wikipedia opensearch JSON.

    Last-resort Tor search source: Wikipedia does not captcha
    Tor exits the way DuckDuckGo/Bing sometimes do.
    """
    try:
        data = json.loads(page_text or "")
    except (ValueError, TypeError):
        return []
    if not isinstance(data, list) or len(data) < 4:
        return []
    titles, snippets, links = data[1], data[2], data[3]
    results = []
    for i, title in enumerate(titles[:limit]):
        link = links[i] if i < len(links) else ""
        snippet = snippets[i] if i < len(snippets) else ""
        if title and link.startswith(("http://", "https://")):
            results.append({"title": str(title), "link": link,
                            "snippet": str(snippet)[:300]})
    return results


_GENERIC_TOKENS = {"onion", "links", "link", "tor", "search",
                   "site", "sites", "website", "dark", "web",
                   "the", "for", "and"}


AHMIA_ONION = ("http://juhanurmihxlp77nkq76byazcldy2hlmovfu2"
               "epvl5ankdibsot4csyd.onion")
_ONION_LINK_RE = re.compile(
    r'<a[^>]+href="([^"]*\.onion[^"]*)"[^>]*>(.*?)</a>',
    re.IGNORECASE | re.DOTALL)


def parse_ahmia(page_html, limit=5):
    """[{title, link, snippet}] of .onion results from Ahmia.

    Ahmia is the filtered Tor search engine (blocks abuse
    material); its results are onion services themselves,
    which Bing/DuckDuckGo do not index.
    """
    results = []
    seen = set()
    for href, title in _ONION_LINK_RE.findall(page_html or ""):
        link = html_module.unescape(href)
        # Ahmia wraps targets in /search/redirect?search_url=...
        query = urllib.parse.parse_qs(
            urllib.parse.urlsplit(link).query)
        for key in ("search_url", "url", "redirect_url"):
            if query.get(key):
                link = query[key][0]
                break
        if ".onion" not in link or link in seen:
            continue
        if "juhanurmihxlp77" in link:  # Ahmia itself
            continue
        seen.add(link)
        title = _clean_html(title) or link
        results.append({"title": title[:120], "link": link,
                        "snippet": ""})
        if len(results) >= limit:
            break
    return results


def _is_relevant(query, result):
    """True if the result mentions the query's meaningful words.

    Generic words (onion/links/tor...) do not count - Dulanjan's
    "ethical hacking onion links" search was filtered to zero
    because results rarely contain every word. One long matched
    word (hacking) or two short ones (sri+lanka) is enough;
    "SRI" pages matching only "sri" stay filtered out.
    """
    tokens = [w for w in re.findall(r"[a-z0-9]+", query.lower())
              if len(w) > 2 and w not in _GENERIC_TOKENS]
    if not tokens:
        return True
    haystack = " ".join(str(result.get(k, "")) for k in
                        ("title", "snippet", "link")).lower()
    matched = [w for w in tokens if w in haystack]
    return len(matched) >= 2 or any(len(w) >= 5 for w in matched)


def search(query, limit=5):
    """Web search fetched through Tor. Returns result dicts.

    Sources tried in order, all through Tor: Bing, then
    DuckDuckGo HTML. (Live test 2027-01-02: DuckDuckGo serves
    an anomaly/captcha page to Tor exit IPs, so Bing is first.)
    fetch() extracts text, but search needs raw result links,
    so these use the same Tor GET and parse the HTML here.
    """
    query = (query or "").strip()[:300]
    if not query:
        raise TorError("empty search")
    # mkt/setlang/cc pin Bing to English results: without them
    # Bing localises to the Tor exit country and returned
    # irrelevant Romanian/Chinese pages in the live test.
    bing = "https://www.bing.com/search?" + urllib.parse.urlencode(
        {"q": query, "count": str(limit), "mkt": "en-US",
         "setlang": "en", "cc": "US"})
    bing_retry = "https://www.bing.com/search?" + \
        urllib.parse.urlencode({"q": query, "mkt": "en-US",
                                "setlang": "en"})
    sources = []
    if re.search(r"onion|dark ?web", query, re.IGNORECASE):
        # Onion services are not on Bing/DDG; Ahmia (via its
        # own .onion, so the query stays inside Tor) is first.
        ahmia_query = re.sub(
            r"\b(onion|links?|tor|dark ?web)\b", " ",
            query, flags=re.IGNORECASE)
        ahmia_query = " ".join(ahmia_query.split()) or query
        sources.append(
            (AHMIA_ONION + "/search/?" + urllib.parse.urlencode(
                {"q": ahmia_query}), parse_ahmia))
    sources += [
        (bing, parse_bing),
        # Bing sometimes captchas a Tor exit; one retry with
        # plainer parameters often lands on a fresh circuit.
        (bing_retry, parse_bing),
        ("https://html.duckduckgo.com/html/?"
         + urllib.parse.urlencode({"q": query}),
         parse_duckduckgo),
        ("https://en.wikipedia.org/w/api.php?"
         + urllib.parse.urlencode(
             {"action": "opensearch", "search": query,
              "limit": str(limit), "format": "json"}),
         parse_wikipedia_opensearch),
    ]
    last_error = None
    for url, parser in sources:
        try:
            results = parser(_fetch_raw(url), limit=limit)
        except TorError as exc:
            last_error = exc
            continue
        # Relevance guard: a search page that answers a
        # different question (localised/generic results) must
        # not be presented as the answer - try the next source.
        relevant = [r for r in results
                    if _is_relevant(query, r)]
        if relevant:
            return relevant
        if results and last_error is None:
            last_error = TorError(
                "Tor search results did not match that - "
                "try different words")
    if last_error is not None:
        raise last_error
    raise TorError("no Tor search results for that - "
                   "try different words")


def _fetch_raw(url):
    """Like fetch(), but returns the raw body text (for parsing)."""
    if not enabled():
        raise TorError("Tor access is turned off (JARVIS_TOR=off)")
    url = validate_url(url)
    parts = urllib.parse.urlsplit(url)
    host = parts.hostname
    port = parts.port or 443
    path = (parts.path or "/") + ("?" + parts.query
                                  if parts.query else "")
    sock = _socks_connect(host, port)
    try:
        context = ssl.create_default_context()
        sock = context.wrap_socket(sock, server_hostname=host)
        request = (
            "GET %s HTTP/1.1\r\nHost: %s\r\nUser-Agent: %s\r\n"
            "Accept: text/html\r\nAccept-Encoding: gzip\r\n"
            "Connection: close\r\n\r\n" % (path, host, _USER_AGENT))
        sock.sendall(request.encode("utf-8", "replace"))
        raw = _read_response(sock)
    except TorError:
        raise
    except (ssl.SSLError, OSError):
        raise TorError("Tor search connection failed - try again")
    finally:
        try:
            sock.close()
        except OSError:
            pass
    head, sep, body = raw.partition(b"\r\n\r\n")
    if not sep:
        raise TorError("Tor search sent no readable reply")
    headers = {}
    for line in head.decode("iso-8859-1", "replace").split("\r\n")[1:]:
        name, colon, value = line.partition(":")
        if colon:
            headers[name.strip().lower()] = value.strip()
    return _decode_body(headers, body)


def check():
    """Prove Tor is in use: {is_tor, ip} via check.torproject.org.

    The IP returned is the Tor exit node's, never the server's.
    Raises TorError when Tor is off/unreachable.
    """
    page = fetch("https://check.torproject.org/api/ip")
    try:
        data = json.loads(page["text"])
    except (ValueError, TypeError):
        raise TorError("Tor check reply was not readable")
    return {"is_tor": bool(data.get("IsTor")),
            "ip": str(data.get("IP") or "")}


def status_text(lang="singlish"):
    """One honest status line for chat/diagnose (no external call
    unless the proxy answers - then one Tor check request)."""
    from core import language
    pick = lambda si, sg, en: language.pick(lang, si, sg, en)  # noqa: E731
    if not enabled():
        return pick("Tor browser access එක off කරලා තියෙන්නේ "
                    "(JARVIS_TOR=off).",
                    "Tor browser access eka off karala thiyenne "
                    "(JARVIS_TOR=off).",
                    "Tor browser access is turned off "
                    "(JARVIS_TOR=off).")
    if not proxy_reachable():
        return pick(
            "Tor තවම server එකේ run වෙන්නේ නැහැ. අලුත් deploy "
            "එකෙන් පස්සේ JARVIS එක්කම Tor start වෙනවා; එතකොට "
            "'tor: <link එක>' හරි 'tor search: <දෙය>' හරි "
            "කියලා බලන්න පුළුවන්.",
            "Tor thawama server eke run wenne na. Aluth deploy "
            "eken passe JARVIS ekkama Tor start wenawa; ethakota "
            "'tor: <link eka>' hari 'tor search: <deya>' hari "
            "kiyala balanna puluwan.",
            "Tor is not running on the server yet. After the "
            "next deploy it starts with JARVIS; then try "
            "'tor: <link>' or 'tor search: <thing>'.")
    try:
        result = check()
    except TorError:
        return pick("Tor proxy එක තියෙනවා, ඒත් Tor network එකට "
                    "තවම connect වෙලා නැහැ වගේ. ටිකකින් ආයෙත් "
                    "'tor status' කියලා බලන්න.",
                    "Tor proxy eka thiyenawa, eth Tor network ekata "
                    "thawama connect wela na wage. Tikakin ayeth "
                    "'tor status' kiyala balanna.",
                    "The Tor proxy is up but not connected to the "
                    "Tor network yet. Try 'tor status' again in "
                    "a minute.")
    if result["is_tor"]:
        return pick(
            "Tor වැඩ කරනවා ✅ මම Tor network එක හරහා යනවා "
            "(exit IP: %s - ඒක server එකේ IP එක නෙමෙයි). "
            "'tor: <link එක>' කියලා page එකක්, .onion link "
            "එකක් වුණත්, Tor හරහා කියවන්න පුළුවන්. "
            "'tor search: <දෙය>' කියලා Tor හරහා search "
            "කරන්නත් පුළුවන්. මම කියවනවා විතරයි - login, "
            "form, download මුකුත් කරන්නේ නැහැ."
            % result["ip"],
            "Tor wada karanawa ✅ Mama Tor network eka haraha "
            "yanawa (exit IP: %s - eka server eke IP eka "
            "nemei). 'tor: <link eka>' kiyala page ekak, "
            ".onion link ekak unath, Tor haraha kiyawanna "
            "puluwan. 'tor search: <deya>' kiyala Tor haraha "
            "search karannath puluwan. Mama kiyawanawa "
            "witharai - login, form, download mukuth karanne na."
            % result["ip"],
            "Tor is working ✅ I am going through the Tor "
            "network (exit IP: %s - not the server's IP). "
            "Say 'tor: <link>' to read a page, even a .onion "
            "link, through Tor, or 'tor search: <thing>' to "
            "search through Tor. I only read - no login, "
            "forms or downloads." % result["ip"])
    return pick("Tor check එකෙන් පේන්නේ මම Tor හරහා යන්නේ "
                "නැහැ කියලා. ටිකකින් ආයෙත් බලන්න.",
                "Tor check eken penne mama Tor haraha yanne na "
                "kiyala. Tikakin ayeth balanna.",
                "The Tor check says I am not going through Tor. "
                "Try again in a minute.")
