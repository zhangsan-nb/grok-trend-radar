#!/usr/bin/env python3
"""grok-trend-radar — turn X chatter into a daily intelligence brief.

Uses the Grok API (xAI) with Live Search to scan X and the web for a topic,
then renders a structured Markdown briefing with sources.

Zero dependencies: Python 3.9+ standard library only.

Usage:
    export XAI_API_KEY="xai-..."
    python3 grok_radar.py "AI agents" "open source"
    python3 grok_radar.py --demo            # run with bundled sample data
    python3 grok_radar.py "新能源汽车" --lang zh --out brief.md
"""

from __future__ import annotations

import argparse
import json
import os
import sys
import urllib.request
import urllib.error
from datetime import datetime, timezone, timedelta

API_URL = "https://api.x.ai/v1/chat/completions"
DEFAULT_MODEL = "grok-4-latest"

PROMPTS = {
    "en": (
        "You are a trend analyst. Search X and the web for the latest discussion "
        "about \"{topic}\" from the last {days} days. Write a briefing section with:\n"
        "1. A one-line headline summary.\n"
        "2. 3-5 key developments as bullet points, each with the concrete facts "
        "(who, what, numbers) — no vague claims.\n"
        "3. A short 'Why it matters' paragraph.\n"
        "Cite sources inline as [n] matching the search results you used."
    ),
    "zh": (
        "你是一名趋势分析师。请搜索 X 和网络上最近 {days} 天关于「{topic}」的讨论，"
        "写一个简报小节，包含：\n"
        "1. 一句话标题式摘要。\n"
        "2. 3-5 条关键进展，用要点列出，每条写清具体事实（谁、做了什么、数字），不要空泛表述。\n"
        "3. 一小段「为什么重要」。\n"
        "在文中用 [n] 标注来源编号，与你实际使用的搜索结果对应。"
    ),
}

TITLES = {
    "en": ("# Grok Trend Radar — Daily Brief", "Generated", "## Sources"),
    "zh": ("# Grok 趋势雷达 — 每日简报", "生成时间", "## 来源"),
}


def call_grok(api_key: str, model: str, topic: str, days: int, lang: str) -> dict:
    """Call the Grok chat API with Live Search enabled; return the parsed JSON."""
    prompt = PROMPTS[lang].format(topic=topic, days=days)
    payload = {
        "model": model,
        "messages": [
            {"role": "system", "content": "You research topics with live search and write sourced briefings."},
            {"role": "user", "content": prompt},
        ],
        "search_parameters": {
            "mode": "on",
            "sources": [{"type": "x"}, {"type": "news"}, {"type": "web"}],
            "return_citations": True,
        },
        "temperature": 0.3,
    }
    req = urllib.request.Request(
        API_URL,
        data=json.dumps(payload).encode("utf-8"),
        headers={
            "Authorization": f"Bearer {api_key}",
            "Content-Type": "application/json",
        },
        method="POST",
    )
    try:
        with urllib.request.urlopen(req, timeout=120) as resp:
            return json.loads(resp.read().decode("utf-8"))
    except urllib.error.HTTPError as e:
        body = e.read().decode("utf-8", "replace")[:500]
        raise SystemExit(f"Grok API error {e.code}: {body}")
    except urllib.error.URLError as e:
        raise SystemExit(f"Network error calling Grok API: {e.reason}")


def extract_section(response: dict) -> tuple[str, list[str]]:
    """Pull the briefing text and citation URLs out of a chat completion."""
    choices = response.get("choices") or []
    text = ""
    if choices:
        text = (choices[0].get("message") or {}).get("content") or ""
    citations = response.get("citations") or []
    return text.strip(), [str(c) for c in citations]


def render_brief(sections: list[tuple[str, str, list[str]]], lang: str, days: int) -> str:
    title, generated, sources_title = TITLES[lang]
    now = datetime.now(timezone(timedelta(hours=8))).strftime("%Y-%m-%d %H:%M CST")
    lines = [title, "", f"{generated}: {now} · window: {days}d", ""]
    all_sources: list[str] = []
    for topic, text, citations in sections:
        lines.append(f"## {topic}")
        lines.append("")
        lines.append(text)
        lines.append("")
        for c in citations:
            if c not in all_sources:
                all_sources.append(c)
    if all_sources:
        lines.append(sources_title)
        lines.append("")
        for i, url in enumerate(all_sources, 1):
            lines.append(f"[{i}] {url}")
        lines.append("")
    return "\n".join(lines)


def load_demo() -> list[tuple[str, str, list[str]]]:
    here = os.path.dirname(os.path.abspath(__file__))
    with open(os.path.join(here, "sample_data.json"), encoding="utf-8") as f:
        data = json.load(f)
    return [(d["topic"], d["brief"], d.get("citations", [])) for d in data]


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="Turn X chatter into a daily intelligence brief with Grok Live Search.")
    ap.add_argument("topics", nargs="*", help="topics to scan, e.g. \"AI agents\"")
    ap.add_argument("--days", type=int, default=1, help="look-back window in days (default 1)")
    ap.add_argument("--lang", choices=["en", "zh"], default="en", help="briefing language (default en)")
    ap.add_argument("--model", default=DEFAULT_MODEL, help=f"Grok model (default {DEFAULT_MODEL})")
    ap.add_argument("--out", help="write the brief to this file instead of stdout")
    ap.add_argument("--demo", action="store_true", help="run offline with bundled sample data (no API key needed)")
    args = ap.parse_args(argv)

    if args.demo:
        sections = load_demo()
    else:
        if not args.topics:
            ap.error("give at least one topic, or use --demo")
        api_key = os.environ.get("XAI_API_KEY", "").strip()
        if not api_key:
            raise SystemExit("XAI_API_KEY is not set. Get a key at https://console.x.ai and export it, or run with --demo.")
        sections = []
        for topic in args.topics:
            resp = call_grok(api_key, args.model, topic, args.days, args.lang)
            text, citations = extract_section(resp)
            sections.append((topic, text, citations))

    brief = render_brief(sections, args.lang, args.days)
    if args.out:
        with open(args.out, "w", encoding="utf-8") as f:
            f.write(brief)
        print(f"Wrote {args.out}", file=sys.stderr)
    else:
        print(brief)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
