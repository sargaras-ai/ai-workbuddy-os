#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""card_parse_selftest.py —— 验卡片表格解析与 GitHub 渲染一致（issue #1 回归）

## 钉住的那个毛病（2026-12-12，GitHub issue #1，mthburner-web 报）

    | # | 动作 | 预期 | 失败表现 |
    |---|------|------|----------|
    | 1 | 选 A\\|B | 已保存 | 旧值仍在 |

旧 `split_row` 是 `line.strip().strip("|").split("|")`：转义竖线被当成分隔符切成 5 格，
其后所有列整体右移——G2 的 `cells[3]` 读到「已保存」当失败表现，真失败表现
「旧值仍在」没人看。更麻烦的是它**静默**：若错读到的那格恰好合格（如「数据已落盘」），
一枚坏卡能判绿，闸门等于没拦。

## 两段，缺一不可

  ① 真解析：GFM 转义（`\\|` / `\\\\` / `\\\\|`）、普通行、空单元格、表头列数
  ② 旧实现替身：同一批用例喂旧 split 必须红（② 不红 = ① 在验假货）

## 用法

    python 检查/card_parse_selftest.py
    python 检查/card_parse_selftest.py -v

退出码：0 = 全绿且旧实现会红；1 = 有用例失败；2 = 旧实现也全过（在验假货）
"""
from __future__ import annotations

import argparse
import importlib.util
import os
import sys

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
GATE = os.path.join(BASE, "card_gate.py")


def _load(path: str, name: str):
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    assert spec.loader is not None
    spec.loader.exec_module(mod)
    return mod


def split_row_old(line: str):
    """改之前的那一行实现，留作负控替身。"""
    return [c.strip() for c in line.strip().strip("|").split("|")]


# (说明, 输入行, 期望单元格)
CASES = [
    ("转义竖线：不切分，还原成 |", r"| 1 | 选 A\|B | 已保存 | 旧值仍在 |",
     ["1", "选 A|B", "已保存", "旧值仍在"]),
    ("双反斜杠：还原成一个反斜杠", r"| 1 | 路径 C:\\dir | 已落盘 | 崩溃 |",
     ["1", "路径 C:\\dir", "已落盘", "崩溃"]),
    ("\\ 后跟分隔符：反斜杠留内容、竖线仍分隔", r"| 1 | 尾 \\| 预期 | 失败 |",
     ["1", "尾 \\", "预期", "失败"]),
    ("普通行不误伤", "| 1 | 点保存 | 数据落盘 | 崩溃 |",
     ["1", "点保存", "数据落盘", "崩溃"]),
    ("空单元格保留", "| 1 |  | 落盘 | 崩溃 |",
     ["1", "", "落盘", "崩溃"]),
]

BLOCK = [
    "| # | 动作 | 预期 | 失败表现 |",
    "|---|---|---|---|",
    r"| 1 | 选 A\|B | 已保存 | 旧值仍在 |",
]


def main() -> int:
    ap = argparse.ArgumentParser(description="验卡片表格解析（issue #1）")
    ap.add_argument("-v", "--verbose", action="store_true")
    a = ap.parse_args()

    if not os.path.isfile(GATE):
        print("× 缺文件：%s" % GATE)
        return 2
    gate = _load(GATE, "card_gate_under_test")

    rows = []

    def add(name, ok, detail=""):
        rows.append((name, bool(ok), detail))

    # ---- ① 真解析 ----
    for name, line, want in CASES:
        got = gate.split_row(line)
        add(name, got == want, "期望 %r，实得 %r" % (want, got))

    add("表头列数 = 4", gate.table_header_cols(BLOCK) == 4,
        "实得 %r" % gate.table_header_cols(BLOCK))

    data = gate.table_rows(BLOCK)
    add("数据行切出 4 格", len(data) == 1 and len(data[0]) == 4,
        "实得 %r" % data)
    add("G2 读到的是真失败表现「旧值仍在」，不是「已保存」",
        bool(data) and data[0][3] == "旧值仍在" and data[0][3] != "已保存",
        "实得 cells[3]=%r" % (data[0][3] if data and len(data[0]) > 3 else None))

    # ---- ② 旧实现替身：必须红 ----
    old_wrong = [(n, split_row_old(ln), w) for n, ln, w in CASES if split_row_old(ln) != w]
    add("旧实现至少在一条用例上红（否则本自测在验假货）", bool(old_wrong),
        "旧实现错处：%r" % [(n, g) for n, g, _ in old_wrong][:1])

    bad = [r for r in rows if not r[1]]
    print("卡片表格解析自测（issue #1 回归）")
    for name, ok, detail in rows:
        print(("  ✓ " if ok else "  × ") + name)
        if not ok or a.verbose:
            print("       " + detail)
    print("=" * 56)
    if bad:
        print("FAIL：%d/%d 条不过" % (len(bad), len(rows)))
        return 1
    if not old_wrong:
        print("FAIL：旧实现全过 —— 这些用例抓不住那个毛病，本自测在验假货")
        return 2
    print("PASS：%d 条全过，且旧实现会红（%d 条）" % (len(rows), len(old_wrong)))
    return 0


if __name__ == "__main__":
    try:
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    except Exception:
        pass
    sys.exit(main())
