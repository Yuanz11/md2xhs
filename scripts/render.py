#!/usr/bin/env python3
"""把一篇 Markdown 笔记渲染成小红书 3:4 图片（1 张封面 + 自动分页的内容页）。

品牌信息（昵称、署名、头像、版块和配色）都在 brand.json 里改。

用法：
    python render.py note.md --out 输出文件夹 [--brand brand.json] [--avatar 头像.jpg] [--chrome 浏览器路径]

依赖：pip install playwright，然后 playwright install chromium
     （或用 --chrome 指向本机已装的 Chrome / Chromium）
"""
import argparse
import base64
import html
import json
import mimetypes
import re
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent

# 预设配色：brand.json 里每个版块选一种
PALETTES = {
    "blue":   dict(band="#C8D7F4", accent="#2F5DA8", dot="#2F5DA8", mark="#F3D77A", boxbg="#EEF3FC", boxline="#2F5DA8"),
    "yellow": dict(band="#F3D77A", accent="#8A5A00", dot="#D9A21B", mark="#F3D77A", boxbg="#FFF8E1", boxline="#D9A21B"),
    "purple": dict(band="#C9B8F0", accent="#5B4596", dot="#5B4596", mark="#DCD0F5", boxbg="#F1ECFA", boxline="#5B4596"),
    "green":  dict(band="#BFE3CC", accent="#2F7A4D", dot="#3E9A63", mark="#CDEBD7", boxbg="#EEF8F1", boxline="#3E9A63"),
    "pink":   dict(band="#F6C9D3", accent="#A3405A", dot="#C9587A", mark="#F8D5DE", boxbg="#FDF0F3", boxline="#C9587A"),
    "gray":   dict(band="#E2E2E2", accent="#555555", dot="#888888", mark="#F3D77A", boxbg="#F4F4F2", boxline="#888888"),
}


def load_brand(path):
    brand = json.loads(Path(path).read_text(encoding="utf-8"))
    brand.setdefault("nickname", "你的昵称")
    brand.setdefault("signature", brand["nickname"])
    brand.setdefault("cover_prefix", "")
    brand.setdefault("avatar", "assets/avatar-placeholder.png")
    if not brand.get("sections"):
        sys.exit("brand.json 里至少要有一个版块（sections）")
    for name, conf in brand["sections"].items():
        c = conf.get("color") if isinstance(conf, dict) else conf
        if c not in PALETTES:
            sys.exit(f"版块「{name}」的配色 {c!r} 不存在，可选：{'、'.join(PALETTES)}")
    return brand

# ---------- Markdown 解析 ----------

def inline_runs(text):
    """把一行文字拆成 [(文字, 是否高亮)]，**加粗** 视为高亮。"""
    runs = []
    parts = re.split(r"(\*\*.+?\*\*)", text)
    for p in parts:
        if not p:
            continue
        if p.startswith("**") and p.endswith("**") and len(p) > 4:
            runs.append([p[2:-2], True])
        else:
            runs.append([p, False])
    return runs


def parse(md, base_dir):
    meta = {"section": None, "number": None, "title": None}
    blocks = []
    lines = md.replace("\r\n", "\n").split("\n")
    i = 0
    # 开头的元信息
    while i < len(lines):
        s = lines[i].strip()
        m = re.match(r"^(版块|编号)\s*[:：]\s*(.+)$", s)
        if m:
            meta["section" if m.group(1) == "版块" else "number"] = m.group(2).strip()
            i += 1
            continue
        if s == "":
            i += 1
            continue
        break

    para = []
    list_num = 0

    def flush_para():
        nonlocal para
        if para:
            blocks.append({"type": "p", "runs": inline_runs("".join(x.strip() for x in para))})
            para = []

    while i < len(lines):
        line = lines[i]
        s = line.strip()
        if s == "":
            flush_para(); list_num = 0; i += 1; continue
        if re.fullmatch(r"-{3,}|\*{3,}", s):
            flush_para(); list_num = 0
            blocks.append({"type": "break"}); i += 1; continue
        if s.startswith("# ") and not s.startswith("## "):
            flush_para(); meta["title"] = s[2:].strip(); i += 1; continue
        if s.startswith("## "):
            flush_para(); list_num = 0
            blocks.append({"type": "h2", "runs": inline_runs(s[3:].strip())}); i += 1; continue
        if s.startswith("```"):
            flush_para(); list_num = 0
            lang = s[3:].strip()
            code = []
            i += 1
            while i < len(lines) and not lines[i].strip().startswith("```"):
                code.append(lines[i]); i += 1
            i += 1
            blocks.append({"type": "code", "label": lang, "text": "\n".join(code)}); continue
        if s.startswith(":::"):
            flush_para(); list_num = 0
            label = s[3:].strip()
            body = []
            i += 1
            while i < len(lines) and lines[i].strip() != ":::":
                body.append(lines[i].strip()); i += 1
            i += 1
            blocks.append({"type": "hl", "label": label, "runs": inline_runs("".join(body))}); continue
        if s.startswith(">"):
            flush_para(); list_num = 0
            body = []
            while i < len(lines) and lines[i].strip().startswith(">"):
                body.append(lines[i].strip()[1:].strip()); i += 1
            blocks.append({"type": "quote", "runs": inline_runs("".join(body))}); continue
        m = re.match(r"^!\[(.*?)\]\((.+?)\)$", s)
        if m:
            flush_para(); list_num = 0
            alt, src = m.group(1), m.group(2).strip()
            blocks.append({"type": "img", "alt": alt, "src": to_data_uri(src, base_dir)}); i += 1; continue
        m = re.match(r"^(\d+)[.、]\s+(.+)$", s)
        if m:
            flush_para(); list_num += 1
            blocks.append({"type": "li", "num": f"{list_num:02d}", "runs": inline_runs(m.group(2))}); i += 1; continue
        m = re.match(r"^[-*+]\s+(.+)$", s)
        if m:
            flush_para(); list_num = 0
            blocks.append({"type": "li", "num": "·", "runs": inline_runs(m.group(1))}); i += 1; continue
        para.append(line); i += 1
    flush_para()
    return meta, blocks


def to_data_uri(src, base_dir):
    if src.startswith(("http://", "https://", "data:")):
        return src
    p = (base_dir / src).resolve()
    if not p.exists():
        print(f"[提示] 找不到图片：{src}，这一处会留空白图片位", file=sys.stderr)
        return ""
    mime = mimetypes.guess_type(p.name)[0] or "image/png"
    return f"data:{mime};base64," + base64.b64encode(p.read_bytes()).decode()


# ---------- 页面 ----------

def page_shell(colors, body):
    css = (ROOT / "assets" / "style.css").read_text(encoding="utf-8")
    vars_ = ";".join(f"--{k}:{v}" for k, v in colors.items())
    return f"""<!doctype html><html lang="zh-CN"><head><meta charset="utf-8">
<link href="https://fonts.googleapis.com/css2?family=Noto+Sans+SC:wght@400;500;700&family=Noto+Serif+SC:wght@600;900&family=JetBrains+Mono:wght@400&display=swap" rel="stylesheet">
<style>:root{{{vars_}}}{css}</style></head><body>{body}</body></html>"""


def esc_runs(runs):
    out = []
    for t, on in runs:
        t = html.escape(t).replace("&lt;br&gt;", "<br>")
        out.append(f'<span class="mark">{t}</span>' if on else t)
    return "".join(out)


def cover_html(meta, avatar, brand):
    title = esc_runs(inline_runs(meta.get("title") or ""))
    return f"""<div class="cover serif" id="cover">
<div class="chead"><div class="ctag sans"><span class="dot"></span>{html.escape(meta['section'])}</div><div class="cno">{html.escape((brand['cover_prefix'] + ' ' if brand['cover_prefix'] else '') + (meta['number'] or ''))}</div></div>
<h1 class="ctitle" id="ctitle">{title}</h1>
<div class="cfoot"><div class="csign sans">{html.escape(brand['signature'])}</div><img src="{avatar}" alt=""></div>
</div>"""


def content_page_html(inner, meta, avatar, n, total, brand):
    return f"""<div class="page serif">
<div class="footer sans"><div class="me"><img src="{avatar}" alt="">{html.escape(brand['nickname'])}</div>
<div class="pg"><span class="dot"></span><span class="sec">{html.escape(meta['section'])} {html.escape(meta['number'] or '')}</span><span class="num serif">· {n} / {total}</span></div></div>
<div class="content">{inner}</div>
</div>"""


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("markdown")
    ap.add_argument("--out", default="xhs_out")
    ap.add_argument("--brand", default=str(ROOT / "brand.json"), help="品牌配置文件")
    ap.add_argument("--avatar", default=None, help="临时换一个头像（默认用 brand.json 里的）")
    ap.add_argument("--chrome", default=None, help="本机 Chrome/Chromium 路径（可选）")
    args = ap.parse_args()

    md_path = Path(args.markdown).resolve()
    meta, blocks = parse(md_path.read_text(encoding="utf-8"), md_path.parent)
    brand = load_brand(args.brand)
    if meta["section"] not in brand["sections"]:
        sys.exit(f"版块必须是：{'、'.join(brand['sections'])}（现在是：{meta['section']}）")
    if not meta["title"]:
        sys.exit("缺少封面标题：用一行 `# 标题` 写在开头")
    conf = brand["sections"][meta["section"]]
    colors = PALETTES[conf.get("color") if isinstance(conf, dict) else conf]
    if args.avatar:
        avatar = to_data_uri(args.avatar, Path.cwd())
    else:
        avatar = to_data_uri(brand["avatar"], Path(args.brand).resolve().parent)
    out = Path(args.out); out.mkdir(parents=True, exist_ok=True)
    js = (HERE / "paginate.js").read_text(encoding="utf-8")

    from playwright.sync_api import sync_playwright
    with sync_playwright() as p:
        launch = {"executable_path": args.chrome} if args.chrome else {}
        browser = p.chromium.launch(**launch)
        page = browser.new_page(viewport={"width": 1080, "height": 1440}, device_scale_factor=1)

        # 1) 分页
        page.set_content(page_shell(colors, '<div class="serif" style="position:absolute;left:0;top:0"><div class="content" id="measure"></div></div>'), wait_until="domcontentloaded")
        page.evaluate("document.fonts.ready")
        page.add_script_tag(content=js)
        pages = page.evaluate("blocks => paginate(blocks)", blocks)
        total = len(pages)

        # 2) 封面
        page.set_content(page_shell(colors, cover_html(meta, avatar, brand)), wait_until="domcontentloaded")
        page.evaluate("document.fonts.ready")
        page.evaluate("""() => { const t=document.getElementById('ctitle'); let s=100;
            while (t.offsetHeight > 720 && s > 64) { s -= 4; t.style.fontSize = s + 'px'; } }""")
        page.screenshot(path=str(out / "00_封面.png"), clip={"x": 0, "y": 0, "width": 1080, "height": 1440})

        # 3) 内容页
        for n, inner in enumerate(pages, 1):
            doc = page_shell(colors, content_page_html(inner, meta, avatar, n, total, brand))
            (out / f"{n:02d}.html").write_text(doc, encoding="utf-8")
            page.set_content(doc, wait_until="domcontentloaded")
            page.evaluate("document.fonts.ready")
            page.screenshot(path=str(out / f"{n:02d}.png"), clip={"x": 0, "y": 0, "width": 1080, "height": 1440})
        browser.close()
    print(json.dumps({"cover": 1, "content_pages": total, "out": str(out.resolve())}, ensure_ascii=False))


if __name__ == "__main__":
    main()
