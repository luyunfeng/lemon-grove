#!/usr/bin/env python3
"""抓取外部资料为纯文本（只读，不写库）。收录前先用它取原文，不用每个 Agent 各自试代理。

用法: python3 tools/fetch.py <URL>
路由（按域名选路径）:
  x.com / twitter.com     走 api.fxtwitter.com 镜像取推文、同作者串推、长文和引用（官方页面经默认代理不通）
  mp.weixin.qq.com        绕开环境代理直连（经代理会被拒）
  其他                    沿用环境里的代理设置
注意: 第三方镜像会间歇返回 404/500 或半截数据，脚本会重试几次；仍失败再当作不可用。图片和视频只给链接，不识别内容。
微信文章遇到验证码页会报错退出，此时让用户贴正文。
退出码: 成功 0，失败 1。
"""
import html
import http.client
import json
import re
import sys
import time
import urllib.error
import urllib.request
from urllib.parse import urlparse

UA = {"User-Agent": "Mozilla/5.0"}


def get(url, direct=False):
    handlers = [urllib.request.ProxyHandler({})] if direct else []
    opener = urllib.request.build_opener(*handlers)
    req = urllib.request.Request(url, headers=UA)
    with opener.open(req, timeout=20) as r:
        return r.read().decode("utf-8", "replace")


class BadRequest(RuntimeError):
    """接口明确拒绝这个请求（HTTP 400），重试没有意义。"""


def get_x(path, tries=5):
    """取 fxtwitter 接口的 JSON。镜像对存在的内容也会偶发 404/500 或截断响应，所以都重试。"""
    for i in range(tries):
        try:
            data = json.loads(get("https://api.fxtwitter.com" + path))
            if data.get("code", 200) == 200:
                return data
            err = f"code {data.get('code')}"
        except urllib.error.HTTPError as e:
            if e.code == 400:
                raise BadRequest(f"fxtwitter {path} 返回 400，帖子可能不存在，请检查链接") from e
            err = e
        except (OSError, http.client.HTTPException, ValueError) as e:
            err = e
        if i < tries - 1:
            time.sleep(1 + i)
    raise RuntimeError(f"fxtwitter {path} 重试 {tries} 次仍失败，内容可能不存在，也可能是镜像临时故障: {err}")


def render_article(a):
    """把 X 长文的 Draft.js 结构转成 Markdown；不认识的内容块留标记，不静默丢掉。"""
    content = a.get("content") or {}
    emap = content.get("entityMap") or {}
    pairs = emap.items() if isinstance(emap, dict) else ((e["key"], e["value"]) for e in emap)
    entities = {str(k): v for k, v in pairs}
    media = {str(m.get("media_id")): m.get("media_info") or {} for m in a.get("media_entities") or []}

    def image(info):
        url = info.get("original_img_url") or (info.get("preview_image") or {}).get("original_img_url") or "无链接"
        kind = "图片" if info.get("__typename") == "ApiImage" else "视频"
        return f"[{kind}: {url}" + (f" 说明: {info['alt_text']}" if info.get("alt_text") else "") + "]"

    def atomic(ent):
        kind, data = ent.get("type"), ent.get("data") or {}
        if kind == "MEDIA":
            return "\n".join(image(media.get(str(i.get("mediaId")), {})) for i in data.get("mediaItems") or [])
        if kind == "MARKDOWN":
            return data.get("markdown", "")
        if kind == "TWEET":
            return f"[嵌入推文: https://x.com/i/status/{data.get('tweetId')}]"
        if kind == "DIVIDER":
            return "---"
        return f"[未识别的内容块 {kind}: {json.dumps(data, ensure_ascii=False)}]"

    prefix = {"header-one": "# ", "header-two": "## ", "header-three": "### ",
              "unordered-list-item": "- ", "blockquote": "> "}
    out, n = [f"# {a.get('title', '')}"], 0
    for b in content.get("blocks") or []:
        kind, text = b.get("type"), b.get("text", "")
        refs = [(r, entities.get(str(r["key"]), {})) for r in b.get("entityRanges") or []]
        n = n + 1 if kind == "ordered-list-item" else 0
        if kind == "atomic":
            out += [atomic(ent) for _, ent in refs]
            continue
        if not text.strip():
            continue
        raw = text.encode("utf-16-le")  # 偏移按 UTF-16 计，直接切 str 遇到 emoji 会错位
        for r, ent in sorted(refs, key=lambda x: -x[0]["offset"]):
            url = (ent.get("data") or {}).get("url")
            end = 2 * (r["offset"] + r["length"])
            if url and url not in text:
                raw = raw[:end] + f" ({url})".encode("utf-16-le") + raw[end:]
        out.append((f"{n}. " if n else prefix.get(kind, "")) + raw.decode("utf-16-le"))
    if len(out) == 1:
        out.append("[没取到长文正文，只有摘要] " + a.get("preview_text", ""))
    return "\n\n".join(out)


def render_tweet(t):
    if t.get("type") == "tombstone":  # 已删除、受限，或引用嵌套太深没有展开
        return f"[没取到这条推文: {t.get('url')}]"
    out = [t.get("text", "")]
    if t.get("article"):
        out.append(render_article(t["article"]))
    for m in (t.get("media") or {}).get("all") or []:
        alt = m.get("altText") or m.get("alt_text")
        out.append(f"[{'图片' if m.get('type') == 'photo' else '视频'}: {m.get('url')}" + (f" 说明: {alt}" if alt else "") + "]")
    q = t.get("quote")
    if q:
        who = (q.get("author") or {}).get("screen_name")
        out.append("引用" + (f" @{who} {q.get('url')}" if who else "") + ": " + render_tweet(q))
    return "\n\n".join(x for x in out if x)


def fetch_x(u):
    m = re.search(r"/([^/]+)/status/(\d+)", u.path)
    if not m:
        raise SystemExit("不是推文链接: 需要 /<用户>/status/<id>")
    try:
        data = get_x(f"/2/thread/{m.group(2)}")
        tweets = data.get("thread") or [data["status"]]
    except BadRequest:
        raise
    except RuntimeError as e:
        print(f"警告: 串推接口不可用，只取到单条，可能缺后续: {e}", file=sys.stderr)
        tweets = [get_x(f"/{m.group(1)}/status/{m.group(2)}")["tweet"]]
    a = tweets[0]["author"]
    parts = [render_tweet(t) for t in tweets]
    if len(parts) > 1:
        parts = [f"[{i}/{len(parts)}] {p}" for i, p in enumerate(parts, 1)]
    return "\n\n".join([f"{a['name']} (@{a['screen_name']})"] + parts)


def fetch_wechat(url):
    page = get(url, direct=True)
    body = re.search(r'id="js_content"[^>]*>(.*?)</div>\s*<script', page, re.S)
    if not body:
        raise SystemExit("没取到正文（可能是验证码页或链接失效）")
    title = re.search(r'og:title"\s+content="([^"]*)"', page)
    text = re.sub(r"<(br|/p|/section|/h\d)[^>]*>", "\n", body.group(1))
    text = html.unescape(re.sub(r"<[^>]+>", "", text))
    text = re.sub(r"\n\s*\n+", "\n\n", text).strip()
    return (html.unescape(title.group(1)) + "\n\n" if title else "") + text


def main():
    if len(sys.argv) != 2:
        raise SystemExit(__doc__)
    url = sys.argv[1]
    u = urlparse(url)
    host = (u.hostname or "").lower()
    try:
        if host in ("x.com", "twitter.com", "www.x.com", "www.twitter.com"):
            print(fetch_x(u))
        elif host == "mp.weixin.qq.com":
            print(fetch_wechat(url))
        else:
            print(get(url))
    except SystemExit:
        raise
    except Exception as e:
        print(f"抓取失败: {e}", file=sys.stderr)
        sys.exit(1)


if __name__ == "__main__":
    main()
