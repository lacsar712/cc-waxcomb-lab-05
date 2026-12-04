# -*- coding: utf-8 -*-
"""红测甲（rec_a）：折射空白时掺假筛查写口必须拒回刷，正式筛查行不得增加。

复现：SH-勐腊-04 折射槽尚无一滴读数，色谱席仍能登记筛查单，且每点一次多一行。
"""
import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend"))
sys.path.insert(0, str(ROOT / "tests"))
os.environ.setdefault("WAXCOMB_DATA", str(ROOT / ".testdata_f05_a"))

import pytest  # noqa: E402

from services import adulteration_svc, hive_gate, moisture_svc  # noqa: E402
from wc_f05_helpers import (  # noqa: E402
    CODE_BRIX_BLANK,
    CODE_MOISTURE_BLANK,
    SHIFT,
    fresh_db,
    gate_check,
    insert_blank_refract,
    latest_moisture,
    make_chain_base,
    make_valid_refract,
    screen_count,
)


def setup_function(_):
    fresh_db()
    make_chain_base()
    insert_blank_refract("MR-BLANK-A", SHIFT)


def test_blank_refract_screen_is_rejected_without_row():
    before = screen_count(SHIFT)
    with pytest.raises(ValueError) as ei:
        adulteration_svc.create_item(
            {"screen_no": "AD-BLANK-A", "shift_no": SHIFT, "flag": "待查", "status": "未清"},
            "chemist-a",
        )
    msg = str(ei.value)
    assert CODE_MOISTURE_BLANK in msg
    # 拒因贴在掺假芯片：闸口筛查项必须阻断且详情带同一拦阻码
    snap = hive_gate.snapshot(SHIFT)
    chk = gate_check(snap, "adulteration")
    assert chk["ok"] is False
    assert CODE_MOISTURE_BLANK in chk["detail"]
    # 收口：筛查行不增加；折射仍空白
    assert screen_count(SHIFT) == before
    m = latest_moisture(SHIFT)
    assert m is not None and (m["status"] == "未测" or float(m["brix"]) == 0.0)


def test_blank_refract_repeat_click_never_appends():
    # 两路化验员并点：空白时连点三次，计数并排不得上涨
    before = screen_count(SHIFT)
    for i in range(3):
        with pytest.raises(ValueError):
            adulteration_svc.create_item(
                {"screen_no": f"AD-BLANK-R{i}", "shift_no": SHIFT, "flag": "待查", "status": "未清"},
                "chemist-a",
            )
    assert screen_count(SHIFT) == before


def test_measured_refract_then_single_screen_lands_once():
    make_valid_refract("MR-REAL-A", SHIFT)
    item = adulteration_svc.create_item(
        {"screen_no": "AD-REAL-A", "shift_no": SHIFT, "flag": "无异常", "status": "未清"},
        "chemist-a",
    )
    assert item["shift_no"] == SHIFT
    assert screen_count(SHIFT) == 1
    snap = hive_gate.snapshot(SHIFT)
    assert gate_check(snap, "adulteration")["ok"] is True


def test_zero_brix_write_rejected_at_moisture_port():
    # 空白偷写：brix=0 不得以「已测」落账（空白剔除）
    with pytest.raises(ValueError) as ei:
        moisture_svc.create_item(
            {"refract_no": "MR-ZERO-A", "shift_no": SHIFT, "brix": 0.0, "status": "已测"},
            "chemist-a",
        )
    assert CODE_BRIX_BLANK in str(ei.value)


def test_full_chain_mengla_04_five_pages_then_block_and_unblock():
    # 循 SH-勐腊-04 过 掺假筛查→水分折射→摇蜜落桶→巢脾抽检→灌装批
    snap0 = hive_gate.snapshot(SHIFT)
    assert gate_check(snap0, "adulteration")["ok"] is False
    with pytest.raises(ValueError):
        adulteration_svc.create_item(
            {"screen_no": "AD-PRE", "shift_no": SHIFT, "flag": "待查", "status": "未清"},
            "chemist-a",
        )
    make_valid_refract("MR-CHAIN-A", SHIFT)
    adulteration_svc.create_item(
        {"screen_no": "AD-CHAIN-A", "shift_no": SHIFT, "flag": "无异常", "status": "已清"},
        "chemist-a",
    )
    from services import fill_svc

    snap1 = hive_gate.snapshot(SHIFT)
    assert gate_check(snap1, "fill")["ok"] is True
    fill = fill_svc.create_item(
        {"fill_no": "FL-CHAIN-A", "shift_no": SHIFT, "liters": 300.0, "status": "灌装中"},
        "dispatcher",
    )
    assert fill["fill_no"] == "FL-CHAIN-A"
