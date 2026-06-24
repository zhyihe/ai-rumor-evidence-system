from __future__ import annotations

import json
import re
from dataclasses import asdict, dataclass
from typing import Any
from urllib.parse import urljoin, urlparse

import requests
from bs4 import BeautifulSoup


USER_AGENT = (
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
    "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0 Safari/537.36"
)
MAX_CHARS = 12000

ARTICLE_SELECTORS: dict[str, list[str]] = {
    "36kr.com": [".article-content", ".common-width", ".article", ".content"],
    "aljazeera.net": ["article", ".wysiwyg", ".article-p-wrapper", ".content"],
    "baidu.com": [".lemma-summary", ".J-lemma-content", ".para", ".article-content", "article", ".content"],
    "bbc.com": ["main article", "[data-component='text-block']", ".story-body", "article"],
    "bilibili.com": [".article-holder", ".read-article-holder", ".article-content", "article"],
    "bjnews.com.cn": [".content", ".article", ".main", "article"],
    "china.com.cn": [".article", ".content", ".main", "article"],
    "chinadaily.com.cn": [".article", "#Content", ".content", "article"],
    "cnr.cn": [".article", ".content", ".TRS_Editor", "article"],
    "cri.cn": [".article", ".content", ".main", "article"],
    "csdn.net": ["#content_views", ".blog-content-box", "article", ".content"],
    "cyol.com": [".article", ".content", ".main", "article"],
    "douban.com": [".article", "#link-report", ".indent", ".review-content", ".content", "main"],
    "factcheck.afp.com": [".article-entry", ".field--name-body", ".article-content", ".story-body", "article"],
    "factchecklab.org": [".entry-content", ".post-content", ".article-content", "article", ".content"],
    "factcheck.hkbu.edu.hk": [".entry-content", ".post-content", ".article-content", "article", ".content"],
    "gmw.cn": [".u-mainText", ".article", ".content", "#articleContent", "article"],
    "huanqiu.com": [".article", ".content", ".main", "article"],
    "huxiu.com": [".article-content-wrap", ".article-content", ".content", "article"],
    "ifeng.com": [".main_content", ".article", ".content", "#main_content", "article"],
    "microsoft.com": ["main", "article", ".content"],
    "mofcom.gov.cn": [".art-con", ".article", ".content", "article"],
    "mp.weixin.qq.com": ["#js_content", ".rich_media_content", ".article-content", "article"],
    "mygopen.com": [".td-post-content", ".entry-content", ".post-content", ".article-content", "article"],
    "people.com": ["article", ".article", ".content", ".story-body"],
    "people.com.cn": [".rm_txt_con", "#rwb_zw", ".box_con", "article", ".article"],
    "xinhuanet.com": [".main", ".article", "#detail", ".content", "#p-detail"],
    "news.cn": [".main", ".article", "#detail", ".content", "#p-detail"],
    "gov.cn": [".pages_content", ".article", "#UCAP-CONTENT", ".content", "article"],
    "chinanews.com.cn": [".left_zw", ".content", ".article", "#cont_1_1_2"],
    "cctv.com": ["#content_area", ".content_area", ".cnt_bd", ".text_area", ".article", ".cnt_bd p", "article"],
    "thepaper.cn": [".news_txt", ".newscontent", ".article__content", ".index_cententWrap"],
    "new.qq.com": [".content-article", ".article-content", "#article_body", ".rich_media_content", "article"],
    "fact.qq.com": [".content-article", ".article-content", "#article_body", ".rich_media_content", "article"],
    "163.com": [".post_body", ".post_content", ".article-content", ".content", "article"],
    "sina.com.cn": ["#article", "#artibody", "#article_content", ".article-content", ".article", ".main-content"],
    "sohu.com": ["article", "#mp-editor", ".article", ".article-content", ".text", ".main-content", ".content"],
    "guancha.cn": [".content", ".article", ".main"],
    "jiemian.com": [".article-content", ".article-main", ".content"],
    "qstheory.cn": [".content", ".article", ".main", "article"],
    "scdaily.cn": [".article", ".content", ".main", "article"],
    "scdaily.com": [".article", ".content", ".main", "article"],
    "sogou.com": [".abstract", ".lemma_content", ".content", "article"],
    "stats.gov.cn": [".TRS_Editor", ".article", ".content", "article"],
    "taiwanfactcheck.org.tw": [".entry-content", ".post-content", ".article-content", "article", ".content"],
    "tfc-taiwan.org.tw": [".entry-content", ".post-content", ".article-content", "article", ".content"],
    "un.org": [".field--name-body", "article", ".content", "main"],
    "who.int": [".sf_colsIn", "article", "main", ".content"],
    "wikiwand.com": ["article", ".content", "main"],
    "youth.cn": [".article", ".content", ".main", "article"],
    "zhihu.com": [".Post-RichText", ".RichContent-inner", ".QuestionRichText", ".ztext", "article"],
    "toutiao.com": [".article-content", ".syl-article-base", "article", ".content"],
    "ixigua.com": [".article-content", "article", ".content"],
    "kuaishou.com": [".video-info", ".content", "article"],
    "douyin.com": [".note-content", ".video-info", ".content", "article"],
    "mbd.baidu.com": [".article-content", ".index-module_articleWrap", ".bjh-p", "article", ".content"],
    "baijiahao.baidu.com": [".article-content", ".index-module_articleWrap", ".bjh-p", "article", ".content"],
}

NOISE_PATTERNS = re.compile(
    r"(责任编辑|版权声明|免责声明|相关阅读|相关推荐|相关新闻|阅读排行榜|图片新闻|视频新闻|打开APP|客户端|"
    r"扫码|分享|收藏|登录|注册|广告|新浪新闻|新闻中心|新浪政务|热搜时代|加载中|点击加载更多|"
    r"联系我们|产品答疑|招聘信息|网站律师|SINA English|举报邮箱|版权所有|"
    r"上一页|下一页|返回|更多精彩|微信|微博|抖音|快手)"
)


@dataclass(frozen=True)
class ScrapedArticle:
    url: str
    title: str
    content: str
    site: str
    source: str = "web"
    description: str = ""
    publish_time: str = ""
    author: str = ""
    comments: tuple[str, ...] = ()
    social_stats: dict[str, float] | None = None
    images: tuple[str, ...] = ()

    def to_dict(self) -> dict[str, Any]:
        data = asdict(self)
        data["images"] = list(self.images)
        data["comments"] = list(self.comments)
        data["social_stats"] = self.social_stats or default_social_stats()
        return data


def scrape_article(url: str, timeout: int = 12) -> ScrapedArticle:
    clean_url = url.strip()
    if not re.match(r"^https?://", clean_url, flags=re.I):
        raise ValueError("URL must start with http:// or https://")
    if is_weibo_detail_url(clean_url):
        return scrape_weibo_detail(clean_url, timeout=timeout)

    response = requests.get(
        clean_url,
        headers={
            "User-Agent": USER_AGENT,
            "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
            "Accept-Language": "zh-CN,zh;q=0.9,en;q=0.7",
            "Accept-Encoding": "gzip, deflate",
        },
        timeout=(min(3.0, timeout), timeout),
    )
    if response.status_code in {401, 403, 429}:
        raise ValueError(f"目标网站拒绝普通抓取请求（HTTP {response.status_code}），可能需要登录、验证码或浏览器环境。")
    response.raise_for_status()
    html = decode_response(response)[:2_000_000]
    if is_security_page(html, response.url or clean_url):
        raise ValueError("目标网站返回了安全验证/验证码页面，当前普通抓取器无法获取正文。")
    if "<html" not in html[:1000].lower() and "<!doctype" not in html[:1000].lower():
        raise ValueError("The URL did not return an HTML page.")

    soup = BeautifulSoup(html, "html.parser")
    structured = extract_structured_data(soup, response.url or clean_url)
    author = extract_author(soup)
    comments = extract_comments(soup)
    social_stats = extract_social_stats(soup, comments)
    remove_unwanted_nodes(soup)
    site = normalized_host(response.url or clean_url)
    title = structured.get("title") or extract_title(soup)
    description = structured.get("description") or meta_content(soup, "description") or meta_property(soup, "og:description")
    publish_time = structured.get("publish_time") or extract_publish_time(soup)
    page_content = extract_content(soup, site)
    content = choose_article_content(structured.get("content") or "", page_content)
    images = dedupe([*structured.get("images", []), *extract_images(soup, response.url or clean_url)])
    return ScrapedArticle(
        url=response.url or clean_url,
        title=title[:300],
        content=content[:MAX_CHARS],
        site=site,
        description=normalize_space(description)[:500],
        publish_time=publish_time,
        author=author,
        comments=tuple(comments[:30]),
        social_stats=social_stats,
        images=tuple(images[:8]),
    )


def is_weibo_detail_url(url: str) -> bool:
    parsed = urlparse(url)
    host = parsed.netloc.lower()
    return host.endswith("weibo.cn") and re.search(r"/detail/\d+", parsed.path)


def scrape_weibo_detail(url: str, timeout: int = 12) -> ScrapedArticle:
    mid_match = re.search(r"/detail/(\d+)", urlparse(url).path)
    if not mid_match:
        raise ValueError("Could not find Weibo status id in URL.")
    mid = mid_match.group(1)
    headers = {
        "User-Agent": USER_AGENT,
        "Referer": url,
        "X-Requested-With": "XMLHttpRequest",
        "Accept": "application/json,text/plain,*/*",
    }
    status_resp = requests.get(f"https://m.weibo.cn/statuses/show?id={mid}", headers=headers, timeout=(min(3.0, timeout), timeout))
    status_resp.raise_for_status()
    status_json = status_resp.json()
    if int(status_json.get("ok", 0)) != 1:
        raise ValueError(f"Weibo status API returned ok={status_json.get('ok')}")
    status = status_json["data"]
    user = status.get("user") or {}
    content = html_to_text(str(status.get("text") or ""))
    author = normalize_space(str(user.get("screen_name") or ""))
    title = f"{author}：{content[:60]}" if author else content[:80]
    comments, comment_stats = fetch_weibo_comments(mid, headers, timeout)
    stats = default_social_stats()
    stats.update(
        {
            "posts_count": 1.0,
            "comments_count": float(status.get("comments_count") or len(comments)),
            "like_sum": parse_count(str(status.get("attitudes_count") or 0)),
            "repost_sum": parse_count(str(status.get("reposts_count") or 0)),
            "known_user_count": 1.0 + comment_stats["known_user_count"],
            "verified_user_count": (1.0 if user.get("verified") else 0.0) + comment_stats["verified_user_count"],
            "follower_sum": parse_count(str(user.get("followers_count") or 0)) + comment_stats["follower_sum"],
            "following_sum": parse_count(str(user.get("follow_count") or 0)) + comment_stats["following_sum"],
            "interaction_sum": parse_count(str(user.get("statuses_count") or 0)) + comment_stats["interaction_sum"],
        }
    )
    images = []
    for pic in status.get("pics") or []:
        large = pic.get("large") or {}
        image_url = large.get("url") or pic.get("url")
        if image_url:
            images.append(image_url)
    for key in ["original_pic", "bmiddle_pic", "thumbnail_pic"]:
        if status.get(key):
            images.append(status[key])
    return ScrapedArticle(
        url=url,
        title=title[:300],
        content=content[:MAX_CHARS],
        site="m.weibo.cn",
        source="weibo-api",
        description=content[:500],
        publish_time=str(status.get("created_at") or ""),
        author=author,
        comments=tuple(comments[:50]),
        social_stats=stats,
        images=tuple(dedupe(images)[:8]),
    )


def fetch_weibo_comments(mid: str, headers: dict[str, str], timeout: int) -> tuple[list[str], dict[str, float]]:
    url = f"https://m.weibo.cn/comments/hotflow?id={mid}&mid={mid}&max_id_type=0"
    try:
        response = requests.get(url, headers=headers, timeout=(min(3.0, timeout), min(timeout, 4.0)))
        response.raise_for_status()
        payload = response.json()
    except Exception:
        return [], {
            "known_user_count": 0.0,
            "verified_user_count": 0.0,
            "follower_sum": 0.0,
            "following_sum": 0.0,
            "interaction_sum": 0.0,
        }
    data = payload.get("data") or {}
    comments = []
    stats = {
        "known_user_count": 0.0,
        "verified_user_count": 0.0,
        "follower_sum": 0.0,
        "following_sum": 0.0,
        "interaction_sum": 0.0,
    }
    for item in data.get("data") or []:
        text = html_to_text(str(item.get("text") or ""))
        if is_useful_comment(text):
            comments.append(text)
        user = item.get("user") or {}
        if user:
            stats["known_user_count"] += 1.0
            stats["verified_user_count"] += 1.0 if user.get("verified") else 0.0
            stats["follower_sum"] += parse_count(str(user.get("followers_count") or 0))
            stats["following_sum"] += parse_count(str(user.get("follow_count") or 0))
            stats["interaction_sum"] += parse_count(str(user.get("statuses_count") or 0))
    return dedupe(comments), stats


def html_to_text(html: str) -> str:
    soup = BeautifulSoup(html, "html.parser")
    for img in soup.find_all("img"):
        alt = img.get("alt")
        img.replace_with(alt or "")
    return normalize_space(soup.get_text(" ", strip=True))


def remove_unwanted_nodes(soup: BeautifulSoup) -> None:
    for selector in [
        "script",
        "style",
        "noscript",
        "svg",
        "canvas",
        "iframe",
        "header",
        "footer",
        "nav",
        ".comment",
        ".comments",
        ".share",
        ".advert",
        ".ad",
        ".related",
        ".recommend",
    ]:
        for tag in soup.select(selector):
            tag.decompose()


def decode_response(response: requests.Response) -> str:
    content_type = response.headers.get("content-type", "")
    charset_match = re.search(r"charset=([\w.-]+)", content_type, flags=re.I)
    encodings = []
    if charset_match:
        encodings.append(charset_match.group(1))
    apparent = getattr(response, "apparent_encoding", None)
    if apparent:
        encodings.append(apparent)
    encodings.extend(["utf-8", "gb18030", "gbk"])
    tried = set()
    for encoding in encodings:
        normalized = str(encoding).lower()
        if not normalized or normalized in tried or normalized in {"iso-8859-1", "ascii"}:
            continue
        tried.add(normalized)
        try:
            text = response.content.decode(encoding, errors="replace")
        except LookupError:
            continue
        if not looks_mojibake(text[:2000]):
            return text
    return response.content.decode("utf-8", errors="replace")


def looks_mojibake(text: str) -> bool:
    if not text:
        return False
    bad = text.count("�") + text.count("å") + text.count("æ") + text.count("ç")
    chinese = len(re.findall(r"[\u4e00-\u9fff]", text))
    return bad > 8 and chinese < bad


def is_security_page(html: str, final_url: str) -> bool:
    soup = BeautifulSoup(html[:12000], "html.parser")
    title = normalize_space(soup.title.get_text(" ", strip=True) if soup.title else "").lower()
    sample = html[:2000].lower()
    final = final_url.lower()
    if any(marker in final for marker in ["captcha", "wappass.baidu.com/static/captcha", "verify"]):
        return True
    title_markers = ["安全验证", "访问验证", "百度安全验证", "captcha", "forbidden"]
    if any(marker.lower() in title for marker in title_markers):
        return True
    body_markers = ["请求存在异常", "please verify", "complete the security check"]
    return any(marker.lower() in sample for marker in body_markers)


def extract_structured_data(soup: BeautifulSoup, base_url: str) -> dict[str, Any]:
    result: dict[str, Any] = {"images": []}
    for node in soup.find_all("script", attrs={"type": "application/ld+json"}):
        raw = node.string or node.get_text("", strip=True)
        for item in iter_json_objects(raw):
            article = find_article_object(item)
            if not article:
                continue
            title = normalize_space(first_value(article, ["headline", "name", "title"]))
            body = clean_article_text(html_to_text(str(first_value(article, ["articleBody", "text"]))))
            if title and not result.get("title"):
                result["title"] = title[:300]
            if len(body) >= 80 and not result.get("content"):
                result["content"] = body[:MAX_CHARS]
            description = normalize_space(first_value(article, ["description", "summary"]))
            if description and not result.get("description"):
                result["description"] = description[:500]
            publish_time = normalize_space(first_value(article, ["datePublished", "dateCreated", "dateModified"]))
            if publish_time and not result.get("publish_time"):
                result["publish_time"] = publish_time[:80]
            for image in normalize_images(article.get("image"), base_url):
                result["images"].append(image)

    for script_id in ["__NEXT_DATA__", "__NUXT_DATA__", "__INITIAL_STATE__"]:
        node = soup.find("script", id=script_id)
        if not node:
            continue
        raw = node.string or node.get_text("", strip=True)
        for item in iter_json_objects(raw):
            text_candidates = []
            collect_text_candidates(item, text_candidates)
            for key, value in text_candidates:
                clean = clean_article_text(html_to_text(str(value)))
                if key in {"title", "headline"} and clean and not result.get("title"):
                    result["title"] = clean[:300]
                elif key in {"content", "articlecontent", "articlebody", "text"} and len(clean) >= 120 and not result.get("content"):
                    result["content"] = clean[:MAX_CHARS]
    result["images"] = dedupe(result.get("images", []))
    return result


def iter_json_objects(raw: str) -> list[Any]:
    raw = raw.strip()
    if not raw:
        return []
    try:
        data = json.loads(raw)
    except Exception:
        match = re.search(r"({.*})", raw, flags=re.S)
        if not match:
            return []
        try:
            data = json.loads(match.group(1))
        except Exception:
            return []
    return data if isinstance(data, list) else [data]


def find_article_object(data: Any) -> dict[str, Any] | None:
    if isinstance(data, dict):
        kind = data.get("@type") or data.get("type")
        if isinstance(kind, list):
            kind_text = " ".join(str(item) for item in kind).lower()
        else:
            kind_text = str(kind or "").lower()
        if any(token in kind_text for token in ["article", "newsarticle", "blogposting", "report"]):
            return data
        for value in data.values():
            found = find_article_object(value)
            if found:
                return found
    elif isinstance(data, list):
        for item in data:
            found = find_article_object(item)
            if found:
                return found
    return None


def first_value(data: dict[str, Any], keys: list[str]) -> str:
    for key in keys:
        value = data.get(key)
        if isinstance(value, dict):
            value = value.get("name") or value.get("@value") or value.get("text")
        if isinstance(value, list):
            value = next((item for item in value if item), "")
            if isinstance(value, dict):
                value = value.get("name") or value.get("@value") or value.get("text")
        if value:
            return str(value)
    return ""


def normalize_images(value: Any, base_url: str) -> list[str]:
    images: list[str] = []
    if isinstance(value, str):
        images.append(urljoin(base_url, value))
    elif isinstance(value, dict):
        for key in ["url", "contentUrl"]:
            if value.get(key):
                images.append(urljoin(base_url, str(value[key])))
    elif isinstance(value, list):
        for item in value:
            images.extend(normalize_images(item, base_url))
    return [image for image in dedupe(images) if is_likely_article_image(image)]


def collect_text_candidates(data: Any, out: list[tuple[str, Any]], depth: int = 0) -> None:
    if depth > 8:
        return
    if isinstance(data, dict):
        for key, value in data.items():
            normalized = re.sub(r"[^a-z]", "", str(key).lower())
            if normalized in {"title", "headline", "content", "articlecontent", "articlebody", "text"} and isinstance(value, str):
                out.append((normalized, value))
            elif isinstance(value, (dict, list)):
                collect_text_candidates(value, out, depth + 1)
    elif isinstance(data, list):
        for item in data[:200]:
            collect_text_candidates(item, out, depth + 1)


def extract_title(soup: BeautifulSoup) -> str:
    for value in [
        meta_property(soup, "og:title"),
        meta_content(soup, "twitter:title"),
        text_of_first(soup, ["h1", ".title", "#title"]),
        soup.title.get_text(" ", strip=True) if soup.title else "",
    ]:
        clean = normalize_space(value)
        if clean:
            return re.split(r"[_|-]\s*", clean)[0].strip() or clean
    return ""


def extract_content(soup: BeautifulSoup, host: str) -> str:
    candidates = []
    for index, selector in enumerate(selectors_for(host)):
        for node in soup.select(selector):
            text = clean_article_text(node.get_text("\n", strip=True))
            if len(text) >= 80:
                if index <= 1 and len(text) >= 300 and score_text(text) >= 500:
                    return text
                candidates.append((score_text(text, bonus=max(80, 420 - index * 60)), text))

    for node in soup.find_all(["article", "main", "section", "div"], limit=800):
        text = clean_article_text(node.get_text("\n", strip=True))
        if len(text) < 120:
            continue
        candidates.append((score_text(text), text))

    if not candidates:
        text = clean_article_text(soup.get_text("\n", strip=True))
        if len(text) < 50:
            raise ValueError("Could not extract enough article text from this page.")
        return text

    candidates.sort(key=lambda item: item[0], reverse=True)
    return candidates[0][1]


def choose_article_content(structured_content: str, page_content: str) -> str:
    structured = clean_article_text(structured_content)
    page = clean_article_text(page_content)
    if not structured:
        return page
    if not page:
        return structured
    structured_is_summary = len(structured) < 300 or re.search(r"(\.\.\.|…)\s*$", structured)
    page_is_much_longer = len(page) >= len(structured) * 2 and len(page) >= 300
    if structured_is_summary and page_is_much_longer:
        return page
    return structured if score_text(structured) >= score_text(page) else page


def clean_article_text(text: str) -> str:
    lines = []
    seen = set()
    for raw in text.splitlines():
        line = normalize_space(raw)
        if len(line) < 2:
            continue
        if NOISE_PATTERNS.search(line) and len(line) < 80:
            continue
        if line in seen:
            continue
        seen.add(line)
        lines.append(line)
    return "\n".join(lines)


def score_text(text: str, bonus: int = 0) -> int:
    chinese_chars = len(re.findall(r"[\u4e00-\u9fff]", text))
    punctuation = len(re.findall(r"[。！？；，、]", text))
    paragraphs = text.count("\n")
    noise_penalty = len(NOISE_PATTERNS.findall(text)) * 80
    return chinese_chars + punctuation * 6 + paragraphs * 10 + bonus - noise_penalty


def extract_publish_time(soup: BeautifulSoup) -> str:
    for key in ["article:published_time", "pubdate", "publishdate", "date", "created"]:
        value = meta_property(soup, key) or meta_content(soup, key)
        if value:
            return normalize_space(value)[:80]
    text = soup.get_text(" ", strip=True)
    match = re.search(r"20\d{2}[-年/]\d{1,2}[-月/]\d{1,2}(?:\s+\d{1,2}:\d{2})?", text)
    return match.group(0) if match else ""


def extract_author(soup: BeautifulSoup) -> str:
    for key in ["author", "article:author", "og:article:author"]:
        value = meta_content(soup, key) or meta_property(soup, key)
        if value:
            return normalize_space(value)[:120]
    for selector in [
        ".author",
        ".source",
        ".article-source",
        ".media_name",
        "[class*='author']",
        "[class*='source']",
    ]:
        node = soup.select_one(selector)
        if node:
            text = normalize_space(node.get_text(" ", strip=True))
            text = re.sub(r"^(来源|作者|编辑|责任编辑)[:：]\s*", "", text)
            if 1 < len(text) <= 120:
                return text
    return ""


def extract_comments(soup: BeautifulSoup) -> list[str]:
    comments: list[str] = []
    selectors = [
        ".comment",
        ".comments li",
        ".comment-item",
        ".comment-content",
        ".reply-content",
    ]
    for selector in selectors:
        for node in soup.select(selector)[:80]:
            text = clean_comment_text(node.get_text(" ", strip=True))
            if is_useful_comment(text):
                comments.append(text)
    return dedupe(comments)[:50]


def clean_comment_text(text: str) -> str:
    text = normalize_space(text)
    text = re.sub(r"(点赞|回复|举报|分享|展开|收起)\s*", " ", text)
    text = re.sub(r"\d{4}[-/年]\d{1,2}[-/月]\d{1,2}.*$", "", text)
    return normalize_space(text)


def is_useful_comment(text: str) -> bool:
    if len(text) < 4 or len(text) > 300:
        return False
    if re.search(r"(排行榜|阅读排行|热榜|热门新闻|相关新闻)", text):
        return False
    if NOISE_PATTERNS.search(text) and len(text) < 50:
        return False
    return bool(re.search(r"[\u4e00-\u9fffA-Za-z]", text))


def extract_social_stats(soup: BeautifulSoup, comments: list[str]) -> dict[str, float]:
    stats = default_social_stats()
    stats["comments_count"] = float(len(comments))
    page_text = soup.get_text(" ", strip=True)
    patterns = {
        "comments_count": [r"(?:评论|留言|跟帖)\s*[:：]?\s*([0-9,.万]+)"],
        "like_sum": [r"(?:点赞|赞|喜欢)\s*[:：]?\s*([0-9,.万]+)"],
        "repost_sum": [r"(?:转发|分享)\s*[:：]?\s*([0-9,.万]+)"],
    }
    for key, regexes in patterns.items():
        for pattern in regexes:
            match = re.search(pattern, page_text)
            if match:
                stats[key] = max(stats.get(key, 0.0), parse_count(match.group(1)))
                break
    return stats


def default_social_stats() -> dict[str, float]:
    return {
        "posts_count": 0.0,
        "comments_count": 0.0,
        "like_sum": 0.0,
        "comment_sum": 0.0,
        "repost_sum": 0.0,
        "known_user_count": 0.0,
        "verified_user_count": 0.0,
        "follower_sum": 0.0,
        "following_sum": 0.0,
        "interaction_sum": 0.0,
    }


def parse_count(value: str) -> float:
    clean = normalize_space(value).replace(",", "")
    multiplier = 1.0
    if clean.endswith("万"):
        multiplier = 10000.0
        clean = clean[:-1]
    try:
        return float(clean) * multiplier
    except ValueError:
        return 0.0


def extract_images(soup: BeautifulSoup, base_url: str) -> list[str]:
    images = []
    for value in [meta_property(soup, "og:image"), meta_content(soup, "twitter:image")]:
        if value:
            images.append(urljoin(base_url, value))
    for img in soup.find_all("img", limit=80):
        src = img.get("src") or img.get("data-src") or img.get("data-original")
        if src:
            images.append(urljoin(base_url, src))
    return [image for image in dedupe(images) if is_likely_article_image(image)]


def is_likely_article_image(url: str) -> bool:
    lowered = url.lower()
    bad_tokens = ["logo", "login", "avatar", "default", "icon", "sprite", "blank", "loading", "qr"]
    if any(token in lowered for token in bad_tokens):
        return False
    return lowered.startswith(("http://", "https://"))


def selectors_for(host: str) -> list[str]:
    matches = [
        (len(domain), selectors)
        for domain, selectors in ARTICLE_SELECTORS.items()
        if host == domain or host.endswith("." + domain)
    ]
    if matches:
        return max(matches, key=lambda item: item[0])[1]
    return ["article", "main", ".article", ".content", "#content", ".main"]


def normalized_host(url: str) -> str:
    host = urlparse(url).netloc.lower()
    return host[4:] if host.startswith("www.") else host


def normalize_space(text: str | None) -> str:
    return re.sub(r"\s+", " ", str(text or "")).strip()


def text_of_first(soup: BeautifulSoup, selectors: list[str]) -> str:
    for selector in selectors:
        node = soup.select_one(selector)
        if node:
            text = node.get_text(" ", strip=True)
            if text:
                return text
    return ""


def meta_content(soup: BeautifulSoup, name: str) -> str:
    node = soup.find("meta", attrs={"name": name})
    if not node:
        node = soup.find("meta", attrs={"itemprop": name})
    return str(node.get("content", "")) if node else ""


def meta_property(soup: BeautifulSoup, prop: str) -> str:
    node = soup.find("meta", attrs={"property": prop})
    return str(node.get("content", "")) if node else ""


def dedupe(values: list[str]) -> list[str]:
    result = []
    seen = set()
    for value in values:
        clean = value.strip()
        if not clean or clean in seen:
            continue
        seen.add(clean)
        result.append(clean)
    return result


def pretty_json(data: dict[str, Any]) -> str:
    return json.dumps(data, ensure_ascii=False, indent=2)
