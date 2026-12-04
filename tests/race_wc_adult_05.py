# -*- coding: utf-8 -*-
"""race_wc_adult_05：两路化验员同班次抢开掺假筛查的竞态脚本。

既可被 tests/test_wc_f05_rec_c.py 导入调用，也可独立运行：
    PYTHONPATH=backend:tests python tests/race_wc_adult_05.py
独立运行时自建 SH-勐腊-04 全链 + 有效折射，再双端抢开筛。
"""
from __future__ import annotations

import os
import sys
import threading
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend"))
os.environ.setdefault("WAXCOMB_DATA", str(ROOT / ".testdata_f05_race"))

from db import connect  # noqa: E402
from services import adulteration_svc  # noqa: E402

SHIFT = "SH-勐腊-04"
DUP_CODE = "E_WC05_SCREEN_DUP"


def race_open_screen(shift_no: str, workers: int = 2, start_no: int = 1) -> dict:
    """N 路并发对同一班次开筛；返回插入/拒绝计数与错误信息。"""
    barrier = threading.Barrier(workers)
    results: list[dict] = []
    lock = threading.Lock()

    def worker(idx: int) -> None:
        barrier.wait()
        payload = {
            "screen_no": f"AD-RACE-{start_no + idx:02d}",
            "shift_no": shift_no,
            "flag": "待查",
            "status": "未清",
        }
        try:
            adulteration_svc.create_item(payload, f"chemist-{idx}")
            outcome = {"idx": idx, "ok": True, "error": ""}
        except ValueError as e:  # 预期：重复/闸口拦阻
            outcome = {"idx": idx, "ok": False, "error": str(e)}
        except Exception as e:  # 数据库层冲突也必须被翻译成业务拦阻，不得裸崩
            outcome = {"idx": idx, "ok": False, "error": f"{type(e).__name__}: {e}"}
        with lock:
            results.append(outcome)

    threads = [threading.Thread(target=worker, args=(i,)) for i in range(workers)]
    for t in threads:
        t.start()
    for t in threads:
        t.join()

    inserted = sum(1 for r in results if r["ok"])
    errors = [r["error"] for r in results if not r["ok"]]
    with connect() as conn:
        rows = conn.execute(
            "SELECT COUNT(*) c FROM adulteration_screen WHERE shift_no=?", (shift_no,)
        ).fetchone()["c"]
    return {
        "shift_no": shift_no,
        "workers": workers,
        "inserted": inserted,
        "rejected": workers - inserted,
        "errors": errors,
        "rows_in_table": rows,
        "dup_code": DUP_CODE,
    }


def _standalone() -> int:
    sys.path.insert(0, str(ROOT / "tests"))
    from wc_f05_helpers import fresh_db, make_chain_base, make_valid_refract, screen_count

    fresh_db()
    make_chain_base(shift_no=SHIFT)
    make_valid_refract("MR-RACE-01", SHIFT)
    out = race_open_screen(SHIFT, workers=2)
    print(out)
    ok = out["rows_in_table"] == 1 and out["inserted"] == 1 and screen_count(SHIFT) == 1
    print("RACE RESULT:", "PASS" if ok else "FAIL")
    return 0 if ok else 1


if __name__ == "__main__":
    raise SystemExit(_standalone())
