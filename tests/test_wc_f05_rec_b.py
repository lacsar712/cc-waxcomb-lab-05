# -*- coding: utf-8 -*-
"""红测乙（rec_b）：对账灯不得把空白折射涂成可开筛绿。

三色假绿分属 adulteration_svc / moisture_svc / hive_gate，须分服务救：
- hive_gate readiness：已测但 brix=0 的空白指纹仍须红灯；
- moisture_svc 写口：空白读数（空/0/非数）不得落成已测；
- adulteration_svc 写口：只认已落数集合，空白班次一律拦回。
"""
import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend"))
sys.path.insert(0, str(ROOT / "tests"))
os.environ.setdefault("WAXCOMB_DATA", str(ROOT / ".testdata_f05_b"))

import pytest  # noqa: E402

from services import adulteration_svc, hive_gate, moisture_svc  # noqa: E402
from wc_f05_helpers import (  # noqa: E402
    CODE_BRIX_BLANK,
    CODE_HIVE_DRAFT,
    CODE_MOISTURE_BLANK,
    HIVE,
    SHIFT,
    fresh_db,
    gate_check,
    insert_blank_refract,
    make_chain_base,
    make_valid_refract,
    screen_count,
)


def setup_function(_):
    fresh_db()
    make_chain_base()


def test_gate_red_when_status_measured_but_brix_zero():
    # 最隐蔽的假绿：status 被改成「已测」却没有一滴读数
    insert_blank_refract("MR-FAKE-B", SHIFT, status="已测", brix=0.0)
    snap = hive_gate.snapshot(SHIFT)
    chk = gate_check(snap, "adulteration")
    assert chk["ok"] is False
    assert CODE_MOISTURE_BLANK in chk["detail"]
    # 折射详情对照：空白指纹不被当成有效落数
    assert snap["moisture"] is not None
    assert float(snap["moisture"]["brix"]) == 0.0
    # 写口同码拦截，列表不增加
    before = screen_count(SHIFT)
    with pytest.raises(ValueError) as ei:
        adulteration_svc.create_item(
            {"screen_no": "AD-FAKE-B", "shift_no": SHIFT, "flag": "待查", "status": "未清"},
            "chemist-b",
        )
    assert CODE_MOISTURE_BLANK in str(ei.value)
    assert screen_count(SHIFT) == before


def test_moisture_port_rejects_blank_readings():
    for bad in (0, 0.0, "", None):
        with pytest.raises(ValueError) as ei:
            moisture_svc.create_item(
                {"refract_no": f"MR-BAD-{bad!r}", "shift_no": SHIFT, "brix": bad, "status": "已测"},
                "chemist-b",
            )
        assert CODE_BRIX_BLANK in str(ei.value)


def test_draft_hive_refract_still_blocked():
    # 草稿蜂群禁折射（moisture_svc 写口闸，假绿第二色）
    draft_hive = "HV-DRAFT-B"
    from services import harvest_svc, hive_svc

    hive_svc.create_item(
        {"hive_no": draft_hive, "yard": "勐腊林场", "frames": 12, "status": "草稿"},
        "dispatcher",
    )
    harvest_svc.create_item(
        {"shift_no": "SH-DRAFT-B", "hive_no": draft_hive, "target_baum": 41.0, "status": "待开"},
        "dispatcher",
    )
    with pytest.raises(ValueError) as ei:
        moisture_svc.create_item(
            {"refract_no": "MR-DRAFT-B", "shift_no": "SH-DRAFT-B", "brix": 18.0, "status": "已测"},
            "chemist-b",
        )
    assert CODE_HIVE_DRAFT in str(ei.value)


def test_triage_lists_blank_moisture_shift():
    insert_blank_refract("MR-TRIAGE-B", SHIFT)
    items = hive_gate.triage()["items"]
    hit = [i for i in items if i["ref"] == SHIFT and i["kind"] == "水分未测"]
    assert hit, "空白折射班次必须进入阻断队列，不得显示无阻断"


def test_real_reading_turns_chip_green_and_screen_opens():
    insert_blank_refract("MR-BLANK-B", SHIFT)
    assert gate_check(hive_gate.snapshot(SHIFT), "adulteration")["ok"] is False
    make_valid_refract("MR-REAL-B", SHIFT, brix=17.8)
    snap = hive_gate.snapshot(SHIFT)
    assert gate_check(snap, "adulteration")["ok"] is True
    assert float(snap["moisture"]["brix"]) == 17.8
