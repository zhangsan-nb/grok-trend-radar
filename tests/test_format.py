import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from grok_radar import extract_section, load_demo, render_brief


def test_extract_section():
    resp = {"choices": [{"message": {"content": " hello "}}], "citations": ["https://x.com/a"]}
    text, cites = extract_section(resp)
    assert text == "hello"
    assert cites == ["https://x.com/a"]


def test_extract_section_empty():
    text, cites = extract_section({})
    assert text == "" and cites == []


def test_demo_renders():
    sections = load_demo()
    assert sections, "sample_data.json must contain at least one topic"
    brief = render_brief(sections, "en", 1)
    assert brief.startswith("# Grok Trend Radar")
    assert "## Sources" in brief


def test_demo_renders_zh():
    sections = load_demo()
    brief = render_brief(sections, "zh", 1)
    assert "趋势雷达" in brief
