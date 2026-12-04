# -*- coding: utf-8 -*-
"""SH-勐腊-04 红测公用夹具：在各测试文件置好 WAXCOMB_DATA 后再导入本模块。"""
from __future__ import annotations

import shutil
from pathlib import Path

from db import DB_PATH, connect, ensure_db
from seed import seed_data
from services import (
    adulteration_svc,
    comb_svc,
    extract_svc,
    fill_svc,
    harvest_svc,
    hive_svc,
    label_svc,
    moisture_svc,
)

# 稳定拦阻码（掺假芯片 / 闪错条 /  readiness 详情三处同码）
CODE_MOISTURE_BLANK = "E_WC05_MOISTURE_BLANK"
CODE_SCREEN_DUP = "E_WC05_SCREEN_DUP"
CODE_BRIX_BLANK = "E_WC05_BRIX_BLANK"
CODE_HIVE_DRAFT = "E_WC05_HIVE_DRAFT"

SHIFT = "SH-勐腊-04"
HIVE = "HV-勐腊04"


def fresh_db() -> None:
    data_dir = DB_PATH.parent
    if data_dir.exists():
        shutil.rmtree(data_dir)
    ensure_db()
    seed_data()


def make_chain_base(shift_no: str = SHIFT, hive_no: str = HIVE) -> None:
    """蜂群正式 → 班次采蜜中 → 巢脾已抽 → 摇蜜已落桶（间隔达标）。"""
    hive_svc.create_item(
        {"hive_no": hive_no, "yard": "勐腊林场", "frames": 22, "status": "正式"},
        "dispatcher",
    )
    harvest_svc.create_item(
        {"shift_no": shift_no, "hive_no": hive_no, "target_baum": 42.0, "status": "采蜜中"},
        "dispatcher",
    )
    comb_svc.create_item(
        {"sample_no": "CB-" + shift_no, "shift_no": shift_no, "cells_pct": 88.0, "status": "已抽"},
        "dispatcher",
    )
    extract_svc.create_item(
        {
            "extract_no": "EX-" + shift_no,
            "shift_no": shift_no,
            "kg": 96.0,
            "gap_hours": 80.0,
            "status": "已落桶",
        },
        "dispatcher",
    )


def insert_blank_refract(refract_no: str, shift_no: str, status: str = "未测", brix: float = 0.0) -> None:
    """模拟「折射槽尚无一滴读数」：遗留/种子式空白行（不走写口）。"""
    from db import now_iso

    ts = now_iso()
    with connect() as conn:
        conn.execute(
            "INSERT INTO moisture_refract(refract_no, shift_no, brix, status, note, actor, created_at, updated_at)"
            " VALUES (?,?,?,?,?,?,?,?)",
            (refract_no, shift_no, brix, status, "空白槽位", "seed", ts, ts),
        )
        conn.commit()


def make_valid_refract(refract_no: str, shift_no: str, brix: float = 18.5) -> dict:
    return moisture_svc.create_item(
        {"refract_no": refract_no, "shift_no": shift_no, "brix": brix, "status": "已测"},
        "dispatcher",
    )


def screen_count(shift_no: str) -> int:
    with connect() as conn:
        return conn.execute(
            "SELECT COUNT(*) c FROM adulteration_screen WHERE shift_no=?", (shift_no,)
        ).fetchone()["c"]


def latest_moisture(shift_no: str):
    with connect() as conn:
        row = conn.execute(
            "SELECT * FROM moisture_refract WHERE shift_no=? ORDER BY id DESC LIMIT 1",
            (shift_no,),
        ).fetchone()
    return dict(row) if row else None


def gate_check(snapshot: dict, code: str) -> dict:
    for c in snapshot["readiness"]["checks"]:
        if c["code"] == code:
            return c
    raise AssertionError("readiness 缺少检查项 " + code)
