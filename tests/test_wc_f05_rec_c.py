# -*- coding: utf-8 -*-
"""红测丙（rec_c）：同一班次双端抢开筛，正式筛查行禁双成。

复现：race_wc_adult_05 两路化验员同班次并发提交筛查，账实错位（双写入库）。
"""
import os
import sys
import threading
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend"))
sys.path.insert(0, str(ROOT / "tests"))
os.environ.setdefault("WAXCOMB_DATA", str(ROOT / ".testdata_f05_c"))

import pytest  # noqa: E402

from services import adulteration_svc  # noqa: E402
from race_wc_adult_05 import race_open_screen  # noqa: E402
from wc_f05_helpers import (  # noqa: E402
    CODE_SCREEN_DUP,
    SHIFT,
    fresh_db,
    make_chain_base,
    make_valid_refract,
    screen_count,
)


def setup_function(_):
    fresh_db()
    make_chain_base()
    make_valid_refract("MR-REAL-C", SHIFT)


def test_race_two_clerks_only_one_screen_row():
    outcomes = race_open_screen(SHIFT, workers=2)
    rows = screen_count(SHIFT)
    # 同窗筛查只落一条
    assert rows == 1, f"正式筛查行双成：实际 {rows} 行"
    assert outcomes["inserted"] == 1
    assert outcomes["rejected"] == 1
    assert all(CODE_SCREEN_DUP in e for e in outcomes["errors"]), outcomes["errors"]


def test_serial_second_screen_same_shift_rejected():
    adulteration_svc.create_item(
        {"screen_no": "AD-C-1", "shift_no": SHIFT, "flag": "无异常", "status": "未清"},
        "chemist-a",
    )
    with pytest.raises(ValueError) as ei:
        adulteration_svc.create_item(
            {"screen_no": "AD-C-2", "shift_no": SHIFT, "flag": "无异常", "status": "未清"},
            "chemist-b",
        )
    assert CODE_SCREEN_DUP in str(ei.value)
    assert screen_count(SHIFT) == 1


def test_four_way_race_still_single_row():
    outcomes = race_open_screen(SHIFT, workers=4, start_no=10)
    assert screen_count(SHIFT) == 1
    assert outcomes["inserted"] == 1
    assert outcomes["rejected"] == 3
