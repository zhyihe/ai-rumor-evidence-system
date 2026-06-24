from __future__ import annotations

import re
import json
import urllib.request
from dataclasses import asdict, dataclass
from html.parser import HTMLParser
from urllib.parse import urlparse
from typing import Any


MAX_BYTES = 3_000_000
USER_AGENT = (
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
    "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0 Safari/537.36"
)

SUPPORTED_SITE_RULES: dict[str, tuple[str, ...]] = {
    "thepaper.cn": ("news_txt", "newscontent", "article__content", "index_cententWrap"),
    "new.qq.com": ("content-article", "article-content", "qq_conent", "rich_media_content"),
    "fact.qq.com": ("content-article", "article-content", "qq_conent", "rich_media_content"),
    "mp.weixin.qq.com": ("js_content", "rich_media_content", "article-content"),
    "sohu.com": ("article", "article-content", "text", "main-content"),
    "sina.com.cn": ("artibody", "article", "article-content", "main-content"),
    "163.com": ("post_body", "post_content", "article-content", "content"),
    "people.com.cn": ("rm_txt_con", "box_con", "article", "text_con"),
    "xinhuanet.com": ("article", "article-content", "main", "content"),
    "news.cn": ("article", "article-content", "main", "content"),
    "news.cctv.com": ("content_area", "article", "cnt_bd", "text_area"),
    "chinanews.com.cn": ("left_zw", "content", "article"),
    "guancha.cn": ("content", "article", "main"),
    "baijiahao.baidu.com": ("article-content", "content", "main"),
    "baike.baidu.com": ("lemma-summary", "para", "main-content"),
    "zhihu.com": ("Post-RichText", "RichContent-inner", "QuestionRichText", "ztext"),
    "zhuanlan.zhihu.com": ("Post-RichText", "RichContent-inner", "ztext"),
    "gov.cn": ("pages_content", "article", "content", "main"),
    "jiemian.com": ("article-content", "article-main", "content"),
    "bbc.com": ("story-body", "article", "main-content"),
    "bilibili.com": ("article-holder", "read-article-holder", "article-content"),
    "mygopen.com": ("td-post-content", "entry-content", "post-content", "article-content"),
    "taiwanfactcheck.org.tw": ("entry-content", "post-content", "article-content"),
    "tfc-taiwan.org.tw": ("entry-content", "post-content", "article-content"),
    "factcheck.afp.com": ("article-entry", "field--name-body", "article-content", "story-body"),
    "factchecklab.org": ("entry-content", "post-content", "article-content"),
    "factcheck.hkbu.edu.hk": ("entry-content", "post-content", "article-content"),
    "toutiao.com": ("article-content", "syl-article-base", "content"),
    "douyin.com": ("note-content", "video-info", "content"),
    "kuaishou.com": ("video-info", "content"),
    "ixigua.com": ("article-content", "content"),
}

POSITIVE_HINTS = (
    "article",
    "artibody",
    "content",
    "正文",
    "main",
    "post_body",
    "rich_media_content",
    "text",
    "news_txt",
    "pages_content",
    "lemma-summary",
    "para",
    "ztext",
)
NEGATIVE_HINTS = (
    "nav",
    "menu",
    "footer",
    "header",
    "comment",
    "share",
    "advert",
    "ad-",
    "sidebar",
    "related",
    "recommend",
    "toolbar",
    "login",
)


@dataclass(frozen=True)
class ExtractedPage:
    url: str
    title: str
    content: str
    site: str = ""
    source: str = "web"

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


class ReadableHTMLParser(HTMLParser):
    def __init__(self, host: str = "") -> None:
        super().__init__(convert_charrefs=True)
        self.host = host
        self.title_parts: list[str] = []
        self.meta_title = ""
        self.meta_description = ""
        self.json_ld_parts: list[str] = []
        self.blocks: list[tuple[int, str]] = []
        self.h1_parts: list[str] = []
        self.visible_texts: list[str] = []
        self._skip_depth = 0
        self._in_title = False
        self._in_json_ld = False
        self._score_stack: list[int] = []
        self._block_stack: list[dict[str, Any]] = []

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        tag = tag.lower()
        attrs_dict = {key.lower(): value or "" for key, value in attrs}
        if tag == "script" and "ld+json" in attrs_dict.get("type", "").lower():
            self._in_json_ld = True
            return
        if tag in {"script", "style", "noscript", "svg", "canvas", "iframe"}:
            self._skip_depth += 1
            return
        if tag == "title":
            self._in_title = True
        if tag == "meta":
            name = attrs_dict.get("name", "").lower()
            prop = attrs_dict.get("property", "").lower()
            if name in {"title", "twitter:title"} or prop == "og:title":
                self.meta_title = attrs_dict.get("content", "").strip()
            if name == "description" or prop == "og:description":
                self.meta_description = attrs_dict.get("content", "").strip()
            return
        if tag in {"br", "hr", "img", "input", "link", "source"}:
            return

        parent_score = self._score_stack[-1] if self._score_stack else 0
        score = parent_score + tag_score(tag) + attrs_score(attrs_dict, self.host)
        self._score_stack.append(score)
        if tag in {"p", "h1", "h2", "h3", "li", "blockquote"}:
            self._block_stack.append({"tag": tag, "score": score + tag_score(tag), "parts": []})

    def handle_endtag(self, tag: str) -> None:
        tag = tag.lower()
        if tag == "script" and self._in_json_ld:
            self._in_json_ld = False
            return
        if tag in {"script", "style", "noscript", "svg", "canvas", "iframe"} and self._skip_depth:
            self._skip_depth -= 1
            return
        if tag == "title":
            self._in_title = False
        if self._block_stack and self._block_stack[-1]["tag"] == tag:
            block = self._block_stack.pop()
            text = normalize_space(" ".join(block["parts"]))
            if text:
                score = int(block["score"])
                self.blocks.append((score, text))
                if tag == "h1":
                    self.h1_parts.append(text)
        if self._score_stack:
            self._score_stack.pop()

    def handle_data(self, data: str) -> None:
        if self._in_json_ld:
            if data.strip():
                self.json_ld_parts.append(data)
            return
        if self._skip_depth:
            return
        text = normalize_space(data)
        if not text:
            return
        if self._in_title:
            self.title_parts.append(text)
            return
        if len(text) >= 6:
            self.visible_texts.append(text)
        if self._block_stack:
            self._block_stack[-1]["parts"].append(text)


def extract_url(url: str, timeout: int = 10) -> ExtractedPage:
    clean_url = url.strip()
    if not re.match(r"^https?://", clean_url, flags=re.I):
        raise ValueError("URL must start with http:// or https://")

    request = urllib.request.Request(
        clean_url,
        headers={
            "User-Agent": USER_AGENT,
            "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
            "Accept-Language": "zh-CN,zh;q=0.9,en;q=0.7",
            "Accept-Encoding": "identity",
        },
    )
    with urllib.request.urlopen(request, timeout=timeout) as response:
        content_type = response.headers.get("content-type", "")
        raw = response.read(MAX_BYTES + 1)
    if len(raw) > MAX_BYTES:
        raw = raw[:MAX_BYTES]
    if "html" not in content_type.lower() and b"<html" not in raw[:500].lower():
        raise ValueError("The URL did not return an HTML page.")

    html = decode_html(raw, content_type)
    host = normalized_host(clean_url)
    parser = ReadableHTMLParser(host=host)
    parser.feed(html)
    json_title, json_content = extract_json_ld(parser.json_ld_parts)
    title = best_title(
        parser.meta_title,
        json_title,
        " ".join(parser.h1_parts[:1]),
        " ".join(parser.title_parts),
    )
    content_parts = best_content_parts(parser, json_content)
    content = normalize_space(" ".join(content_parts))
    return ExtractedPage(url=clean_url, title=title[:300], content=content[:6000], site=host, source="web")


def decode_html(raw: bytes, content_type: str) -> str:
    charset_match = re.search(r"charset=([\w.-]+)", content_type, flags=re.I)
    encodings = [charset_match.group(1)] if charset_match else []
    encodings.extend(["utf-8", "gb18030", "big5"])
    for encoding in encodings:
        try:
            return raw.decode(encoding, errors="replace")
        except LookupError:
            continue
    return raw.decode("utf-8", errors="replace")


def normalize_space(text: str) -> str:
    return re.sub(r"\s+", " ", text).strip()


def dedupe_texts(texts: list[str]) -> list[str]:
    seen: set[str] = set()
    result: list[str] = []
    for text in texts:
        clean = normalize_space(text)
        if not clean or clean in seen:
            continue
        seen.add(clean)
        result.append(clean)
    return result


def normalized_host(url: str) -> str:
    host = urlparse(url).netloc.lower()
    return host[4:] if host.startswith("www.") else host


def tag_score(tag: str) -> int:
    if tag in {"article", "main"}:
        return 24
    if tag == "section":
        return 5
    if tag == "p":
        return 8
    if tag in {"h1", "h2"}:
        return 10
    if tag == "blockquote":
        return 6
    return 0


def attrs_score(attrs: dict[str, str], host: str) -> int:
    text = " ".join([attrs.get("id", ""), attrs.get("class", ""), attrs.get("itemprop", "")]).lower()
    if not text:
        return 0
    score = 0
    site_patterns = site_patterns_for(host)
    if any(pattern.lower() in text for pattern in site_patterns):
        score += 36
    if any(hint.lower() in text for hint in POSITIVE_HINTS):
        score += 14
    if any(hint.lower() in text for hint in NEGATIVE_HINTS):
        score -= 40
    return score


def site_patterns_for(host: str) -> tuple[str, ...]:
    for domain, patterns in SUPPORTED_SITE_RULES.items():
        if host == domain or host.endswith("." + domain):
            return patterns
    return ()


def best_title(*candidates: str) -> str:
    for candidate in candidates:
        clean = normalize_space(candidate)
        if clean:
            return re.split(r"[_|-]\s*", clean)[0].strip() or clean
    return ""


def best_content_parts(parser: ReadableHTMLParser, json_content: str) -> list[str]:
    scored = []
    for score, text in parser.blocks:
        clean = normalize_space(text)
        if len(clean) < 12:
            continue
        if is_noise(clean):
            continue
        adjusted = score + min(len(clean) // 80, 12)
        scored.append((adjusted, clean))

    strong_blocks = [text for score, text in scored if score >= 16]
    if len("".join(strong_blocks)) >= 120:
        return dedupe_texts([parser.meta_description, json_content, *strong_blocks])

    paragraph_like = [text for score, text in scored if len(text) >= 25]
    if len("".join(paragraph_like)) >= 120:
        return dedupe_texts([parser.meta_description, json_content, *paragraph_like])

    return dedupe_texts([parser.meta_description, json_content, *parser.visible_texts])


def is_noise(text: str) -> bool:
    if len(text) <= 20 and re.search(r"登录|注册|分享|收藏|客户端|广告|版权|返回|首页|关注", text):
        return True
    if re.fullmatch(r"[\W\d_]+", text):
        return True
    return False


def extract_json_ld(parts: list[str]) -> tuple[str, str]:
    titles: list[str] = []
    bodies: list[str] = []
    for raw in parts:
        for item in iter_json_objects(raw):
            collect_json_article_text(item, titles, bodies)
    return normalize_space(" ".join(dedupe_texts(titles))), normalize_space(" ".join(dedupe_texts(bodies)))


def iter_json_objects(raw: str) -> list[Any]:
    text = raw.strip()
    if not text:
        return []
    try:
        value = json.loads(text)
    except json.JSONDecodeError:
        return []
    return value if isinstance(value, list) else [value]


def collect_json_article_text(value: Any, titles: list[str], bodies: list[str]) -> None:
    if isinstance(value, list):
        for item in value:
            collect_json_article_text(item, titles, bodies)
        return
    if not isinstance(value, dict):
        return
    for key in ("headline", "name"):
        if isinstance(value.get(key), str):
            titles.append(value[key])
    for key in ("articleBody", "description"):
        if isinstance(value.get(key), str):
            bodies.append(value[key])
    graph = value.get("@graph")
    if isinstance(graph, list):
        collect_json_article_text(graph, titles, bodies)
