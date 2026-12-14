"""把已有 PNG 组织为本地图集；不重新绘制或修改数据图。"""
from __future__ import annotations

import html
import json
import os
from pathlib import Path

ROOT = Path(__file__).resolve().parent
os.environ.setdefault("MPLCONFIGDIR", str(ROOT / ".cache" / "matplotlib"))


def main():
    cards = []
    for path in sorted((ROOT / "configs").glob("*.json")):
        cfg = json.loads(path.read_text(encoding="utf-8"))
        stem = (path.parent / cfg["output"]).resolve()
        image = Path(str(stem) + ".png")
        if not image.exists():
            continue
        # 自定义输出可位于库外，使用文件的相对路径或 file URI。
        try:
            href = image.relative_to(ROOT).as_posix()
            pdf = Path(str(stem) + ".pdf").relative_to(ROOT).as_posix()
        except ValueError:
            href, pdf = image.as_uri(), Path(str(stem) + ".pdf").as_uri()
        from mcmplots.catalog import CATALOG
        title = CATALOG.get(cfg["kind"], cfg["kind"])
        cards.append(f'<article><h2>{html.escape(path.stem)} · {html.escape(title)}</h2>'
                     f'<a href="{html.escape(href, quote=True)}"><img loading="lazy" src="{html.escape(href, quote=True)}" alt="{html.escape(title)}"></a>'
                     f'<p><a href="{html.escape(pdf, quote=True)}">PDF</a> · '
                     f'<a href="configs/{html.escape(path.name, quote=True)}">配置 JSON</a></p></article>')
    document = '''<!doctype html><html lang="zh-CN"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>美赛 Python 绘图库 · 图集</title><style>
body{margin:32px auto;padding:0 22px;max-width:1500px;font-family:system-ui,sans-serif;background:#f5f7fa;color:#17283b}
h1{font-size:28px}header p{line-height:1.8}main{display:grid;grid-template-columns:repeat(auto-fit,minmax(350px,1fr));gap:22px}
article{background:white;border:1px solid #d8dfe8;border-radius:10px;padding:14px}h2{font-size:16px;font-weight:600}img{width:100%;display:block}a{color:#006b9b}
</style><header><h1>美赛 Python 绘图库</h1><p>26 种可复用模板。图形链接对应原尺寸PNG，PDF链接对应论文插图导出文件。<br>
全部示例数据为模拟数据。使用前应查阅 <a href="README.md">README</a>、<a href="环境配置指南.md">环境配置指南</a> 与 <a href="数据格式说明.md">数据格式说明</a>。</p></header><main>'''
    (ROOT / "图集.html").write_text(document + "\n".join(cards) + "</main></html>\n", encoding="utf-8")
    print(f"图集.html 已更新，含 {len(cards)} 张预览。")


if __name__ == "__main__":
    main()
