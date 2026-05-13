#!/usr/bin/env python3
"""
analyze_signals.py - Reddit 信号 AI 业务转译脚本

用法：
  python analyze_signals.py --input reports/raw_xxx.json --config configs/xxx.json

功能：
  1. 读取 reddit_scraper.py 输出的原始 JSON 数据
  2. 调用本地 Ollama (qwen2.5:7b) 对每个信号进行业务转译
  3. 将信号分类到五大业务落点
  4. 评估风险等级（🔴高 / 🟡中 / ⚪低）
  5. 生成 Markdown 报告，保存到 reports/report_xxx.md
  6. 更新长期记忆文件 memory/reddit_signals.md
"""

import argparse
import json
import os
import sys
import time
import urllib.request
import urllib.error
from datetime import datetime
from pathlib import Path
from collections import defaultdict

OLLAMA_URL = "http://localhost:11434/api/generate"
MODEL_NAME = "qwen2.5:7b"

# 业务落点定义
BUSINESS_FOCUS_LABELS = {
    "product_dev": "产品开发",
    "operations": "运营动作",
    "competitor": "竞品观察",
    "content": "内容动作",
    "review_risk": "差评预防",
}


def call_ollama(prompt: str, model: str = MODEL_NAME, max_retries: int = 2) -> str:
    """调用本地 Ollama API"""
    payload = json.dumps({
        "model": model,
        "prompt": prompt,
        "stream": False,
        "options": {"temperature": 0.3, "num_ctx": 2048}
    }).encode("utf-8")

    req = urllib.request.Request(
        OLLAMA_URL,
        data=payload,
        headers={"Content-Type": "application/json"},
        method="POST"
    )

    for attempt in range(max_retries + 1):
        try:
            with urllib.request.urlopen(req, timeout=60) as resp:
                result = json.loads(resp.read().decode("utf-8"))
                return result.get("response", "").strip()
        except Exception as e:
            if attempt < max_retries:
                print(f"  [Ollama调用失败] {e}，重试 {attempt+1}/{max_retries}...")
                time.sleep(3)
            else:
                print(f"  [Ollama不可用] {e}，使用规则分析")
                return ""


def analyze_signal_with_ai(signal: dict, config: dict) -> dict:
    """用 AI 对单条信号进行业务转译"""
    title = signal.get("title", "")
    selftext = signal.get("selftext", "")
    comments = signal.get("comments", [])[:5]  # 取前5条评论
    keyword_bucket = signal.get("keyword_bucket", "")
    subreddit = signal.get("subreddit", "")

    # 组装用户原声
    exact_quote = title
    if selftext:
        exact_quote += " | " + selftext[:300]

    comment_quotes = []
    for c in comments[:3]:
        body = c.get("body", "")[:200]
        if body:
            comment_quotes.append(body)

    comments_text = "\n".join(f"- {q}" for q in comment_quotes) if comment_quotes else "（无评论）"

    prompt = f"""你是一个跨境电商选品分析师，专做亚马逊汽配售后市场。
以下是 Reddit 用户讨论内容，请进行业务转译分析。

## 监控目标
{config.get('objective', '')}

## Reddit 讨论内容
- Subreddit: r/{subreddit}
- 关键词桶: {keyword_bucket}
- 标题: {title}
- 正文: {selftext[:300]}
- 热门评论:
{comments_text}

## 分析要求
请按以下格式输出（不要输出其他内容）：

业务落点: [product_dev/operations/competitor/content/review_risk 中最相关的一个]
风险等级: [高/中/低]
业务判断: [100字以内，说明这条信号对业务的意义]
建议动作: [具体可执行的动作，如：验证XXX零件的市场需求、优化Listing中XXX描述、在FAQ中补充XXX说明]
用户原声摘要: [保留用户原话中最有价值的一句话]

只输出分析结果的 JSON 格式：
{{"focus": "xxx", "risk": "高/中/低", "judgement": "xxx", "action": "xxx", "quote": "xxx"}}
"""

    ai_response = call_ollama(prompt)

    # 解析 AI 返回（尝试提取 JSON）
    result = {
        "focus": "review_risk",
        "risk": "中",
        "judgement": "",
        "action": "",
        "quote": exact_quote[:150],
    }

    if ai_response:
        # 尝试从 AI 回复中提取 JSON
        try:
            # 找 JSON 片段
            start = ai_response.find("{")
            end = ai_response.rfind("}") + 1
            if start != -1 and end > start:
                parsed = json.loads(ai_response[start:end])
                result["focus"] = parsed.get("focus", result["focus"])
                result["risk"] = parsed.get("risk", result["risk"])
                result["judgement"] = parsed.get("judgement", "")
                result["action"] = parsed.get("action", "")
                result["quote"] = parsed.get("quote", result["quote"])
        except Exception:
            # AI 返回解析失败，使用规则分析兜底
            result = rule_based_analysis(signal, config)
    else:
        result = rule_based_analysis(signal, config)

    return result


def rule_based_analysis(signal: dict, config: dict) -> dict:
    """规则兜底分析（当 Ollama 不可用时）"""
    title = signal.get("title", "").lower()
    selftext = signal.get("selftext", "").lower()
    text = title + " " + selftext

    # 风险等级判断
    high_risk_words = ["return", "refund", "broken", "failed", "waste", "junk", "doesn't work"]
    mid_risk_words = ["fit", "compatible", "install", "replace", "which", "recommend"]
    low_risk_words = ["review", "best", "top", "vs", "compare"]

    risk = "低"
    if any(w in text for w in high_risk_words):
        risk = "高"
    elif any(w in text for w in mid_risk_words):
        risk = "中"

    # 业务落点判断
    focus = "review_risk"
    if any(w in text for w in ["replace", "replacement", "which", "recommend"]):
        focus = "product_dev"
    if any(w in text for w in ["fit", "compatible", "install"]):
        focus = "operations"
    if any(w in text for w in ["better than", "worst", "best", "oem", "aftermarket"]):
        focus = "competitor"
    if any(w in text for w in ["how to", "why", "what is"]):
        focus = "content"
    if any(w in text for w in ["return", "refund", "broken", "failed", "doesn't"]):
        focus = "review_risk"

    quote = signal.get("title", "")[:150]

    return {
        "focus": focus,
        "risk": risk,
        "judgement": f"规则分析：检测到关键词，判断为{risk}风险信号，建议进一步人工确认。",
        "action": "人工复核此信号，结合供应链和竞品情况判断是否可执行。",
        "quote": quote,
    }


def deduplicate_signals(signals: list[dict]) -> list[dict]:
    """基于 normalized_quote 去重"""
    seen = set()
    deduped = []
    for s in signals:
        nq = s.get("normalized_quote", "")
        if nq and nq not in seen:
            seen.add(nq)
            deduped.append(s)
    return deduped


def run_analysis(input_path: str, config: dict) -> list[dict]:
    """执行完整分析流程"""
    with open(input_path, "r", encoding="utf-8") as f:
        raw = json.load(f)

    signals = raw.get("signals", [])
    print(f"[分析] 读取 {len(signals)} 条原始信号")

    signals = deduplicate_signals(signals)
    print(f"[分析] 去重后 {len(signals)} 条信号")

    analyzed = []
    for i, signal in enumerate(signals):
        print(f"  分析进度: {i+1}/{len(signals)} - {signal.get('title', '')[:50]}...")
        result = analyze_signal_with_ai(signal, config)
        signal["analysis"] = result
        analyzed.append(signal)
        time.sleep(0.5)  # 避免 Ollama 过载

    print(f"[分析] 完成，共分析 {len(analyzed)} 条信号")
    return analyzed


def generate_report(analyzed: list[dict], config: dict, input_path: str) -> str:
    """生成 Markdown 报告"""
    task_name = config["task_name"]
    date_str = datetime.now().strftime("%Y-%m-%d")
    time_str = datetime.now().isoformat()

    # 按风险等级分类
    high_risk = [s for s in analyzed if s.get("analysis", {}).get("risk") == "高"]
    mid_risk = [s for s in analyzed if s.get("analysis", {}).get("risk") == "中"]
    low_risk = [s for s in analyzed if s.get("analysis", {}).get("risk") == "低"]

    # 按业务落点分类
    by_focus = defaultdict(list)
    for s in analyzed:
        focus = s.get("analysis", {}).get("focus", "review_risk")
        by_focus[focus].append(s)

    lines = []
    lines.append(f"# Reddit 选品情报报告：{task_name}")
    lines.append(f"")
    lines.append(f"**生成时间：** {date_str}")
    lines.append(f"**监控周期：** 见原始数据")
    lines.append(f"**配置文件：** `{input_path}`")
    lines.append(f"")
    lines.append(f"## 摘要")
    lines.append(f"")
    lines.append(f"- 信号总数：{len(analyzed)} 条")
    lines.append(f"- 🔴 高风险信号：{len(high_risk)} 条")
    lines.append(f"- 🟡 中风险信号：{len(mid_risk)} 条")
    lines.append(f"- ⚪ 低风险信号：{len(low_risk)} 条")
    lines.append(f"")
    lines.append(f"## 信号详情")
    lines.append(f"")

    # 高风险优先展示
    for risk_label, risk_signals, emoji in [
        ("高风险信号 🔴", high_risk, "🔴"),
        ("中风险信号 🟡", mid_risk, "🟡"),
        ("低风险信号 ⚪", low_risk, "⚪"),
    ]:
        if not risk_signals:
            continue
        lines.append(f"### {risk_label}")
        lines.append(f"")
        for i, s in enumerate(risk_signals):
            analysis = s.get("analysis", {})
            focus_key = analysis.get("focus", "")
            focus_label = BUSINESS_FOCUS_LABELS.get(focus_key, focus_key)
            url = s.get("url", "")
            subreddit = s.get("subreddit", "")
            title = s.get("title", "")
            quote = analysis.get("quote", "")
            judgement = analysis.get("judgement", "")
            action = analysis.get("action", "")

            lines.append(f"#### 信号 #{i+1}：{title[:60]}")
            lines.append(f"- **来源：** r/{subreddit} | [原帖链接]({url})")
            lines.append(f"- **用户原声：** \"{quote}\"")
            lines.append(f"- **信号类型：** {focus_label}")
            lines.append(f"- **业务判断：** {judgement}")
            lines.append(f"- **建议动作：** {action}")
            lines.append(f"- **风险等级：** {emoji} {analysis.get('risk', '低')}")
            lines.append(f"")

    # 按业务落点汇总
    lines.append(f"## 按业务落点汇总")
    lines.append(f"")
    for focus_key, sigs in by_focus.items():
        focus_label = BUSINESS_FOCUS_LABELS.get(focus_key, focus_key)
        lines.append(f"### {focus_label}（{len(sigs)} 条）")
        for s in sigs[:3]:  # 每个分类最多展示3条
            lines.append(f"- {s.get('title', '')[:60]} — r/{s.get('subreddit', '')}")
        if len(sigs) > 3:
            lines.append(f"- ...还有 {len(sigs)-3} 条")
        lines.append(f"")

    lines.append(f"## 附录")
    lines.append(f"")
    lines.append(f"- **原始数据：** `{input_path}`")
    lines.append(f"- **配置文件：** `{config.get('_config_path', '')}`")
    lines.append(f"- **分析时间：** {time_str}")

    report_content = "\n".join(lines)

    # 保存报告
    reports_dir = Path(__file__).parent.parent / "reports"
    reports_dir.mkdir(exist_ok=True)
    date_file = datetime.now().strftime("%Y%m%d")
    report_path = reports_dir / f"report_{task_name}_{date_file}.md"

    with open(report_path, "w", encoding="utf-8") as f:
        f.write(report_content)

    print(f"[报告] 已保存: {report_path}")
    return str(report_path), report_content


def update_memory(analyzed: list[dict], config: dict, report_path: str):
    """更新长期记忆文件"""
    task_name = config["task_name"]
    memory_dir = Path(__file__).parent.parent / "memory"
    memory_dir.mkdir(exist_ok=True)
    memory_path = memory_dir / "reddit_signals.md"

    # 提取高价值和重复信号作为主题记忆
    high_value = [s for s in analyzed if s.get("analysis", {}).get("risk") in ["高", "中"]]

    if not high_value:
        return

    # 按关键词桶分组
    by_bucket = defaultdict(list)
    for s in high_value:
        bucket = s.get("keyword_bucket", "other")
        by_bucket[bucket].append(s)

    lines = []
    if not memory_path.exists():
        lines.append("# Reddit 信号长期记忆")
        lines.append("")
        lines.append("此文件记录重复出现和有价值的 Reddit 选品信号，用于跨周期对比。")
        lines.append("")

    for bucket, sigs in by_bucket.items():
        if len(sigs) < 2:
            continue  # 至少2条才升级为主题
        lines.append(f"## 主题：{bucket}")
        lines.append(f"")
        lines.append(f"- **首次发现：** {datetime.now().strftime('%Y-%m-%d')}")
        lines.append(f"- **信号次数：** {len(sigs)}")
        lines.append(f"- **相关配置：** {task_name}")
        lines.append(f"- **用户原声存档：**")
        for s in sigs[:5]:
            quote = s.get("analysis", {}).get("quote", s.get("title", ""))[:100]
            sub = s.get("subreddit", "")
            lines.append(f"  - \"{quote}\" — r/{sub}")
        lines.append(f"")

    if lines:
        with open(memory_path, "a", encoding="utf-8") as f:
            f.write("\n".join(lines) + "\n")
        print(f"[记忆] 已更新长期记忆: {memory_path}")


def main():
    parser = argparse.ArgumentParser(description="Reddit 信号 AI 业务转译")
    parser.add_argument("--input", required=True, help="原始数据 JSON 文件路径")
    parser.add_argument("--config", required=True, help="监控配置文件路径 (JSON)")
    args = parser.parse_args()

    input_path = Path(args.input)
    config_path = Path(args.config)

    if not input_path.exists():
        print(f"[错误] 输入文件不存在: {input_path}")
        sys.exit(1)
    if not config_path.exists():
        print(f"[错误] 配置文件不存在: {config_path}")
        sys.exit(1)

    config = json.load(open(config_path, "r", encoding="utf-8"))
    config["_config_path"] = str(config_path)

    analyzed = run_analysis(str(input_path), config)
    report_path, _ = generate_report(analyzed, config, str(input_path))
    update_memory(analyzed, config, report_path)

    print(f"\n[完成] 报告已生成: {report_path}")
    print(f"[下一步] 查看报告: cat {report_path}")


if __name__ == "__main__":
    main()
