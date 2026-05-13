#!/usr/bin/env python3
"""
reddit_scraper.py - Reddit 选品信号抓取脚本（支持 requests + Playwright 双模式）

用法：
  python reddit_scraper.py --config configs/your_config.json
  python reddit_scraper.py --config configs/your_config.json --method playwright

抓取模式（--method）：
  auto      优先 requests，失败自动切换 Playwright（默认）
  requests  仅用 requests（速度快，但易被封）
  playwright 仅用 Playwright（慢但稳定，绕过反爬）

输出：
  reports/raw_<task_name>_<date>.json
"""

import argparse
import json
import os
import sys
import time
import urllib.request
import urllib.parse
import urllib.error
from datetime import datetime
from pathlib import Path

HEADERS = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36"
}

# ─────────────────────────────────────────────
# 工具函数
# ─────────────────────────────────────────────

def normalize_quote(text: str) -> str:
    import re
    s = text.lower()
    s = re.sub(r"[^\w\s]", " ", s)
    s = re.sub(r"\s+", " ", s).strip()
    return s


def load_config(config_path: str) -> dict:
    with open(config_path, "r", encoding="utf-8") as f:
        return json.load(f)


def save_raw_data(signals: list, config: dict, output_path: str = None) -> str:
    task_name = config["task_name"]
    date_str = datetime.now().strftime("%Y%m%d")
    reports_dir = Path(__file__).parent.parent / "reports"
    reports_dir.mkdir(exist_ok=True)
    if output_path is None:
        output_path = str(reports_dir / f"raw_{task_name}_{date_str}.json")
    with open(output_path, "w", encoding="utf-8") as f:
        json.dump({
            "meta": {
                "task_name": task_name,
                "scraped_at": datetime.now().isoformat(),
                "signal_count": len(signals),
                "method": config.get("_method", "auto"),
            },
            "signals": signals,
        }, f, ensure_ascii=False, indent=2)
    print(f"  [保存] {output_path}")
    return output_path


# ─────────────────────────────────────────────
# Method 1: requests（优先，速度快）
# ─────────────────────────────────────────────

def fetch_json_requests(url: str, timeout: int = 15) -> dict | None:
    req = urllib.request.Request(url, headers=HEADERS)
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            return json.loads(resp.read().decode("utf-8"))
    except Exception:
        return None


def search_subreddit_requests(subreddit: str, keyword: str,
                              limit: int = 50, time_filter: str = "month") -> list[dict]:
    encoded_kw = urllib.parse.quote(keyword)
    url = (
        f"https://old.reddit.com/r/{subreddit}/search.json"
        f"?q={encoded_kw}&sort=new&t={time_filter}&limit={limit}&raw_json=1"
    )
    data = fetch_json_requests(url)
    if not data or "data" not in data:
        return []
    results = []
    for post in data["data"].get("children", []):
        p = post["data"]
        results.append({
            "type": "post",
            "id": p.get("id"),
            "subreddit": subreddit,
            "title": p.get("title", ""),
            "selftext": p.get("selftext", ""),
            "author": p.get("author", ""),
            "created_utc": p.get("created_utc"),
            "score": p.get("score"),
            "num_comments": p.get("num_comments"),
            "permalink": p.get("permalink", ""),
            "url": "https://reddit.com" + p.get("permalink", ""),
            "keyword_matched": keyword,
            "keyword_bucket": "",
        })
    return results


# ─────────────────────────────────────────────
# Method 2: Playwright（稳定，绕过反爬）
# ─────────────────────────────────────────────

def search_subreddit_playwright(subreddit: str, keyword: str,
                                limit: int = 50, time_filter: str = "month") -> list[dict]:
    """用 Playwright 通过 old.reddit.com 抓取搜索结果（HTML解析）"""
    try:
        from playwright.sync_api import sync_playwright
    except ImportError:
        print("  [错误] playwright 未安装，请运行: pip install playwright")
        return []

    encoded_kw = urllib.parse.quote(keyword)
    url = (
        f"https://old.reddit.com/r/{subreddit}/search/"
        f"?q={encoded_kw}&sort=new&t={time_filter}&limit={limit}"
    )

    results = []
    try:
        with sync_playwright() as p:
            browser = p.chromium.launch(headless=True)
            page = browser.new_page(user_agent=HEADERS["User-Agent"])
            page.goto(url, timeout=30000)
            page.wait_for_timeout(3000)

            # 解析搜索结果（old.reddit.com HTML 结构）
            posts = page.query_selector_all("div.search-result")
            for post in posts[:limit]:
                try:
                    title_el = post.query_selector("a.search-title")
                    title = title_el.inner_text() if title_el else ""
                    href = title_el.get_attribute("href") if title_el else ""
                    # 相对路径转绝对
                    if href and href.startswith("/r/"):
                        href = "https://old.reddit.com" + href

                    selftext_el = post.query_selector("div.usertext-body")
                    selftext = selftext_el.inner_text() if selftext_el else ""

                    score_el = post.query_selector("div.score div.unvoted")
                    score = score_el.inner_text() if score_el else "0"

                    results.append({
                        "type": "post",
                        "id": href.split("/")[-2] if href else "",
                        "subreddit": subreddit,
                        "title": title,
                        "selftext": selftext,
                        "author": "",
                        "created_utc": "",
                        "score": score,
                        "num_comments": 0,
                        "permalink": href.replace("https://old.reddit.com", ""),
                        "url": href,
                        "keyword_matched": keyword,
                        "keyword_bucket": "",
                    })
                except Exception:
                    continue
            browser.close()
    except Exception as e:
        print(f"  [Playwright错误] {e}")
        return []

    print(f"  Playwright 抓到 {len(results)} 条（r/{subreddit}, {keyword}）")
    return results


# ─────────────────────────────────────────────
# 统一抓取调度
# ─────────────────────────────────────────────

def search_subreddit(subreddit: str, keyword: str, method: str,
                     limit: int = 50, time_filter: str = "month") -> list[dict]:
    print(f"  搜索 r/{subreddit} [{method}] 关键词: {keyword}")
    results = []

    if method in ("auto", "requests"):
        results = search_subreddit_requests(subreddit, keyword, limit, time_filter)
        if results:
            return results
        print("  [auto] requests 未获数据，切换 Playwright...")

    if method in ("auto", "playwright"):
        results = search_subreddit_playwright(subreddit, keyword, limit, time_filter)

    return results


def fetch_comments_requests(subreddit: str, post_id: str, limit: int = 50) -> list[dict]:
    url = f"https://old.reddit.com/r/{subreddit}/comments/{post_id}.json?limit={limit}&raw_json=1"
    req = urllib.request.Request(url, headers=HEADERS)
    try:
        with urllib.request.urlopen(req, timeout=15) as resp:
            data = json.loads(resp.read().decode("utf-8"))
            comments = []
            if len(data) >= 2:
                for c in data[1]["data"].get("children", []):
                    cd = c.get("data", {})
                    if cd.get("body") and cd.get("body") != "[deleted]":
                        comments.append({
                            "type": "comment",
                            "id": cd.get("id"),
                            "author": cd.get("author", ""),
                            "body": cd.get("body", "")[:300],
                            "score": cd.get("score"),
                        })
            return comments
    except Exception:
        pass
    return []


def run_scrape(config: dict, method: str) -> list[dict]:
    task_name = config["task_name"]
    subreddits = config.get("subreddits", [])
    keyword_buckets = config.get("keyword_buckets", {})
    scrape_settings = config.get("scrape_settings", {})
    limit = scrape_settings.get("limit_per_subreddit", 30)
    time_filter = scrape_settings.get("time_filter", "month")
    include_comments = scrape_settings.get("include_comments", True)

    # 收集所有关键词
    all_keywords = []
    for bucket_name, keywords in keyword_buckets.items():
        if isinstance(keywords, list):
            all_keywords.extend([(bucket_name, kw) for kw in keywords])
        elif isinstance(keywords, str):
            all_keywords.append((bucket_name, keywords))

    print(f"[任务: {task_name}] 开始抓取 (mode={method})")
    print(f"  subreddits: {subreddits}")
    print(f"  关键词: {len(all_keywords)} 个")

    all_signals = []
    seen_ids = set()

    for subreddit in subreddits:
        for bucket_name, keyword in all_keywords:
            posts = search_subreddit(subreddit, keyword, method, limit, time_filter)
            time.sleep(1.5 if method == "requests" else 2.5)

            for post in posts:
                pid = post.get("id") or ""
                if not pid or pid in seen_ids:
                    continue
                seen_ids.add(pid)
                post["keyword_bucket"] = bucket_name
                post["exact_quote"] = (post.get("title", "") + " " + post.get("selftext", ""))[:400]
                post["normalized_quote"] = normalize_quote(post.get("exact_quote", ""))

                if include_comments and post.get("num_comments", 0) > 0:
                    comments = fetch_comments_requests(subreddit, pid, 50)
                    post["comments"] = comments
                    time.sleep(0.8)
                else:
                    post["comments"] = []

                all_signals.append(post)

    print(f"[任务: {task_name}] 抓取完成，共 {len(all_signals)} 条信号")
    return all_signals


# ─────────────────────────────────────────────
# 主程序
# ─────────────────────────────────────────────

def main():
    parser = argparse.ArgumentParser(description="Reddit 选品信号抓取 (requests + Playwright)")
    parser.add_argument("--config", required=True, help="监控配置文件路径 (JSON)")
    parser.add_argument(
        "--method",
        choices=["auto", "requests", "playwright"],
        default="auto",
        help="抓取模式 (默认: auto=优先requests，失败切Playwright)",
    )
    args = parser.parse_args()

    config_path = Path(args.config)
    if not config_path.exists():
        print(f"[错误] 配置文件不存在: {config_path}")
        sys.exit(1)

    config = load_config(str(config_path))
    config["_method"] = args.method
    config["_config_abs_path"] = str(config_path.resolve())

    signals = run_scrape(config, args.method)
    output_path = save_raw_data(signals, config)

    print(f"\n[完成] 原始数据: {output_path}")
    print(f"[下一步] 运行 AI 分析:")
    print(f"  python scripts/analyze_signals.py --input \"{output_path}\" --config \"{args.config}\"")


if __name__ == "__main__":
    main()
