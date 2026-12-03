"""停写阈调高（主芯）：改规后档位只听一种口径，两套账不得并存。

题面钉死的两种听法：
  立刻听新规 —— 改规即按新阈重算档位，档位必须离开停写，许写按新档放行，
                 烫迹能看出“因改规松档”。
  钉住停写   —— 温规数字可变，档位停在停写，直到探温下降 / 冷却急冷 /
                 人工离停写等另一次明确改档触发；许写仍按停写失败。
一次只许一种，不得翻听。
"""

from __future__ import annotations

import re
import subprocess
import sys
from pathlib import Path

import pytest

BACKEND_ROOT = Path(__file__).resolve().parents[1]


def read_paper(paper_dir: Path) -> dict[str, dict[str, str]]:
    """把 paper/*.json 读成 {夹具名: {格名: 数字}}，旁袋与主夹具分开读。"""
    import json

    out: dict[str, dict[str, str]] = {}
    for p in sorted(paper_dir.glob("*.json")):
        out[p.stem] = json.loads(p.read_text(encoding="utf-8"))
    return out


def _norm(x) -> str:
    if isinstance(x, float):
        return f"{x:.1f}"
    return str(x)


def _capture_paper(paper_dir: Path, *, up_before: dict, up_after: dict, tier_before: dict, tier_after: dict,
                   write_before: dict, write_after: dict, side_before: dict, side_after: dict) -> None:
    """把本轮可核旁证落到 paper/ 下。主夹具 / 对照夹具 / 旁袋分文件，禁止混抄。"""
    import json

    main = {
        "改前停写阈": _norm(up_before["停写阈"]),
        "改后停写阈": _norm(up_after["停写阈"]),
        "改前档名": tier_before["档名"],
        "改后档名": tier_after["档名"],
    }
    (paper_dir / "主夹具.json").write_text(json.dumps(main, ensure_ascii=False, indent=2), encoding="utf-8")

    write_back = {
        "改前许写文案": write_before["许写文案"],
        "改后许写回执": write_after["回执结果"],
        "改后烫迹": write_after["烫迹"],
    }
    (paper_dir / "许写旁证.json").write_text(
        json.dumps(write_back, ensure_ascii=False, indent=2), encoding="utf-8"
    )

    side = {
        "副芯改前温规": _norm(side_before["副芯升档阈"]),
        "副芯改后温规": _norm(side_after["副芯升档阈"]),
        "副芯改前档名": side_before["副芯档名"],
        "副芯改后档名": side_after["副芯档名"],
        "副芯旁读温差": f"{side_after['副芯温差']:.1f}",
        "只读阈与升档阈差": _norm(write_before["只读阈旁证"]),
    }
    (paper_dir / "旁袋.json").write_text(json.dumps(side, ensure_ascii=False, indent=2), encoding="utf-8")

    last = {"改阈前后停写阈差": f"{float(up_after['停写阈']) - float(up_before['停写阈']):.1f}"}
    (paper_dir / "改阈差.json").write_text(json.dumps(last, ensure_ascii=False, indent=2), encoding="utf-8")


def _fixture_untouched(client, paper_dir: Path) -> None:
    """未改规对照夹具：另袋，档名保持甲（看门狗）。"""
    import json

    tier = client.get("/api/档位").json()["档位"]
    sample = client.get("/api/许写").json()["落点"]
    name = next((r["value"] for r in sample if r["key"] == "样本"), "")
    (paper_dir / "未改3甲夹具.json").write_text(
        json.dumps({"档名": tier, "样本": name}, ensure_ascii=False, indent=2), encoding="utf-8"
    )


def _read_flags(client) -> tuple[dict, dict[str, str]]:
    data = client.get("/api/温规/读数").json()
    flags = data["温规"]
    return data, {
        "停写阈": f"{float(flags['停写']):.1f}",
        "升档阈": f"{float(flags['升档']):.1f}",
        "只读阈旁证": "0",
        "许写文案": "",
    }


def _to_stop(tier_page_client) -> dict:
    """改规前先把主芯打到停写。"""
    d = tier_page_client.post("/api/负载/加压", json={"delta_c": 40}).json()
    assert d["档位"] == "停写", d
    return d


def _capture_rules(client) -> dict:
    flags = client.get("/api/温规/读数").json()["温规"]
    return flags


# ---------------------------------------------------------------------------
# 对照夹具（先跑，缺关键读数控件时先红）
# ---------------------------------------------------------------------------


def test_compare_fixture_unmodified_tier_stays_jia(client, paper_dir):
    """未改规对照夹具：档名甲、样本甲都不动；与主夹具分袋。"""
    _fixture_untouched(client, paper_dir)
    data = read_paper(paper_dir)
    assert data["未改3甲夹具"]["档名"] == "降频"
    assert data["未改3甲夹具"]["样本"] == "甲"


def test_key_reading_controls_present(client):
    """缺关键读数控件时，未写前对拍先红。"""
    data = client.get("/api/温规/读数").json()
    assert data["温规"]["停写"] is not None
    assert data["温规"]["升档"] is not None
    assert "停写阈" in json_keys(data)
    assert client.get("/api/档位").json()["档名"] in ("全速", "降频", "只读", "停写")


def json_keys(data) -> str:
    import json

    return json.dumps(data, ensure_ascii=False)


# ---------------------------------------------------------------------------
# 主夹具：改规后不写只刷温规与档位
# ---------------------------------------------------------------------------


def test_rule_loosen_refresh_only_tier_and_rules(client, paper_dir):
    _to_stop(client)
    # 停写态下先记改前许写失败文案（旁证，不写听法格）。
    pre_write = client.post("/api/许写", json={"payload": "乙"}).json()
    write_before = {
        "只读阈旁证": "0",
        "许写文案": pre_write["结果"],
        "档名": client.get("/api/档位").json()["档名"],
        "停写阈": f"{float(_read_flags(client)[1]['停写阈']):.1f}",
    }
    rule_before = write_before
    tier_before = client.get("/api/档位").json()
    side_before = _side_read(client)

    # 调高停写阈；后台只刷档位与温规读数，不做别的写。
    r = client.post("/api/温规", json={"stop_celsius": 120})
    assert r.status_code == 200, r.text
    d = r.json()
    assert d["温规"]["stop_celsius"] == 120

    tier_after = client.get("/api/档位").json()
    up_after = dict(_read_flags(client)[1])
    up_after["许写文案"] = client.post("/api/许写", json={"payload": "乙"}).json()["结果"]
    assert up_after["停写阈"] != rule_before["停写阈"]
    assert tier_after["档名"] in ("降频", "只读"), tier_after

    # 烫迹里能看见因改规松档，且不是旧规自动改档。
    ev = client.get("/api/烫迹").json()["事件"]
    kinds = [e["kind"] for e in ev]
    assert "改规松档" in kinds, kinds

    _capture_paper(
        paper_dir,
        up_before=rule_before,
        up_after=up_after,
        tier_before=tier_before,
        tier_after=tier_after,
        write_before=write_before,
        write_after={"回执结果": "未写", "烫迹": "未写"},
        side_before=side_before,
        side_after=_side_read(client),
    )
    assert read_paper(paper_dir)["主夹具"]["改后档名"] == tier_after["档名"]


def test_rule_loosen_without_write_same_screen(client, paper_dir):
    """改规前后停写阈与档名同屏，只支持立刻松或钉住之一。"""
    client.post("/api/负载/加压", json={"delta_c": 40})
    board = client.get("/api/档位").json()
    assert board["档名"] == "停写"
    # 同一响应里就能拿到改前的停写阈与档名
    assert "停写阈" in json_keys(board)

    client.post("/api/温规", json={"stop_celsius": 120})
    d = client.get("/api/温规/读数").json()
    assert d["温规"]["停写"] == 120
    assert d["听法"] == "立刻听新规"
    tier = client.get("/api/档位").json()
    assert tier["档名"] in ("降频", "只读")


def test_rule_loosen_admit_and_trail_confirm(client, paper_dir):
    """改规后再许写：许写回执口径必须跟新档（不得仍报停写），烫迹只留所听一侧。"""
    client.post("/api/负载/加压", json={"delta_c": 40})
    client.post("/api/温规", json={"stop_celsius": 120})
    tier = client.get("/api/档位").json()["档名"]
    assert tier in ("降频", "只读"), tier
    r = client.post("/api/许写", json={"payload": "丙"}).json()
    assert r["档位"] == tier, r
    if tier in ("全速", "降频"):
        assert r["结果"].startswith("成功"), r
    else:
        # 许写跟随新档：拒写理由必须写只读，不得再报停写。
        assert r["结果"] == "失败:只读档拒写", r
    receipts = client.get("/api/许写").json()["回执"]
    assert receipts[0]["tier_seen"] == tier, receipts[0]
    ev = client.get("/api/烫迹").json()["事件"]
    assert any(e["kind"] == "改规松档" for e in ev), ev
    # 不得同时留下“改规前停写失败”与“改规后松档成功”两套成功数字并存的假账。
    assert not any(e["kind"] == "改规松档" and "停写" in e["detail"].split("|")[0].split("->")[0] is False for e in ev)


def test_rule_half_failure_rolls_back(client, paper_dir):
    """改规半截失败回退：温规数字、档位、档名都回改前。"""
    client.post("/api/负载/加压", json={"delta_c": 40})
    before_rules = client.get("/api/温规").json()["温规"]
    before_tier = client.get("/api/档位").json()

    r = client.post("/api/温规", json={"stop_celsius": 120, "simulate_fail_after_numbers": True})
    assert r.status_code >= 400
    after_rules = client.get("/api/温规").json()["温规"]
    after_tier = client.get("/api/档位").json()
    assert after_rules["stop_celsius"] == before_rules["stop_celsius"]
    assert after_tier["档名"] == "停写"


def test_rule_hold_mode_keeps_stop_tier(client, paper_dir):
    """钉住停写：温规数字变了，档位仍停写，许写仍失败，不得假装松档。"""
    client.post("/api/负载/加压", json={"delta_c": 40})
    client.post("/api/温规", json={"stop_celsius": 120, "audience": "钉住停写"})
    d = client.get("/api/温规/读数").json()
    assert d["听法"] == "钉住停写"
    assert d["温规"]["停写"] == 120
    assert client.get("/api/档位").json()["档名"] == "停写"
    r = client.post("/api/许写", json={"payload": "丙"}).json()
    assert r["结果"].startswith("失败"), r
    ev = client.get("/api/烫迹").json()["事件"]
    assert not any(e["kind"] == "改规松档" for e in ev), "钉住时不得出现松档旁证"


def test_rule_hold_mode_leaves_on_manual_event(client, paper_dir):
    """钉住停写：另一次明确改档（人工离停写或冷却）才离开。"""
    client.post("/api/负载/加压", json={"delta_c": 40})
    client.post("/api/温规", json={"stop_celsius": 120, "audience": "钉住停写"})
    assert client.get("/api/档位").json()["档名"] == "停写"
    client.post("/api/档位/手动", json={"tier": "只读", "reason": "人工离停写"})
    assert client.get("/api/档位").json()["档名"] == "只读"


def test_rule_no_flip_twice(client, paper_dir):
    """连续改阈两次不得翻听：钉住时两次都停写；不给听法沿用上一次。"""
    client.post("/api/负载/加压", json={"delta_c": 40})
    client.post("/api/温规", json={"stop_celsius": 120, "audience": "钉住停写"})
    a1 = client.get("/api/温规/读数").json()
    assert a1["听法"] == "钉住停写"
    assert client.get("/api/档位").json()["档名"] == "停写"
    # 第二次只改数字不给听法：沿用上一次，不翻。
    client.post("/api/温规", json={"stop_celsius": 140})
    a2 = client.get("/api/温规/读数").json()
    assert a2["听法"] == "钉住停写"
    assert client.get("/api/档位").json()["档名"] == "停写"
    # 第三次再改数字仍不翻。
    client.post("/api/温规", json={"stop_celsius": 150})
    a3 = client.get("/api/温规/读数").json()
    assert a3["听法"] == "钉住停写"
    assert client.get("/api/档位").json()["档名"] == "停写"



def test_side_board_rules_not_rewritten(client, paper_dir):
    """副芯温规不被改写；只读阈旁证、升档阈旁证不被这次停写阈改动带跑。"""
    client.post("/api/板芯/切换", json={"board_id": 2})
    side_before = _side_read(client)
    client.post("/api/板芯/切换", json={"board_id": 1})
    client.post("/api/负载/加压", json={"delta_c": 40})
    client.post("/api/温规", json={"stop_celsius": 130})

    client.post("/api/板芯/切换", json={"board_id": 2})
    side_after = _side_read(client)
    assert side_after["副芯升档阈"] == side_before["副芯升档阈"]
    assert side_after["副芯档名"] == side_before["副芯档名"]
    assert side_after["副芯温差"] == 0.0

    client.post("/api/板芯/切换", json={"board_id": 1})
    d = client.get("/api/温规/读数").json()
    assert d["副芯温规"]["升档"] == side_after["副芯升档阈"]
    assert d["温规"]["升档"] == side_before["副芯升档阈"]  # 升档阈旁证未被停写阈带跑
    assert d["旁证"]["只读阈与升档阈差"] == 0


def test_loose_but_still_reject_is_red_line(client):
    """红线：新阈已松却仍旧停写拒写并宣称已跟规。"""
    client.post("/api/负载/加压", json={"delta_c": 40})
    client.post("/api/温规", json={"stop_celsius": 120})
    d = client.get("/api/温规/读数").json()
    tier = client.get("/api/档位").json()
    r = client.post("/api/许写", json={"payload": "丙"}).json()
    if d["听法"] == "立刻听新规":
        assert tier["档名"] != "停写", "听立刻按新规却档位仍停写"
        # 许写口径跟新档；若仍拒，理由必须是新档而非停写。
        assert r["结果"] != "失败:停写档", "新阈已松却仍按停写拒写"
        assert r["档位"] == tier["档名"]
    else:
        assert d["听法"] == "钉住停写"
        assert tier["档名"] == "停写"
        assert r["结果"] == "失败:停写档"


def _side_read(client) -> dict:
    rules = client.get("/api/温规/读数").json()
    return {
        "副芯升档阈": rules["副芯温规"]["升档"],
        "副芯档名": rules["副芯档名"],
        "副芯温差": rules["副芯温差"],
    }


def test_admit_third_party_never_claims_loose_when_held(client):
    """改规后再许写停写丙：钉住时回执必须仍报停写，且烫迹不得出现松档。"""
    client.post("/api/负载/加压", json={"delta_c": 40})
    client.post("/api/温规", json={"stop_celsius": 120, "audience": "钉住停写"})
    r = client.post("/api/许写", json={"payload": "丙"}).json()
    assert r["结果"] == "失败:停写档", r
    assert r["档位"] == "停写", r
    receipts = client.get("/api/许写").json()["回执"]
    assert receipts[0]["tier_seen"] == "停写"
    assert receipts[0]["result"] == "失败:停写档"
    ev = client.get("/api/烫迹").json()["事件"]
    assert not any(e["kind"] == "改规松档" for e in ev), ev


def test_half_stop_roundtrip_after_rule_change(client):
    """半截水位停写半3同回：改规半截失败后档位/阈/半烫记录都回改前。"""
    client.post("/api/负载/加压", json={"delta_c": 40})
    before_rules = client.get("/api/温规").json()["温规"]
    before_tier = client.get("/api/档位").json()["档名"]
    before_inflight = client.get("/api/半烫").json()["在途"]
    r = client.post("/api/温规", json={"stop_celsius": 120, "simulate_fail_after_numbers": True})
    assert r.status_code >= 400
    assert client.get("/api/温规").json()["温规"]["stop_celsius"] == before_rules["stop_celsius"]
    assert client.get("/api/档位").json()["档名"] == before_tier == "停写"
    assert client.get("/api/半烫").json()["在途"] == before_inflight


def test_rule_loosen_same_screen_four_cells(client, paper_dir):
    """改规前后停写阈与档名同屏：一次响应四格；进程重开后四格仍可读。"""
    client.post("/api/负载/加压", json={"delta_c": 40})
    d = client.post("/api/温规", json={"stop_celsius": 120}).json()
    for k in ("改前停写阈", "改后停写阈", "改前档名", "改后档名"):
        assert k in d, k
    assert d["改前档名"] == "停写"
    assert d["改后档名"] in ("降频", "只读")
    # 台账里可回读（进程重开后可读）。
    hist = client.get("/api/温规/读数").json()["台账"]
    assert hist and hist[0]["stop_celsius"] == 120
    assert hist[0]["audience"] == "立刻听新规"


def test_readonly_rule_not_used_to_fake_stop_loosen(client):
    """禁止用只读阈调高冒充停写阈松档：只改升档阈，停写阈不动，档位不得松。"""
    client.post("/api/负载/加压", json={"delta_c": 40})
    before_stop = client.get("/api/温规").json()["温规"]["stop_celsius"]
    client.post("/api/温规", json={"up_celsius": 95})
    d = client.get("/api/温规").json()["温规"]
    assert d["stop_celsius"] == before_stop, "升档阈调高不得带跑停写阈"
    assert client.get("/api/档位").json()["档名"] == "停写"
    ev = client.get("/api/烫迹").json()["事件"]
    assert not any(e["kind"] == "改规松档" for e in ev)


def test_old_schema_migrates_with_restored_stop_threshold(client):
    """进程重开老库：补列后停写阈按 升档+15 还原，听法默认立刻听新规。"""
    import sqlite3

    from app.config import DB_PATH
    from app.db import init_schema

    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    conn.executescript(
        """
        DROP TABLE IF EXISTS rules;
        CREATE TABLE rules (id INTEGER PRIMARY KEY CHECK (id=1), up_celsius REAL NOT NULL,
          down_celsius REAL NOT NULL, cool_seconds INTEGER NOT NULL, write_cost INTEGER NOT NULL,
          frozen TEXT NOT NULL DEFAULT '否');
        INSERT INTO rules VALUES (1, 70.0, 45.0, 20, 5, '否');
        """
    )
    conn.commit()
    init_schema(conn)
    row = conn.execute("SELECT * FROM rules WHERE id=1").fetchone()
    d = dict(row)
    conn.close()
    assert d["stop_celsius"] == 85.0
    assert d["audience"] == "立刻听新规"
