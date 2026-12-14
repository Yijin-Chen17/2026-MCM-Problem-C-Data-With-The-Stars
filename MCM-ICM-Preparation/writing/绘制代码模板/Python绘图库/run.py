#!/usr/bin/env python3
"""从任意当前目录运行；相对数据路径始终从配置文件所在目录解析。"""
from __future__ import annotations

import argparse
import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
os.environ.setdefault("MPLCONFIGDIR", str(ROOT / ".cache" / "matplotlib"))


def main():
    parser = argparse.ArgumentParser(description="美赛 Python 绘图库：选择配置后读取 CSV/Excel 并导出论文图。")
    group = parser.add_mutually_exclusive_group()
    group.add_argument("--config", type=Path, help="一份 JSON 配置；相对路径以当前终端目录为准")
    group.add_argument("--all", action="store_true", help="批量运行本库 configs/ 内全部配置")
    group.add_argument("--list", action="store_true", help="列出全部图型")
    parser.add_argument("--check", action="store_true", help="只校验输入与内存排版；单独使用时校验全部配置")
    parser.add_argument("--format", nargs="+", choices=["png", "pdf", "svg"], help="临时覆盖输出格式，如 --format pdf png")
    args = parser.parse_args()
    if args.list:
        from mcmplots.catalog import CATALOG
        for kind, name in CATALOG.items():
            print(f"{kind:15s} {name}")
        return 0
    if not (args.config or args.all or args.check):
        parser.print_help()
        return 0
    try:
        from mcmplots.engine import make_plot
    except ImportError as exc:
        print(f"依赖尚未安装或不兼容：{exc}\n先激活虚拟环境，再执行 python -m pip install -r requirements.txt", file=sys.stderr)
        return 2
    paths = [args.config] if args.config else sorted((ROOT / "configs").glob("*.json"))
    if not paths:
        print("没有找到配置。先运行 python build_examples.py 生成示例。", file=sys.stderr)
        return 2
    failures = 0
    for path in paths:
        try:
            outputs = make_plot(path, check=args.check, formats=args.format)
            print(f"[通过] {path.name}" + ("：输入与排版有效" if args.check else " → " + ", ".join(p.name for p in outputs)))
        except Exception as exc:
            failures += 1
            print(f"[失败] {path}：{exc}", file=sys.stderr)
    print(f"完成：{len(paths) - failures}/{len(paths)} 成功。")
    return 1 if failures else 0


if __name__ == "__main__":
    raise SystemExit(main())
