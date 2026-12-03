from __future__ import annotations
import sqlite3
from app.services.common import TIERS, now

AUDIENCE_NOW = "立刻听新规"
AUDIENCE_HOLD = "钉住停写"
AUDIENCES = (AUDIENCE_NOW, AUDIENCE_HOLD)
TIER_READONLY_MARGIN = 5.0
TIER_STOP_MARGIN = 15.0  # 仅老库还原用


def active_board_id(conn: sqlite3.Connection) -> int:
    row = conn.execute("SELECT id FROM boards WHERE active='是' LIMIT 1").fetchone()
    if not row:
        raise RuntimeError("无活动板芯")
    return int(row["id"])


def get_tier(conn: sqlite3.Connection, board_id: int) -> str:
    row = conn.execute("SELECT tier FROM tier_state WHERE board_id=?", (board_id,)).fetchone()
    return row["tier"] if row else "全速"


def get_budget(conn: sqlite3.Connection, board_id: int) -> tuple[int, int]:
    row = conn.execute("SELECT points_left, points_cap FROM budget WHERE board_id=?", (board_id,)).fetchone()
    return (int(row["points_left"]), int(row["points_cap"])) if row else (0, 0)


def get_rules(conn: sqlite3.Connection) -> sqlite3.Row:
    return conn.execute("SELECT * FROM rules WHERE id=1").fetchone()


def get_stop_celsius(rules: sqlite3.Row) -> float:
    """停写阈。老库无新列时按 升档阈 + 15 还原，读侧永不崩。"""
    if rules is None:
        return 90.0
    if "stop_celsius" in rules.keys() and rules["stop_celsius"] is not None:
        return float(rules["stop_celsius"])
    return float(rules["up_celsius"]) + 15.0


def get_audience(rules: sqlite3.Row) -> str:
    if rules is not None and "audience" in rules.keys() and rules["audience"]:
        return str(rules["audience"])
    return AUDIENCE_NOW


def tier_for_celsius(c: float, rules: sqlite3.Row) -> str:
    """按温规把温度映射成“更松可核档”。改规重算档位用同一张表。"""
    up = float(rules["up_celsius"])
    stop = get_stop_celsius(rules)
    if c >= stop:
        return "停写"
    if c >= up + TIER_READONLY_MARGIN:
        return "只读"
    if c >= up:
        return "降频"
    return "全速"


def max_probe_c(conn: sqlite3.Connection, board_id: int) -> float:
    row = conn.execute(
        "SELECT MAX(celsius) AS c FROM probes WHERE board_id=? AND alive='是'",
        (board_id,),
    ).fetchone()
    return float(row["c"] or 0.0)


def add_event(conn: sqlite3.Connection, board_id: int, kind: str, detail: str = "") -> None:
    conn.execute(
        "INSERT INTO events(board_id, kind, detail, at) VALUES (?,?,?,?)",
        (board_id, kind, detail, now()),
    )


def set_tier(conn: sqlite3.Connection, board_id: int, tier: str, detail: str) -> None:
    if tier not in TIERS:
        raise ValueError("未知档位")
    conn.execute(
        "INSERT INTO tier_state(board_id, tier, at) VALUES (?,?,?) "
        "ON CONFLICT(board_id) DO UPDATE SET tier=excluded.tier, at=excluded.at",
        (board_id, tier, now()),
    )
    add_event(conn, board_id, "改档", f"{tier}|{detail}")


def refresh_verify(conn: sqlite3.Connection, board_id: int) -> None:
    tier = get_tier(conn, board_id)
    left, cap = get_budget(conn, board_id)
    c = max_probe_c(conn, board_id)
    cool = conn.execute("SELECT remain_sec, forced, fan FROM cool_state WHERE board_id=?", (board_id,)).fetchone()
    rules = get_rules(conn)
    stop = get_stop_celsius(rules)
    proj = (
        f"档位={tier};探温最高={c:.1f};预算={left}/{cap};冷却秒={cool['remain_sec'] if cool else 0};"
        f"急冷={cool['forced'] if cool else '否'};停写阈={stop:.1f};听法={get_audience(rules)}"
    )
    conn.execute("DELETE FROM verify_proj WHERE board_id=?", (board_id,))
    conn.execute(
        "INSERT INTO verify_proj(board_id, kind, projection, at) VALUES (?,?,?,?)",
        (board_id, "综合", proj, now()),
    )


def maybe_auto_tier(conn: sqlite3.Connection, board_id: int) -> None:
    rules = get_rules(conn)
    if rules and rules["frozen"] == "是":
        return
    c = max_probe_c(conn, board_id)
    cur = get_tier(conn, board_id)
    up = float(rules["up_celsius"])
    down = float(rules["down_celsius"])
    stop = get_stop_celsius(rules)
    tier_at_temp = tier_for_celsius(c, rules)
    # 钉住停写的解除只来自“另一次明确改档”：卸压/冷却降温（可能降档）、急冷、
    # 人工离停写。改规只改数字，不走这里（见 relax_after_rule_change）。
    if tier_at_temp == "停写" and cur != "停写":
        set_tier(conn, board_id, "停写", f"高温{c:.1f}")
    elif tier_at_temp == "只读" and cur in ("全速", "降频", "停写"):
        set_tier(conn, board_id, "只读", f"高温{c:.1f}")
    elif tier_at_temp == "降频" and cur == "全速":
        set_tier(conn, board_id, "降频", f"过阈{c:.1f}")
    elif c <= down and cur != "全速":
        cool = conn.execute("SELECT remain_sec FROM cool_state WHERE board_id=?", (board_id,)).fetchone()
        if cool and int(cool["remain_sec"]) <= 0:
            set_tier(conn, board_id, "全速", f"冷却后{c:.1f}")


def relax_after_rule_change(conn: sqlite3.Connection, board_id: int) -> str | None:
    """立刻听新规：改规即按新阈重算档位；松档要能在烫迹里看出来。

    只按新阈值重算一次，不重复改档。钉住听法时一律不动。
    """
    rules = get_rules(conn)
    if get_audience(rules) != AUDIENCE_NOW:
        return None
    if rules and rules["frozen"] == "是":
        return None
    cur = get_tier(conn, board_id)
    c = max_probe_c(conn, board_id)
    target = tier_for_celsius(c, rules)
    if target == cur:
        return None
    stop = get_stop_celsius(rules)
    if cur == "停写":
        set_tier(conn, board_id, target, f"改规松档 停写阈{stop:.1f} 温{c:.1f}")
        add_event(conn, board_id, "改规松档", f"停写->{target}|停写阈{stop:.1f}|温{c:.1f}")
    else:
        set_tier(conn, board_id, target, f"改规按新规 停写阈{stop:.1f} 温{c:.1f}")
    return target
