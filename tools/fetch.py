#!/usr/bin/env python3
"""抓取外部资料为纯文本（只读，不写库）。收录前先用它取原文，不用每个 Agent 各自试代理。

用法: python3 tools/fetch.py <URL>
路由（按域名选路径）:
  x.com / twitter.com     走 api.fxtwitter.com 镜像取推文正文（官方页面经默认代理不通）
  mp.weixin.qq.com        绕开环境代理直连（经代理会被拒）
  其他                    沿用环境里的代理设置
注意: 第三方镜像可能失效；微信文章遇到验证码页会报错退出，此时让用户贴正文。
退出码: 成功 0，失败 1。
"""
import html
import json
import re
import sys
import urllib.request
from urllib.parse import urlparse

UA = {"User-Agent": "Mozilla/5.0"}


def get(url, direct=False):
    handlers = [urllib.request.ProxyHandler({})] if direct else []
    opener = urllib.request.build_opener(*handlers)
    req = urllib.request.Request(url, headers=UA)
    with opener.open(req, timeout=20) as r:
        return r.read().decode("utf-8", "replace")


def fetch_x(u):
    m = re.search(r"/([^/]+)/status/(\d+)", u.path)
    if not m:
        raise SystemExit("不是推文链接: 需要 /<用户>/status/<id>")
    data = json.loads(get(f"https://api.fxtwitter.com/{m.group(1)}/status/{m.group(2)}"))
    t = data["tweet"]
    out = [f"{t['author']['name']} (@{t['author']['screen_name']})", "", t.get("text", "")]
    if t.get("article"):
        out += ["", json.dumps(t["article"], ensure_ascii=False)]
    if t.get("quote"):
        out += ["", "引用: " + t["quote"].get("text", "")]
    return "\n".join(out)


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
