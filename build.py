#!/usr/bin/env python3
"""Собирает статический сайт проекта «Вектор» из markdown-файлов в папку docs/.

Запуск:  python3 build.py        (нужна библиотека markdown: pip install markdown)
"""
import html
import json
import re
import shutil
from datetime import date
from pathlib import Path

import markdown

ROOT = Path(__file__).parent
SRC_MAIN = ROOT / "Направления.md"
SRC_CHECK = ROOT / "Проверить.md"
SRC_DIRS = ROOT / "направления"
SITE = ROOT / "site"
OUT = ROOT / "docs"

REPO_URL = "https://github.com/linguatron/vector"
SITE_TITLE = "Вектор"

# Google Tag (контейнер GTM), вставляется в <head> каждой страницы
GOOGLE_TAG = """<script async src="https://www.googletagmanager.com/gtm.js?id=GTM-WGSHM7MJ"></script>
<script>
  window.dataLayer = window.dataLayer || [];
  function gtag(){dataLayer.push(arguments);}
  gtag('js', new Date());
</script>"""
TAGLINE = "Куда направить усилия сверхинтеллекта, чтобы принести человечеству пользу"

SLUGS = {1: "health", 2: "science", 3: "energy", 4: "food", 5: "education", 6: "development",
         7: "governance", 8: "ai-safety", 9: "engineering", 10: "ecology", 11: "space", 12: "society"}
HUES = {1: 350, 2: 262, 3: 32, 4: 96, 5: 205, 6: 18, 7: 232, 8: 0, 9: 186, 10: 138, 11: 280, 12: 322}
FIELDS = ["Задача", "Почему важно", "Что уже есть", "Открытые задачи", "Первые шаги", "Метрики успеха", "Риски"]

TR = {'а': 'a', 'б': 'b', 'в': 'v', 'г': 'g', 'д': 'd', 'е': 'e', 'ё': 'e', 'ж': 'zh', 'з': 'z', 'и': 'i', 'й': 'y',
      'к': 'k', 'л': 'l', 'м': 'm', 'н': 'n', 'о': 'o', 'п': 'p', 'р': 'r', 'с': 's', 'т': 't', 'у': 'u', 'ф': 'f',
      'х': 'h', 'ц': 'c', 'ч': 'ch', 'ш': 'sh', 'щ': 'sch', 'ъ': '', 'ы': 'y', 'ь': '', 'э': 'e', 'ю': 'yu', 'я': 'ya'}


def slug(s: str) -> str:
    s = ''.join(TR.get(c, c) for c in s.lower())
    return re.sub(r'[^a-z0-9]+', '-', s).strip('-')


def md(text: str) -> str:
    return markdown.markdown(text, extensions=["tables", "sane_lists"])


def md_inline(text: str) -> str:
    out = md(text)
    if out.startswith("<p>") and out.endswith("</p>") and out.count("<p>") == 1:
        out = out[3:-4]
    return out


def esc(s: str) -> str:
    return html.escape(s, quote=True)


def autolink(h: str) -> str:
    return re.sub(r'(?<!["\'>])(https?://[^\s<)\]]+)',
                  lambda m: f'<a href="{m.group(1)}" rel="noopener" target="_blank">{m.group(1)}</a>', h)


def dir_href(num: int, rel: str) -> str:
    return f"{rel}directions/{num:02d}-{SLUGS[num]}.html"


def rewrite_links(h: str, rel: str) -> str:
    h = re.sub(r'href="направления/(\d\d)-[^"]+\.md"', lambda m: f'href="{dir_href(int(m.group(1)), rel)}"', h)
    h = h.replace('href="Проверить.md"', f'href="{rel}verification.html"')
    return h


# ---------------------------------------------------------------- parsing

def split_sections(lines):
    sections, cur = [], None
    for l in lines:
        if l.startswith("## "):
            cur = {"title": l[3:].strip(), "lines": []}
            sections.append(cur)
        elif cur is not None:
            cur["lines"].append(l)
    return sections


def parse_fields(lines):
    rx = re.compile(r"^\*\*(" + "|".join(map(re.escape, FIELDS)) + r")\.?\*\*\s*(.*)$")
    fields, cur = {}, None
    for l in lines:
        m = rx.match(l)
        if m:
            cur = m.group(1)
            fields[cur] = [m.group(2)] if m.group(2) else []
        elif cur:
            fields[cur].append(l)
    return {k: "\n".join(v).strip() for k, v in fields.items()}


def parse_direction(path: Path):
    lines = path.read_text(encoding="utf-8").splitlines()
    m = re.match(r"^# (\d+)\. (.+)$", lines[0])
    num, title = int(m.group(1)), m.group(2).strip()
    i, intro = 1, []
    while i < len(lines) and not lines[i].startswith("## "):
        intro.append(lines[i])
        i += 1
    state = links = avoid = []
    projects = []
    for s in split_sections(lines[i:]):
        t = s["title"]
        if t.startswith("Состояние"):
            state = s["lines"]
        elif t == "Проекты":
            p = None
            for l in s["lines"]:
                if l.startswith("### "):
                    p = {"name": l[4:].strip().rstrip("."), "lines": []}
                    projects.append(p)
                elif p is not None:
                    p["lines"].append(l)
        elif t.startswith("Связи"):
            links = s["lines"]
        elif t.startswith("Чего избегать"):
            avoid = s["lines"]
    for p in projects:
        p["fields"] = parse_fields(p["lines"])
        p["id"] = slug(p["name"])
    return {"num": num, "title": title, "slug": SLUGS[num], "hue": HUES[num],
            "intro": "\n".join(intro).strip(), "state": "\n".join(state).strip(),
            "projects": projects, "links": "\n".join(links).strip(), "avoid": "\n".join(avoid).strip()}


def parse_main(path: Path):
    lines = path.read_text(encoding="utf-8").splitlines()
    i, intro = 1, []
    while i < len(lines) and not lines[i].startswith("## "):
        intro.append(lines[i])
        i += 1
    data = {"intro": [p.strip() for p in "\n".join(intro).split("\n\n") if p.strip() and p.strip() != "---"],
            "criteria": "", "directions": {}, "donts": "", "priorities": "", "usage": ""}
    for s in split_sections(lines[i:]):
        t, body = s["title"], "\n".join(s["lines"]).strip()
        body = re.sub(r"\n-{3,}\s*$", "", body).strip()
        m = re.match(r"^(\d+)\. (.+)$", t)
        if m:
            num = int(m.group(1))
            lead, items = [], []
            for l in s["lines"]:
                if l.startswith("Подробно:") or not l.strip() or l.strip() == "---":
                    continue
                mm = re.match(r"^- \*\*(.+?)\.?\*\*\s*(.*)$", l)
                if mm:
                    items.append((mm.group(1).strip(), mm.group(2).strip()))
                elif not items:
                    lead.append(l.strip())
            data["directions"][num] = {"title": m.group(2).strip(), "lead": " ".join(lead), "items": items}
        elif t.startswith("Критерии"):
            data["criteria"] = body
        elif t.startswith("Чего не делать"):
            data["donts"] = body
        elif t.startswith("Приоритеты"):
            data["priorities"] = body
        elif t.startswith("Как пользоваться"):
            data["usage"] = body
    return data


# ---------------------------------------------------------------- layout

def page(*, title, desc, body, rel, hue=None, active="", extra_head=""):
    style = f' style="--hue:{hue}"' if hue is not None else ""
    nav = [("index.html#directions", "Направления", "directions"),
           ("index.html#criteria", "Критерии", "criteria"),
           ("verification.html", "Проверка фактов", "verification")]
    nav_html = "".join(f'<a href="{rel}{h}"{" class=\"on\"" if a == active else ""}>{t}</a>' for h, t, a in nav)
    return f"""<!DOCTYPE html>
<html lang="ru" data-theme="dark">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
{GOOGLE_TAG}
<title>{esc(title)}</title>
<meta name="description" content="{esc(desc)}">
<meta property="og:title" content="{esc(title)}">
<meta property="og:description" content="{esc(desc)}">
<meta property="og:type" content="website">
<meta name="theme-color" content="#0a0c11">
<link rel="icon" href="{rel}assets/favicon.svg" type="image/svg+xml">
<link rel="preconnect" href="https://fonts.googleapis.com">
<link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
<link href="https://fonts.googleapis.com/css2?family=Golos+Text:wght@400;500;600&family=Unbounded:wght@500;700;800&display=swap" rel="stylesheet">
<link rel="stylesheet" href="{rel}assets/style.css">
<script>try{{var t=localStorage.getItem('theme');if(t)document.documentElement.dataset.theme=t;else if(matchMedia('(prefers-color-scheme: light)').matches)document.documentElement.dataset.theme='light';}}catch(e){{}}</script>
{extra_head}
</head>
<body{style}>
<a class="skip" href="#main">К содержанию</a>
<header class="top">
  <a class="brand" href="{rel}index.html"><span class="brand-mark" aria-hidden="true">→</span>Вектор</a>
  <nav class="topnav">{nav_html}<a href="{REPO_URL}" rel="noopener" target="_blank">GitHub</a></nav>
  <button class="theme" id="theme" type="button" aria-label="Переключить тему"><span class="sun">☀</span><span class="moon">☾</span></button>
</header>
<main id="main">
{body}
</main>
<footer class="foot">
  <div class="wrap foot-in">
    <div><strong>Вектор.</strong> {TAGLINE}. Документ живой: направления добавляются, проекты уточняются, приоритеты пересматриваются.</div>
    <div class="foot-meta"><a href="{REPO_URL}" rel="noopener" target="_blank">Исходники на GitHub</a> · <a href="{rel}verification.html">Проверка фактов</a> · сборка {date.today().isoformat()}</div>
  </div>
</footer>
<script src="{rel}assets/app.js" defer></script>
</body>
</html>
"""


# ---------------------------------------------------------------- home

def build_home(main, dirs, facts_checked):
    rel = ""
    total_projects = sum(len(d["projects"]) for d in dirs.values())
    intro_html = "".join(f"<p>{md_inline(p)}</p>" for p in main["intro"][:1])

    cards = []
    for num in sorted(main["directions"]):
        d = main["directions"][num]
        full = dirs[num]
        href = dir_href(num, rel)
        lead = d["lead"] or (full["intro"].split(". ")[0] + ".")
        chips = "".join(
            f'<a class="chip" href="{href}#{p["id"]}" data-s="{esc((p["name"] + " " + p["fields"].get("Задача", "")).lower())}">{esc(p["name"])}</a>'
            for p in full["projects"])
        search = " ".join([d["title"], lead] + [n + " " + t for n, t in d["items"]]).lower()
        cards.append(f"""
<article class="dir reveal" style="--hue:{HUES[num]}" data-s="{esc(search)}">
  <a class="dir-head" href="{href}">
    <span class="num">{num:02d}</span>
    <span class="dir-title">{esc(d["title"])}</span>
    <span class="dir-count">{len(full["projects"])} проектов</span>
  </a>
  <p class="dir-lead">{md_inline(lead)}</p>
  <div class="chips">{chips}</div>
  <a class="more" href="{href}">Открыть направление <span aria-hidden="true">→</span></a>
</article>""")

    crit_html = rewrite_links(md(main["criteria"]), rel)
    crit_html = re.sub(r"<ol>(.*?)</ol>", lambda m: '<ol class="criteria">' + m.group(1) + "</ol>", crit_html, flags=re.S)
    donts_html = md(main["donts"])
    pri_html = rewrite_links(md(main["priorities"]), rel)
    pri_html = pri_html.replace("<table>", '<div class="table-wrap"><table>').replace("</table>", "</table></div>")
    # link direction names in the priorities table
    for num in sorted(main["directions"]):
        short = main["directions"][num]["title"].split(",")[0].split(" и ")[0]
    usage_html = rewrite_links(md(main["usage"]), rel)

    body = f"""
<section class="hero">
  <canvas id="field" aria-hidden="true"></canvas>
  <div class="hero-in">
    <p class="kicker">Список направлений · {date.today().year}</p>
    <h1 class="title">Вектор</h1>
    <p class="sub">{esc(TAGLINE)}.</p>
    <div class="cta">
      <a class="btn primary" href="#directions">К направлениям</a>
      <a class="btn" href="#criteria">Как отбирались</a>
    </div>
    <ul class="stats">
      <li><b>{len(dirs)}</b><span>направлений</span></li>
      <li><b>{total_projects}</b><span>проектов</span></li>
      <li><b>{facts_checked or "—"}</b><span>фактов сверено</span></li>
    </ul>
  </div>
  <a class="scroll-hint" href="#about" aria-label="Вниз">↓</a>
</section>

<section class="wrap about" id="about">
  <div class="about-grid">
    <div class="about-text">{intro_html}
      <p>Это не прогноз и не манифест, а рабочий список: что именно нужно построить, что уже есть, какие задачи открыты и как понять, что получилось. Каждое направление разворачивается в отдельную страницу с проектами, метриками и рисками.</p>
    </div>
    <ul class="about-points">
      <li><b>Рычаг интеллекта.</b> Отобраны задачи, где узкое место — мышление и знание, а не деньги или политическая воля.</li>
      <li><b>Проверяемость.</b> У каждого проекта есть метрики успеха и первые шаги на ближайший год.</li>
      <li><b>Честность.</b> Факты сверены с первоисточниками, непроверенное помечено.</li>
    </ul>
  </div>
</section>

<section class="wrap" id="directions">
  <div class="sec-head">
    <h2>12 направлений</h2>
    <label class="search"><span aria-hidden="true">⌕</span><input id="q" type="search" placeholder="Найти проект: термояд, наставник, антибиотики…" autocomplete="off"><span class="count" id="count"></span></label>
  </div>
  <div class="dirs" id="dirs">{"".join(cards)}</div>
  <p class="empty" id="empty" hidden>Ничего не найдено. Попробуйте другое слово.</p>
</section>

<section class="wrap" id="criteria">
  <div class="sec-head"><h2>Критерии отбора</h2></div>
  <div class="prose crit">{crit_html}</div>
</section>

<section class="wrap" id="priorities">
  <div class="sec-head"><h2>Приоритеты на старт</h2></div>
  <div class="prose">{pri_html}</div>
</section>

<section class="wrap two">
  <div class="card danger" id="donts">
    <h2>Чего не делать</h2>
    <div class="prose">{donts_html}</div>
  </div>
  <div class="card" id="usage">
    <h2>Как пользоваться списком</h2>
    <div class="prose">{usage_html}</div>
  </div>
</section>
"""
    return page(title=f"{SITE_TITLE} — {TAGLINE}", desc=TAGLINE + ". 12 направлений, " + str(total_projects) + " проектов, критерии отбора и приоритеты.",
                body=body, rel=rel, active="directions")


# ---------------------------------------------------------------- direction page

def field_block(label, content, cls=""):
    if not content:
        return ""
    inner = md(content)
    return f'<div class="field {cls}"><div class="field-label">{label}</div>{inner}</div>'


def build_direction(d, dirs, main):
    rel = "../"
    num = d["num"]
    prev_num = num - 1 if num > 1 else max(dirs)
    next_num = num + 1 if num < max(dirs) else 1
    prev_d, next_d = dirs[prev_num], dirs[next_num]

    toc_projects = "".join(f'<li><a href="#{p["id"]}"><span class="toc-i">{i + 1}</span>{esc(p["name"])}</a></li>'
                           for i, p in enumerate(d["projects"]))
    toc = f"""
<aside class="toc" aria-label="Содержание">
  <div class="toc-title">На этой странице</div>
  <ul>
    <li><a href="#state">Состояние на конец 2026</a></li>
    <li class="toc-group">Проекты</li>
    {toc_projects}
    <li><a href="#links">Связи с другими направлениями</a></li>
    <li><a href="#avoid">Чего избегать</a></li>
  </ul>
</aside>"""

    projects_html = []
    for i, p in enumerate(d["projects"]):
        f = p["fields"]
        projects_html.append(f"""
<article class="project reveal" id="{p["id"]}">
  <header class="project-head">
    <span class="idx">{i + 1:02d}</span>
    <h3>{esc(p["name"])}</h3>
    <a class="anchor" href="#{p["id"]}" aria-label="Ссылка на проект">#</a>
  </header>
  {field_block("Задача", f.get("Задача", ""), "lead")}
  <div class="grid2">
    {field_block("Почему важно", f.get("Почему важно", ""))}
    {field_block("Что уже есть", f.get("Что уже есть", ""))}
  </div>
  <div class="grid3">
    {field_block("Открытые задачи", f.get("Открытые задачи", ""), "list")}
    {field_block("Первые шаги", f.get("Первые шаги", ""), "list")}
    {field_block("Метрики успеха", f.get("Метрики успеха", ""), "list")}
  </div>
  {field_block("Риски", f.get("Риски", ""), "risk")}
</article>""")

    intro_html = md(d["intro"])
    body = f"""
<section class="dhero">
  <div class="wrap">
    <nav class="crumbs"><a href="{rel}index.html">Вектор</a><span>/</span><a href="{rel}index.html#directions">Направления</a><span>/</span><span>{num:02d}</span></nav>
    <div class="dhero-row">
      <span class="dnum">{num:02d}</span>
      <div>
        <h1>{esc(d["title"])}</h1>
        <div class="dmeta">{len(d["projects"])} проектов · <a href="#state">состояние</a> · <a href="#links">связи</a></div>
      </div>
    </div>
    <div class="dintro prose">{intro_html}</div>
  </div>
</section>

<div class="wrap layout">
  {toc}
  <div class="content">
    <section class="block" id="state">
      <h2>Состояние на конец 2026 года</h2>
      <div class="prose state">{md(d["state"])}</div>
    </section>

    <section class="block" id="projects">
      <h2>Проекты</h2>
      {"".join(projects_html)}
    </section>

    <section class="two tight">
      <div class="card" id="links">
        <h2>Связи с другими направлениями</h2>
        <div class="prose">{md(d["links"])}</div>
      </div>
      <div class="card danger" id="avoid">
        <h2>Чего избегать</h2>
        <div class="prose">{md(d["avoid"])}</div>
      </div>
    </section>

    <nav class="pager">
      <a class="pager-a prev" href="{dir_href(prev_num, rel)}" style="--hue:{prev_d["hue"]}"><span class="pager-k">← Предыдущее</span><span class="pager-t">{prev_num:02d} · {esc(prev_d["title"])}</span></a>
      <a class="pager-a next" href="{dir_href(next_num, rel)}" style="--hue:{next_d["hue"]}"><span class="pager-k">Следующее →</span><span class="pager-t">{next_num:02d} · {esc(next_d["title"])}</span></a>
    </nav>
  </div>
</div>
"""
    desc = re.sub(r"\s+", " ", re.sub(r"[*_`]", "", d["intro"]))[:200]
    return page(title=f"{num:02d}. {d['title']} — {SITE_TITLE}", desc=desc, body=body, rel=rel, hue=d["hue"], active="directions")


# ---------------------------------------------------------------- verification page

def build_verification(text):
    rel = ""
    lines = text.splitlines()
    title = lines[0].lstrip("# ").strip()
    body_md = "\n".join(lines[1:])
    h = md(body_md)
    h = autolink(rewrite_links(h, rel))
    h = h.replace("<table>", '<div class="table-wrap"><table>').replace("</table>", "</table></div>")
    body = f"""
<section class="dhero plain">
  <div class="wrap">
    <nav class="crumbs"><a href="{rel}index.html">Вектор</a><span>/</span><span>Проверка фактов</span></nav>
    <h1>{esc(title)}</h1>
  </div>
</section>
<div class="wrap narrow">
  <article class="prose verify">{h}</article>
</div>
"""
    return page(title=f"Проверка фактов — {SITE_TITLE}", desc="Журнал сверки фактов с первоисточниками: что подтверждено, исправлено и осталось непроверенным.",
                body=body, rel=rel, active="verification")


# ---------------------------------------------------------------- main

def main():
    if OUT.exists():
        shutil.rmtree(OUT)
    (OUT / "directions").mkdir(parents=True)
    (OUT / "assets").mkdir()
    for f in SITE.iterdir():
        shutil.copy(f, OUT / "assets" / f.name)
    (OUT / ".nojekyll").write_text("")

    dirs = {}
    for p in sorted(SRC_DIRS.glob("*.md")):
        d = parse_direction(p)
        dirs[d["num"]] = d
    main_data = parse_main(SRC_MAIN)
    check_text = SRC_CHECK.read_text(encoding="utf-8")
    m = re.search(r"Проверялось по списку\s*\|\s*(\d+)", check_text)
    facts_checked = int(m.group(1)) if m else None

    (OUT / "index.html").write_text(build_home(main_data, dirs, facts_checked), encoding="utf-8")
    for d in dirs.values():
        (OUT / "directions" / f"{d['num']:02d}-{d['slug']}.html").write_text(build_direction(d, dirs, main_data), encoding="utf-8")
    (OUT / "verification.html").write_text(build_verification(check_text), encoding="utf-8")

    index = [{"num": d["num"], "title": d["title"], "url": dir_href(d["num"], ""),
              "projects": [{"name": p["name"], "id": p["id"]} for p in d["projects"]]} for d in dirs.values()]
    (OUT / "index.json").write_text(json.dumps(index, ensure_ascii=False, indent=1), encoding="utf-8")
    n = sum(len(d["projects"]) for d in dirs.values())
    print(f"built: {len(dirs)} directions, {n} projects → {OUT}")


if __name__ == "__main__":
    main()
