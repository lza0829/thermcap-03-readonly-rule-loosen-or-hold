"""前端对拍契约：缺保存钮 / 缺四格 / 缺读数控件时，未写前对拍先红。

这些是纯源码断言：谁把“停写阈”并回升档阈、把保存钮拿掉、或把四格减成三格，这里先红。
"""

from __future__ import annotations

from pathlib import Path

FRONTEND = Path(__file__).resolve().parents[2] / "frontend" / "src"


def read(rel: str) -> str:
    return (FRONTEND / rel).read_text(encoding="utf-8")


def test_rules_page_has_stop_threshold_input_and_save_button():
    src = read("pages/Rules.jsx")
    assert "停写阈" in src
    assert "stop_celsius" in src, "缺停写阈输入，只有升档阈数字"
    assert "保存温规" in src, "缺温规保存钮，对拍先红"
    assert "听法" in src
    assert "立刻听新规" in src and "钉住停写" in src


def test_rules_page_sends_both_stop_and_audience():
    src = read("pages/Rules.jsx")
    assert "stop_celsius: Number(rules.stop_celsius)" in src
    assert "audience," in src


def test_paper_has_four_cells_and_missing_cells_red():
    src = read("paper.js")
    for key in ("改前停写阈", "改后停写阈", "改前档名", "改后档名"):
        assert key in src, f"缺 {key} 格"
    assert "missingCells" in src


def test_tier_page_reads_stop_threshold_and_audience():
    src = read("pages/Tier.jsx")
    assert "停写阈" in src
    assert "听法" in src


def test_admit_page_keeps_before_and_after_receipts_separate():
    src = read("pages/Admit.jsx")
    assert "admitBefore" in src and "admitAfter" in src
    assert "钉住停写" in src and "立刻听新规" in src


def test_trail_page_flags_conflicting_evidence():
    src = read("pages/Trail.jsx")
    assert "改规松档" in src
    assert "假账" in src, "钉住却出现松档必须标红"


def test_nav_order_tier_rules_tier_flow():
    src = read("App.jsx")
    tier = src.index('"/tier"')
    rules = src.index('"/rules"')
    admit = src.index('"/admit"')
    trail = src.index('"/trail"')
    assert tier < rules < admit < trail
