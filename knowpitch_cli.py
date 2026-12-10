#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""knowpitch 命令行入口：把知识阵容 JSON 渲染成 SVG 或 HTML 讲义。

安装后使用：
    pip install -e .
    knowpitch svg examples/machine_learning.json out.svg
    knowpitch html examples/machine_learning.json handout.html

渲染逻辑仍由 `skills/knowpitch/scripts/formation_diagram.py` 单源提供，
本文件只负责命令分发、路径定位和 HTML 外壳，不复制 SVG 渲染实现。
"""

from __future__ import annotations

import argparse
import html
import json
import os
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent


def _candidate_scripts():
    """按“源码树优先、安装数据次之”的顺序找单源渲染脚本。"""
    yield ROOT / "skills" / "knowpitch" / "scripts" / "formation_diagram.py"
    yield Path(sys.prefix) / "share" / "knowpitch" / "skills" / "formation_diagram.py"


def _find_script():
    for path in _candidate_scripts():
        if path.is_file():
            return path
    raise FileNotFoundError(
        "找不到 formation_diagram.py；请在 knowpitch 源码目录执行 pip install -e .，"
        "或重新安装包含脚本数据的包"
    )


POS_LABELS = {
    "GK": "门将",
    "RB": "右后卫",
    "CB": "中后卫",
    "LB": "左后卫",
    "WB": "翼卫",
    "CDM": "后腰",
    "CM": "中前卫",
    "CAM": "前腰",
    "AMD": "前腰",
    "LAM": "左前腰",
    "RAM": "右前腰",
    "LM": "左中场",
    "RM": "右中场",
    "LW": "左边锋",
    "RW": "右边锋",
    "CF": "中锋",
    "SS": "影锋",
}


def _load_team(path: str):
    """读取阵容 JSON；返回 (team, exit_code)。"""
    try:
        with open(path, "r", encoding="utf-8") as fp:
            team = json.load(fp)
    except FileNotFoundError:
        print(f"❌ 找不到输入文件：{path}", file=sys.stderr)
        return None, 2
    except json.JSONDecodeError as exc:
        print(
            f"❌ 输入 JSON 解析失败（第 {exc.lineno} 行第 {exc.colno} 列）：{exc.msg}",
            file=sys.stderr,
        )
        return None, 2
    except OSError as exc:
        print(f"❌ 读取输入文件失败：{exc}", file=sys.stderr)
        return None, 2

    if not isinstance(team, dict):
        print("❌ 输入 JSON 顶层必须是对象", file=sys.stderr)
        return None, 2
    return team, 0


def _render_svg(input_path: str, strict: bool):
    """调用单源 SVG 渲染脚本；返回 (退出码, svg 文本, stderr)。"""
    try:
        script = _find_script()
    except FileNotFoundError as exc:
        print(f"❌ {exc}", file=sys.stderr)
        return 2, "", ""
    env = {**os.environ, "PYTHONIOENCODING": "utf-8"}
    with tempfile.TemporaryDirectory() as tmp:
        svg_path = Path(tmp) / "diagram.svg"
        cmd = [sys.executable, str(script), input_path, str(svg_path)]
        if strict:
            cmd.append("--strict")
        proc = subprocess.run(
            cmd,
            capture_output=True,
            text=True,
            encoding="utf-8",
            env=env,
        )
        svg = svg_path.read_text(encoding="utf-8") if svg_path.is_file() else ""
        return proc.returncode, svg, proc.stderr


def _pos_label(pos: str) -> str:
    return POS_LABELS.get(pos, "未知位置")


def _team_section(team: dict, heading: str) -> str:
    """生成一个球队的 HTML 区块；所有用户字段统一转义。"""
    topic = html.escape(str(team.get("topic", "未命名主题")), quote=True)
    formation = html.escape(str(team.get("formation", "4-3-3")), quote=True)
    coach = team.get("coach") if isinstance(team.get("coach"), dict) else {}
    coach_name = html.escape(str(coach.get("name", "未设置")), quote=True)
    coach_desc = html.escape(str(coach.get("desc", "")), quote=True)
    players = team.get("players") if isinstance(team.get("players"), list) else []
    bench = team.get("bench") if isinstance(team.get("bench"), list) else []
    flow = team.get("flow") if isinstance(team.get("flow"), list) else []

    rows = []
    for idx, player in enumerate(players, start=1):
        if not isinstance(player, dict):
            continue
        pos = str(player.get("pos", ""))
        pos_esc = html.escape(pos, quote=True)
        name = html.escape(str(player.get("name", "")), quote=True)
        desc = html.escape(str(player.get("desc", "")), quote=True)
        rows.append(
            "<tr>"
            f"<td class=\"num\">{idx}</td>"
            f"<td><span class=\"pos\">{pos_esc}</span>"
            f"<span class=\"pos-label\">{_pos_label(pos)}</span></td>"
            f"<td class=\"player-name\">{name or '—'}</td>"
            f"<td class=\"muted\">{desc or '—'}</td>"
            "</tr>"
        )
    table = (
        "<table><thead><tr><th>#</th><th>位置</th><th>知识点</th><th>一句话</th></tr></thead>"
        f"<tbody>{''.join(rows) or '<tr><td colspan=\"4\" class=\"muted\">暂无球员</td></tr>'}</tbody></table>"
    )

    bench_cards = []
    for item in bench:
        if not isinstance(item, dict):
            continue
        name = html.escape(str(item.get("name", "")), quote=True)
        desc = html.escape(str(item.get("desc", "")), quote=True)
        bench_cards.append(
            f"<li><strong>{name or '—'}</strong>"
            f"<span>{desc or '进阶知识点'}</span></li>"
        )
    bench_html = (
        f"<ul class=\"bench-list\">{''.join(bench_cards)}</ul>"
        if bench_cards else "<p class=\"muted\">暂无替补知识点</p>"
    )

    flow_parts = []
    for code in flow:
        code_esc = html.escape(str(code), quote=True)
        flow_parts.append(
            f"<span class=\"chip\"><strong>{code_esc}</strong>"
            f"<small>{_pos_label(str(code))}</small></span>"
        )
    flow_html = (
        " <span class=\"arrow\">→</span> ".join(flow_parts)
        if flow_parts else "<p class=\"muted\">未设置学习路径</p>"
    )

    return f"""
    <section class="team">
      <div class="section-head">
        <div>
          <p class="eyebrow">TEAM SHEET</p>
          <h2>{heading}</h2>
          <p class="subtitle">{topic} · {formation}</p>
        </div>
        <div class="formation-badge">{formation}</div>
      </div>

      <div class="coach-card">
        <div class="coach-avatar">HC</div>
        <div>
          <p class="label">主教练 · 一句话核心思想</p>
          <h3>{coach_name}</h3>
          <p class="muted">{coach_desc or '—'}</p>
        </div>
      </div>

      <h3 class="subsection-title">首发阵容</h3>
      {table}

      <div class="two-col">
        <div>
          <h3 class="subsection-title">替补席</h3>
          {bench_html}
        </div>
        <div>
          <h3 class="subsection-title">学习路径</h3>
          <div class="flow">{flow_html}</div>
        </div>
      </div>
    </section>
    """


HTML_SHELL = """<!DOCTYPE html>
<html lang="zh-CN">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>__TITLE__</title>
<style>
:root {
  --ink: #19352a;
  --muted: #66756d;
  --green: #1f6b45;
  --green-soft: #e8f2ec;
  --line: #dfe8e2;
  --paper: #ffffff;
  --canvas: #edf4ef;
  --gold: #b8872f;
}
* { box-sizing: border-box; }
body {
  margin: 0;
  background: radial-gradient(circle at 10% 0%, #f6faf7 0, var(--canvas) 52%, #e5eee8 100%);
  color: var(--ink);
  font-family: "PingFang SC", "Microsoft YaHei", "Noto Sans CJK SC", system-ui, sans-serif;
  line-height: 1.6;
}
.page {
  width: min(1180px, calc(100% - 32px));
  margin: 28px auto;
  padding: clamp(22px, 4vw, 50px);
  background: var(--paper);
  border: 1px solid rgba(31, 107, 69, .12);
  border-radius: 24px;
  box-shadow: 0 18px 55px rgba(30, 70, 51, .12);
}
.hero {
  border-left: 7px solid var(--green);
  padding: 4px 0 4px 24px;
  margin-bottom: 24px;
}
.eyebrow {
  margin: 0 0 6px;
  color: var(--green);
  font-size: 11px;
  font-weight: 800;
  letter-spacing: .18em;
}
h1 {
  margin: 0;
  font-size: clamp(30px, 5vw, 52px);
  line-height: 1.12;
  letter-spacing: -.03em;
}
.lede {
  max-width: 800px;
  margin: 14px 0 0;
  color: var(--muted);
  font-size: 15px;
}
figure.diagram {
  margin: 26px 0 30px;
  padding: 12px;
  overflow: auto;
  background: #f8fbf8;
  border: 1px solid var(--line);
  border-radius: 16px;
}
figure.diagram svg { display: block; width: 100%; height: auto; }
.team { margin-top: 30px; }
.section-head {
  display: flex;
  align-items: flex-start;
  justify-content: space-between;
  gap: 16px;
  padding-bottom: 12px;
  border-bottom: 1px solid var(--line);
}
h2 { margin: 0; font-size: 28px; }
h3 { margin: 0; font-size: 18px; }
.subtitle { margin: 4px 0 0; color: var(--muted); font-size: 14px; }
.formation-badge {
  flex: none;
  padding: 8px 13px;
  color: var(--green);
  background: var(--green-soft);
  border: 1px solid #c9dfd1;
  border-radius: 999px;
  font-size: 15px;
  font-weight: 800;
  letter-spacing: .08em;
}
.coach-card {
  display: flex;
  gap: 15px;
  align-items: center;
  margin: 20px 0 22px;
  padding: 16px;
  background: #f3f8f5;
  border: 1px solid var(--line);
  border-radius: 14px;
}
.coach-avatar {
  display: grid;
  flex: none;
  width: 48px;
  height: 48px;
  place-items: center;
  color: #fff;
  background: var(--green);
  border-radius: 50%;
  font-size: 13px;
  font-weight: 800;
  letter-spacing: .08em;
}
.label { margin: 0 0 2px; color: var(--muted); font-size: 12px; }
.coach-card h3 { margin: 0 0 2px; font-size: 21px; }
.coach-card .muted { margin: 0; }
.muted { color: var(--muted); }
.subsection-title { margin: 22px 0 9px; font-size: 17px; }
table {
  width: 100%;
  border-collapse: collapse;
  font-size: 14px;
}
th {
  padding: 9px 10px;
  color: var(--muted);
  background: #f7faf8;
  border-bottom: 1px solid var(--line);
  font-size: 12px;
  text-align: left;
}
td { padding: 10px; border-bottom: 1px solid #edf2ef; vertical-align: top; }
td.num { width: 36px; color: #9aaba1; font-variant-numeric: tabular-nums; }
.pos {
  display: inline-block;
  min-width: 34px;
  margin-right: 6px;
  padding: 2px 6px;
  color: #fff;
  background: var(--green);
  border-radius: 5px;
  font-size: 11px;
  font-weight: 800;
  text-align: center;
}
.pos-label { color: var(--muted); font-size: 12px; }
.player-name { font-weight: 700; }
.two-col {
  display: grid;
  grid-template-columns: minmax(0, 1fr) minmax(0, 1fr);
  gap: 24px;
  margin-top: 8px;
}
.bench-list {
  display: grid;
  gap: 8px;
  margin: 0;
  padding: 0;
  list-style: none;
}
.bench-list li {
  padding: 10px 12px;
  background: #f7faf8;
  border: 1px solid var(--line);
  border-radius: 10px;
}
.bench-list li strong { display: block; font-size: 14px; }
.bench-list li span { color: var(--muted); font-size: 12px; }
.flow { display: flex; flex-wrap: wrap; align-items: center; gap: 6px; }
.chip {
  display: inline-flex;
  gap: 5px;
  align-items: baseline;
  padding: 6px 9px;
  color: var(--green);
  background: var(--green-soft);
  border: 1px solid #c9dfd1;
  border-radius: 8px;
  font-size: 12px;
  font-weight: 700;
}
.chip small { color: var(--muted); font-weight: 400; }
.arrow { color: var(--gold); font-weight: 800; }
footer {
  margin-top: 34px;
  padding-top: 16px;
  color: #8a9a90;
  border-top: 1px solid var(--line);
  font-size: 12px;
}
@media (max-width: 760px) {
  .page { width: calc(100% - 18px); margin: 9px auto; padding: 20px 16px; border-radius: 16px; }
  .two-col { grid-template-columns: 1fr; gap: 8px; }
  table { font-size: 13px; }
  td { padding: 8px 6px; }
}
@media print {
  body { background: #fff; }
  .page { width: 100%; margin: 0; border: 0; box-shadow: none; }
  figure.diagram { break-inside: avoid; }
}
</style>
</head>
<body>
<main class="page">
  <header class="hero">
    <p class="eyebrow">KNOWPITCH · 阵型学习法</p>
    <h1>__TITLE__</h1>
    <p class="lede">把知识拆成一支球队：先看阵型，再按位置读知识点，最后沿学习路径从后场推进到结论。</p>
  </header>

  <figure class="diagram">
    __SVG__
  </figure>

  __SECTIONS__

  <footer>由 KnowPitch 生成 · Put your knowledge on the pitch.</footer>
</main>
</body>
</html>
"""


def _build_html(team: dict, svg: str, custom_title=None) -> str:
    topic = str(team.get("topic", "未命名主题"))
    formation = str(team.get("formation", "4-3-3"))
    title = (custom_title or f"{topic} · 阵型学习讲义").strip()
    sections = [_team_section(team, "首发阵容")]
    b_team = team.get("b_team")
    if isinstance(b_team, dict):
        sections.append(_team_section(b_team, "B 队 · 首发阵容"))
    return (
        HTML_SHELL
        .replace("__SECTIONS__", "\n".join(sections))
        .replace("__SVG__", svg)
        .replace("__TITLE__", html.escape(title, quote=True))
    )


def _write_html(args) -> int:
    team, rc = _load_team(args.input)
    if team is None:
        return rc

    rc, svg, stderr = _render_svg(args.input, args.strict)
    if rc == 2:
        if stderr.strip():
            print(stderr.rstrip(), file=sys.stderr)
        return 2
    if not svg.strip():
        print("❌ SVG 渲染结果为空，未生成 HTML", file=sys.stderr)
        return 2

    page = _build_html(team, svg, args.title)
    try:
        Path(args.output).write_text(page, encoding="utf-8")
    except OSError as exc:
        print(f"❌ 写入 HTML 失败：{exc}", file=sys.stderr)
        return 2

    print(f"✅ 已生成 HTML 讲义: {args.output}")
    if stderr.strip():
        print(stderr.rstrip(), file=sys.stderr)
    return 3 if rc == 3 else 0


def build_parser():
    parser = argparse.ArgumentParser(
        prog="knowpitch",
        description="把知识阵容 JSON 渲染成足球场阵型图或可分享的 HTML 讲义",
    )
    sub = parser.add_subparsers(dest="command", required=True)

    svg = sub.add_parser("svg", help="从 JSON 生成 SVG")
    svg.add_argument("input", help="输入阵容 JSON 路径")
    svg.add_argument("output", help="输出 SVG 路径")
    svg.add_argument(
        "--strict",
        action="store_true",
        help="存在任何警告时以退出码 3 结束（交付前自检用）",
    )

    handout = sub.add_parser("html", help="从 JSON 生成单文件 HTML 讲义")
    handout.add_argument("input", help="输入阵容 JSON 路径")
    handout.add_argument("output", help="输出 HTML 路径")
    handout.add_argument(
        "--title",
        help="自定义讲义标题（默认使用主题名）",
    )
    handout.add_argument(
        "--strict",
        action="store_true",
        help="存在任何警告时以退出码 3 结束（HTML 仍会写出便于排查）",
    )
    return parser


def main(argv=None):
    args = build_parser().parse_args(argv)
    if args.command == "html":
        return _write_html(args)
    if args.command != "svg":
        return 2

    try:
        script = _find_script()
    except FileNotFoundError as exc:
        print(f"❌ {exc}", file=sys.stderr)
        return 2

    cmd = [sys.executable, str(script), args.input, args.output]
    if args.strict:
        cmd.append("--strict")
    return subprocess.run(cmd).returncode


if __name__ == "__main__":
    raise SystemExit(main())
