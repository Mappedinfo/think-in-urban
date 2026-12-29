#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""用 DOI 注册机构（Crossref / DataCite）的真实元数据生成并核对 APA 第 7 版参考文献表。

为什么要有它：语言模型"记得"的文献信息经常错——作者拼错、年份差一两年、卷期页对不上，
甚至 DOI 真实存在却指向另一篇论文。按标题检索的工具（paper-fetch、Crossref search）也会把
经典标题解析到同名的高仿论文。一条格式漂亮但实际不存在的引用，比没有引用更糟。
所以本 skill 的文献表不手写，只走这条链：

    找候选（paper-fetch / search / OpenAlex）→ add 三道闸（作者、年份、题目）→ build 生成 → check 核对正文

用法（在 skill 目录下运行）：
    python scripts/build_references.py search "Batty 2008 size scale shape of cities" [-n 5]
    python scripts/build_references.py find-book "The death and life of great American cities" Jacobs 1961
    python scripts/build_references.py show 10.xxxx/yyy
    python scripts/build_references.py add 10.xxxx/yyy --author Batty --year 2008 --expect "size, scale, and shape of cities"
                                             --theme "城市标度律" [--note 要点] [--caveat 引用边界] [--cite-as 缩写]
    python scripts/build_references.py add-batch plan.json     # 批量；拒绝的写回 plan.json.rejected.json
    python scripts/build_references.py note 10.xxxx/yyy --theme "城市标度律" --note "这篇说了什么" --caveat "不能拿它证明什么"
    python scripts/build_references.py add-manual --type book --authors "Jacobs, Jane" --year 1961
                                             --title "..." --publisher "Random House" --isbn ... --theme ...
    python scripts/build_references.py list
    python scripts/build_references.py remove 10.xxxx/yyy
    python scripts/build_references.py build
    python scripts/build_references.py check [--online]

文件：
    references/sources.json    文献清单，唯一事实来源：DOI + 主题 + 要点 + 注册元数据快照
    references/references.md   build 生成，请勿手改
    references/source-notes.md build 生成（按主题分组的要点卡），请勿手改

退出码：check 发现正文里有文献表之外的引用时为 1。
"""
import argparse
import html
import json
import os
import re
import sys
import time
import unicodedata
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

for _s in (sys.stdout, sys.stderr):
    try:
        _s.reconfigure(encoding="utf-8")
    except (AttributeError, ValueError):
        pass

MAILTO = "think-skills@example.com"
UA = f"think-skills-reference-builder/1.0 (mailto:{MAILTO})"
SKILL_DIR = Path(__file__).resolve().parents[1]
REF_DIR = SKILL_DIR / "references"
ZH_DIR = SKILL_DIR / "zh"
ZH_REF_DIR = ZH_DIR / "references"
SOURCES = REF_DIR / "sources.json"
REFERENCES = REF_DIR / "references.md"
NOTES = REF_DIR / "source-notes.md"
ZH_REFERENCES = ZH_REF_DIR / "references.md"
ZH_NOTES = ZH_REF_DIR / "source-notes.md"
GENERATED = {"references.md", "source-notes.md"}


def openalex_key():
    """OpenAlex 的 API key（find-book 和摘要用它，带 key 配额更高）：系统环境变量 OPENALEX_API_KEY 优先，
    其次是 skill 目录或工作区根目录的 .env（KEY=VALUE 一行）。"""
    key = os.environ.get("OPENALEX_API_KEY", "").strip()
    if key:
        return key
    for p in (SKILL_DIR / ".env", SKILL_DIR.parent / ".env"):
        if p.exists():
            for line in p.read_text(encoding="utf-8").splitlines():
                if line.strip().startswith("OPENALEX_API_KEY") and "=" in line:
                    return line.split("=", 1)[1].strip().strip("\"'")
    return ""


OPENALEX_KEY = openalex_key()

# 标题转 sentence case 时保留大写的词。专有名词靠这张表兜底，漏掉的用条目的 override.title 修正。
KEEP = set("""
Africa African America American Amsterdam Arabic Asia Asian Athens Atlanta Australia Australian Austria Austrian
Barcelona Bayesian Bayes Beijing Bellman Berlin Bologna Boston Brazil Brazilian Brisbane Britain British
California Canada Canadian Cartesian Chicago China Chinese Christian Copenhagen Cuban Cyprus Czech
Detroit Dutch
Earth England English Europe European Fourier France French Frankfurt
Gaussian Geneva Germany German Glasgow Google Greece Greek
Hamburg Hangzhou Hawaii Helsinki Hong Kong Houston
Iberian Iceland ImageNet India Indian Indonesia Istanbul Iowa Iran Irish Islam Israel Italian Italy
Jamaica Japan Japanese Java Jerusalem Johannesburg Jordan
Kenya Korea Korean
Latin Latino Lausanne Lisbon London Los Angeles
Madrid Manila Markov Massachusetts Mediterranean Mexico Mexican Milan Minneapolis Montreal Moscow Mumbai Munich
Muslim Nairobi
Nanjing Netherlands Nigerian Norwegian
Oakland OpenStreetMap Osaka Oxford
Pakistan Paris Pasadena Pearson Philadelphia Pittsburgh Poland Polish Portuguese Portugal PostGIS Prague PyTorch Python
Reddit Rotterdam Rome Rotterdam Russian Russia
San Francisco Santiago Scandinavian Scotland Seattle Seoul Shanghai Shenzhen Singapore Stockholm Sweden Swedish Swiss
Sydney
Taipei Taiwan Tianjin Tokyo Toronto Turkey Turkish Turing
Ukraine Ukrainian UNESCO Unix Uruguay
Vancouver Vienna Vietnam Virginia
Wales Washington Wikipedia Wuhan
""".lower().split())
# 容易被误小写的其余专名。
KEEP |= set("Monte Carlo Poisson Spain Spanish Soviet Georgia Philippines Senegal Romania Himalayan Holland Switzerland Texas".lower().split())
# 多词短语整体保留（先于单词判断）。
PHRASES = ("United States", "United Nations", "United Kingdom", "Great Britain", "New York", "New Zealand",
           "New South Wales", "Hong Kong", "South Africa", "North America", "Latin America", "Middle East",
           "Southeast Asia", "South Korea", "Soviet Union", "Silicon Valley", "Costa Rica", "Great Lakes",
           "World Bank", "European Union", "Sierra Leone", "Papua New Guinea", "Buenos Aires", "Rio de Janeiro",
           "New Delhi", "Costa", "El Salvador", "The Hague")


class NotFound(Exception):
    pass


# ---------------------------------------------------------------- 网络

def get_json(url, timeout=40, retries=3):
    """带退避重试的 GET。404 直接抛 NotFound（DOI 不存在），其余错误重试后抛 ConnectionError。"""
    err = None
    for attempt in range(retries):
        try:
            headers = {"User-Agent": UA, "Accept": "application/json"}
            if "api.openalex.org" in url and OPENALEX_KEY:
                headers["Authorization"] = f"Bearer {OPENALEX_KEY}"
            req = urllib.request.Request(url, headers=headers)
            with urllib.request.urlopen(req, timeout=timeout) as r:
                return json.loads(r.read().decode("utf-8"))
        except urllib.error.HTTPError as e:
            if e.code == 404:
                raise NotFound(url) from None
            err = f"HTTP {e.code}"
        except (urllib.error.URLError, TimeoutError, OSError, ValueError) as e:
            err = e
        time.sleep(1.5 * (attempt + 1))
    raise ConnectionError(f"请求失败（{err}）：{url}")


def crossref_work(doi):
    return get_json("https://api.crossref.org/works/%s?mailto=%s" % (urllib.parse.quote(doi, safe=""), MAILTO))["message"]


def datacite_work(doi):
    return get_json("https://api.datacite.org/dois/%s" % urllib.parse.quote(doi, safe=""))["data"]["attributes"]


def fetch_doi(doi):
    """DOI 元数据：先 Crossref，404 再 DataCite（arXiv、部分机构库）。"""
    try:
        return norm_crossref(crossref_work(doi)), "crossref"
    except NotFound:
        return norm_datacite(datacite_work(doi)), "datacite"


def openalex_abstract(doi):
    try:
        w = get_json("https://api.openalex.org/works/doi:%s?mailto=%s" % (urllib.parse.quote(doi, safe=""), MAILTO), retries=2)
    except (NotFound, ConnectionError):
        return ""
    pos = {}
    for word, idxs in (w.get("abstract_inverted_index") or {}).items():
        for i in idxs:
            pos[i] = word
    return " ".join(pos[i] for i in sorted(pos))


# ---------------------------------------------------------------- 元数据规范化

def pick(v):
    if isinstance(v, list):
        return v[0] if v else ""
    return v or ""


def clean(s):
    s = re.sub(r"<[^>]+>", "", s or "")
    return re.sub(r"\s+", " ", html.unescape(s)).strip()


def norm_crossref(m):
    title = re.sub(r"^Chapter\s+\d+\s*", "", clean(pick(m.get("title"))))
    subtitle = clean(pick(m.get("subtitle")))
    if subtitle and subtitle.lower() not in title.lower():
        title = f"{title}: {subtitle}"
    year = None
    for key in ("published-print", "published", "issued", "published-online"):
        parts = (m.get(key) or {}).get("date-parts") or []
        if parts and parts[0] and parts[0][0]:
            year = int(parts[0][0])
            break
    return {"registry": "crossref", "type": m.get("type") or "", "title": title,
            "container": clean(pick(m.get("container-title"))), "authors": m.get("author") or [],
            "editors": m.get("editor") or [], "year": year, "volume": m.get("volume") or "",
            "issue": m.get("issue") or "", "page": m.get("page") or "", "publisher": m.get("publisher") or "",
            "isbn": pick(m.get("ISBN")), "edition": m.get("edition-number") or ""}


def norm_datacite(a):
    authors = []
    for c in a.get("creators", []):
        if c.get("familyName"):
            authors.append({"family": c["familyName"], "given": c.get("givenName") or ""})
        else:
            authors.append({"name": c.get("name") or ""})
    title = ": ".join(t["title"] for t in a.get("titles", []) if t.get("title")) if len(a.get("titles", [])) > 1 else pick([t.get("title") for t in a.get("titles", [])])
    arxiv = next((i["identifier"] for i in a.get("identifiers", []) if i.get("identifierType") == "arXiv"), "")
    return {"registry": "datacite", "type": "posted-content", "title": clean(title), "container": "",
            "authors": authors, "editors": [], "year": a.get("publicationYear"), "volume": "", "issue": "",
            "page": "", "publisher": a.get("publisher") or "", "isbn": "", "edition": "", "arxiv": arxiv}


# ---------------------------------------------------------------- APA 格式

def initials(given, family=""):
    """'Diederik P.' → 'D. P.'；'Jean-Paul' → 'J.-P.'；'B.M.' → 'B. M.'；缩写 'JP' → 'J. P.'；全大写拼音 'XIAO' → 'X.'。"""
    out = []
    for part in re.split(r"\s+", (given or "").strip()):
        segs = []                                   # 每个连字符段一组缩写
        for piece in re.split(r"[-–]", part):
            piece = piece.strip(". ")
            if not piece:
                continue
            if "." in piece:                        # 'B.M' 这种连写的缩写
                segs.append([p[0].upper() for p in piece.split(".") if p])
                continue
            caps_name = len(piece) > 1 and piece.isupper()
            if caps_name and len(piece) == 2 and not (family or "").isupper():
                segs.append(list(piece))            # 'JP' 多半是两个缩写
            elif caps_name and len(piece) > 2:
                segs.append([piece[0]])             # 'XIAO' 多半是全大写的拼音
            else:
                segs.append([piece[0].upper()])
        flat = [p for seg in segs for p in seg]
        if not flat:
            continue
        if all(len(seg) == 1 for seg in segs):
            out.append("-".join(p + "." for p in flat))
        else:
            out.append(" ".join(p + "." for p in flat))
    return " ".join(out)


def smart_case(name):
    """注册记录里偶见全大写的姓（MILLER、EGENHOFER、MCDONALD）：转回常规大小写。拿不准的用 fix --authors 覆盖。"""
    if len(name) <= 1 or not name.isupper():
        return name
    s = name.capitalize()
    for prefix in ("Mc", "O'"):
        if name.startswith(prefix.upper()) and len(name) > len(prefix):
            s = s[:len(prefix)] + s[len(prefix)].upper() + s[len(prefix) + 1:]
    return s


def author_ref(a):
    """参考文献里的单个作者：'Family, I. I.'；机构作者原样。"""
    if a.get("name"):
        return a["name"]
    fam, giv = smart_case((a.get("family") or "").strip()), initials(a.get("given"), a.get("family"))
    return f"{fam}, {giv}".strip().rstrip(",") if fam else giv


def author_list(authors):
    names = [author_ref(a) for a in authors]
    if not names:
        return ""
    if len(names) == 1:
        return names[0]
    if len(names) <= 20:
        return ", ".join(names[:-1]) + ", & " + names[-1]
    return ", ".join(names[:19]) + ", ... " + names[-1]


def name_init_first(a):
    """编辑：名在前，'I. I. Family'。"""
    if a.get("name"):
        return a["name"]
    return f"{initials(a.get('given'), a.get('family'))} {smart_case(a.get('family') or '')}".strip()


def editor_list(editors):
    """章节里的编者：名在前，'I. I. Family (Eds.)'。"""
    names = [name_init_first(a) for a in editors]
    if not names:
        return ""
    if len(names) == 1:
        return f"{names[0]} (Ed.)"
    return ", ".join(names[:-1]) + (", " if len(names) > 2 else " ") + "& " + names[-1] + " (Eds.)"


def editors_as_authors(editors):
    """编著（没有作者、只有编者）的书：编者按作者格式写，'Family, I. I. (Eds.)'。"""
    names = [author_ref(a) for a in editors]
    if not names:
        return ""
    if len(names) == 1:
        return f"{names[0]} (Ed.)"
    return ", ".join(names[:-1]) + (", " if len(names) > 2 else " ") + "& " + names[-1] + " (Eds.)"


def sentence_case(title):
    """APA 英文标题：首词、冒号后首词、专有名词大写，其余小写。"""
    words = title.split(" ")
    out, cap, i = [], True, 0
    while i < len(words):
        hit = next((p for p in PHRASES if " ".join(words[i:i + len(p.split())]) == p), None)
        if hit:
            out.append(hit)
            i += len(hit.split())
            cap = False
            continue
        w = words[i]
        lead = re.match(r"^[^\w]+", w)
        trail = re.search(r"[^\w]+$", w)
        lead, trail = (lead.group(0) if lead else ""), (trail.group(0) if trail else "")
        core = w[len(lead):len(w) - len(trail)]
        out.append(lead + fix_word(core, cap) + trail)
        cap = trail.endswith((":", ".", "?", "!")) or (trail == "" and w.endswith((":", ".", "?", "!")))
        i += 1
    return " ".join(out)


def fix_word(core, cap):
    parts = core.split("-")
    fixed = []
    for j, p in enumerate(parts):
        if not p:
            fixed.append(p)
        elif j == 0 and cap:
            fixed.append(p[:1].upper() + p[1:])       # 首词、冒号后首词一律大写，哪怕是 a / the
        elif keep_caps(p):
            fixed.append(p)
        else:
            fixed.append(p.lower())
    return "-".join(fixed)


def keep_caps(p):
    if any(c.isdigit() for c in p) or len(p) <= 1:
        return True
    if not p[:1].isupper():
        return False
    return p[1:].isupper() or any(c.isupper() for c in p[1:]) or p.lower() in KEEP


def pages(page):
    return re.sub(r"(?<=\d)-(?=\d)", "–", page or "")


def short_cite(e, lang="zh"):
    """正文短引用的第一作者姓（或机构缩写）。英文版优先用 cite_as_en。"""
    ca = (e.get("cite_as_en") if lang == "en" else None) or e.get("cite_as")
    if ca:
        return ca
    a = (entry_authors(e, lang) or [{}])[0]
    return smart_case(a.get("family") or "") or a.get("name") or "?"


def entry_authors(e, lang="zh"):
    if lang == "en" and e.get("authors_en"):
        return e["authors_en"]
    return e.get("override", {}).get("authors") or (e.get("meta") or e.get("manual") or {}).get("authors") or []


def entry_year(e):
    return e.get("override", {}).get("year") or (e.get("meta") or e.get("manual") or {}).get("year")


def entry_title(e, lang="zh"):
    if lang == "en" and e.get("title_en"):
        return e["title_en"]
    return e.get("override", {}).get("title") or (e.get("meta") or e.get("manual") or {}).get("title") or ""


def entry_container(e, lang="zh", o=None, m=None):
    if lang == "en" and e.get("container_en"):
        return e["container_en"]
    o = o if o is not None else (e.get("override") or {})
    m = m if m is not None else (e.get("meta") or e.get("manual") or {})
    return o.get("container") or m.get("container") or ""


def fold(s):
    return "".join(c for c in unicodedata.normalize("NFD", s) if unicodedata.category(c) != "Mn").lower()


def sort_key(e, lang="zh"):
    """APA 排序：按第一作者的完整姓名（不是机构缩写——WCED 要排在 World Commission 的位置）。"""
    au = entry_authors(e, lang)
    a0 = au[0] if au else {}
    fam = fold(a0.get("family") or a0.get("name") or "")
    n = len(au)
    others = [fold(a.get("family") or a.get("name") or "") for a in au[1:]]
    return (fam, 0 if n <= 1 else 1, others, entry_year(e) or 0, fold(entry_title(e, lang)))


MONTHS = "January February March April May June July August September October November December".split()


def date_label(e):
    """文末年份：期刊论文只有年；网页、报告可带月日（手工条目的 date 字段，YYYY-MM-DD）。"""
    m = e.get("meta") or e.get("manual") or {}
    mm = re.match(r"\d{4}-(\d{2})(?:-(\d{2}))?$", str(m.get("date") or ""))
    if mm and 1 <= int(mm.group(1)) <= 12:
        return f"{entry_year(e)}, {MONTHS[int(mm.group(1)) - 1]}" + (f" {int(mm.group(2))}" if mm.group(2) else "")
    return str(entry_year(e) or "n.d.")


def assign_suffixes(entries):
    """同一短引用形式、同一年份的文献按标题排序加 a/b/c，和 APA 的 in-text 后缀一致。
    cite_year 是正文里写的年份（年 + 后缀），year_label 是文末参考文献里写的（可带月日）。"""
    groups = {}
    for e in entries:
        n = len(entry_authors(e))
        second = entry_authors(e)[1].get("family") or entry_authors(e)[1].get("name") or "" if n == 2 else ""
        form = "single" if n <= 1 else ("duo:" + fold(second) if n == 2 else "etal")
        groups.setdefault((fold(short_cite(e)), entry_year(e), form), []).append(e)
    for e in entries:
        e["cite_year"], e["year_label"] = str(entry_year(e) or "n.d."), date_label(e)
    for members in groups.values():
        if len(members) < 2:
            continue
        # APA 7：同一作者同一年份的多篇，全部按标题排序加 a / b / c（两篇都带字母）
        members.sort(key=lambda x: fold(re.sub(r"^(the|a|an)\s+", "", entry_title(x).lower())))
        for k, e in enumerate(members):
            letter = "abcdefgh"[k]
            e["cite_year"] = f"{entry_year(e)}{letter}"
            e["year_label"] = f"{date_label(e)}{letter}"


def ordinal(n):
    """2 → '2nd'，3 → '3rd'，21 → '21st'。"""
    if 10 <= n % 100 <= 20:
        return f"{n}th"
    return f"{n}{ {1: 'st', 2: 'nd', 3: 'rd'}.get(n % 10, 'th')}"


def tidy(s):
    """去掉没有 DOI / URL 时留下的行尾空格。"""
    return re.sub(r"[ \t]{2,}", " ", s).strip()


def dot(title):
    """标题末尾的标点规范：以 ? ! 结尾的不再加句点，原有的句点去掉再加回。"""
    t = title.strip().rstrip(".")
    return t if t.endswith(("?", "!")) else t + "."


def ital(title):
    """斜体的独立作品标题（书、预印本、报告、网页）：句点放在斜体内，以 ? ! 结尾的不加。"""
    t = title.strip()
    if t.endswith(("?", "!", ".")):
        return f"*{t}*"
    return f"*{t}*."


def ref_line(e, lang="zh"):
    """一条 APA 第 7 版参考文献。lang='en' 时优先用 *_en 字段。"""
    o, m = e.get("override") or {}, e.get("meta") or e.get("manual") or {}
    t, Y = o.get("type", m.get("type")), e["year_label"]
    A = author_list(entry_authors(e, lang))
    if lang == "en" and e.get("title_en"):
        T = e["title_en"]
    else:
        T = o.get("title") or sentence_case(m.get("title") or "")
    ca_show = (e.get("cite_as_en") if lang == "en" else None) or e.get("cite_as")
    if ca_show and A and entry_authors(e, lang) and entry_authors(e, lang)[0].get("name") and ca_show != entry_authors(e, lang)[0].get("name"):
        A = f"{entry_authors(e, lang)[0]['name']} [{ca_show}]"
    J, V, I, P = entry_container(e, lang, o, m), (o.get("volume") or m.get("volume") or ""), (o.get("issue") or m.get("issue") or ""), pages(o.get("page") or m.get("page"))
    pub, doi = o.get("publisher") or m.get("publisher") or "", m.get("doi") or ""
    url = o.get("url") or m.get("url") or (f"https://doi.org/{doi}" if doi else "")
    ed = str(o.get("edition", m.get("edition")) or "").split(".")[0]
    ed_txt = "" if ed in ("", "0", "1") else " (" + ordinal(int(ed)) + " ed.)"   # 第 1 版不标

    def head(who):  # 作者元素以句点结束；机构名、"(Eds.)" 本身不带句点
        return f"{who}{'' if who.endswith('.') else '.'} ({Y})."

    head_a = head(A)
    vp = ("Vol. " + V + ", " if V else "") + (f"pp. {P}" if P else "")
    orig = o.get("original", m.get("original"))        # 译本 / 重印本的原著年份
    orig_txt = f" (Original work published {orig})" if orig else ""
    if t == "journal-article":
        s = f"{head_a} {dot(T + orig_txt)} *{J}*"
        if V:
            s += f", *{V}*"
        if I:
            s += f"({I})" if V else f", ({I})"
        if P:
            s += f", {P}"
        elif not V and not I:
            s += ", Advance online publication"
        return tidy(f"{s}. {url}")
    if t == "proceedings-article":
        eds = editor_list(o.get("editors") or m.get("editors") or [])
        if vp:
            return tidy(f"{head_a} {dot(T)} In {eds + ', ' if eds else ''}*{J}* ({vp}). {pub}. {url}")
        return tidy(f"{head_a} {ital(T)} {pub}. {url}")
    if t in ("book", "monograph", "edited-book", "reference-book", "report"):
        who = A or editors_as_authors(m.get("editors") or [])
        if pub and (fold(pub) in fold(who) or fold(who) in fold(pub)):
            pub = ""  # 出版者与作者相同时 APA 省略出版者（多见于机构报告）
        tail = (f" ({o.get('number') or m.get('number')})" if (o.get("number") or m.get("number")) else "") + ed_txt
        title_part = f"*{T.strip().rstrip('.')}*" + ((tail + orig_txt) + "." if (tail or orig_txt) else ".")
        return tidy(f"{head(who)} {title_part} " + (f"{pub}. " if pub else "") + url)
    if t == "book-chapter":
        eds = editor_list(o.get("editors") or m.get("editors") or [])
        return tidy(f"{head_a} {dot(T + orig_txt)} In {eds + ', ' if eds else ''}*{J}* ({vp}). {pub}. {url}")
    if t == "posted-content":
        ax = f" (arXiv:{m['arxiv']})" if m.get("arxiv") else ""
        return tidy(f"{head_a} {ital(T).rstrip('.')}{ax}. {pub}. {url}")
    if t == "web":
        site = entry_container(e, lang, o, m)
        return tidy(f"{head_a} {ital(T)}" + (f" {site}." if site else "") + f" {url}")
    return tidy(f"{head_a} {ital(T)} {pub}. {url}")


# ---------------------------------------------------------------- 读写清单

def load():
    if SOURCES.exists():
        return json.loads(SOURCES.read_text(encoding="utf-8"))
    return {"sources": []}


def save(data):
    REF_DIR.mkdir(parents=True, exist_ok=True)
    SOURCES.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8", newline="\n")


def entries(data):
    return data.get("sources", [])


def upsert(data, entry):
    """按 id 去重：已存在则替换，保留旧的 note/caveat（除非新传入）。"""
    old = next((x for x in data["sources"] if x["id"] == entry["id"]), None)
    if old:
        for k in ("note", "caveat", "cite_as", "override",
                  "note_en", "caveat_en", "cite_as_en", "title_en", "authors_en", "container_en"):
            if k not in entry and k in old:
                entry[k] = old[k]
        data["sources"][data["sources"].index(old)] = entry
    else:
        data["sources"].append(entry)
    return old is not None


def cite_form(e, lang="zh"):
    """正文里该怎么写这篇的作者：'Batty' / 'Batty & Xie' / 'Batty et al.'（APA：三位及以上一律 et al.）。"""
    n = len(entry_authors(e, lang))
    if n >= 3:
        return f"{short_cite(e, lang)} et al."
    if n == 2:
        second = entry_authors(e, lang)[1]
        return f"{short_cite(e, lang)} & {smart_case(second.get('family') or '') or second.get('name') or '?'}"
    return short_cite(e, lang)


def cmd_list(args):
    data = load()
    es = sorted(entries(data), key=sort_key)
    assign_suffixes(es)
    by_theme = {}
    for e in es:
        by_theme.setdefault(e.get("theme") or "未分组", []).append(e)
    for theme, group in by_theme.items():
        print(f"\n## {theme}（{len(group)}）")
        for e in group:
            print(f"- {cite_form(e)} ({e['cite_year']})  {entry_title(e)[:90]}  [{e['id']}]")
    print(f"\n共 {len(es)} 条。")


def build_outputs(data):
    base = sorted(entries(data), key=lambda e: sort_key(e, "zh"))
    assign_suffixes(base)

    def refs_for(lang):
        es = sorted(base, key=lambda e: sort_key(e, lang))
        if lang == "en":
            out = ["# References (APA 7th edition)", "",
                   "> Generated by `scripts/build_references.py build` from `sources.json`; do not edit by hand.",
                   "> Authors, years, volumes, pages and DOIs come from Crossref / DataCite registry records; HTML comments hold the DOI or manual-entry id.",
                   f"> {len(es)} entries.", ""]
        else:
            out = ["# 参考文献（APA 第 7 版）", "",
                   "> 本文件由 `scripts/build_references.py build` 从 `sources.json` 生成，请勿手改——增删文献改 `sources.json` 后重新 build。",
                   "> 每条的作者、年份、卷期页与 DOI 取自 Crossref / DataCite 的注册记录；HTML 注释里是 DOI 或手工条目编号。",
                   f"> 共 {len(es)} 条。", ""]
        for e in es:
            out.append(ref_line(e, lang))
            out.append(f"<!-- {e['id']} -->")
            out.append("")
        return "\n".join(out) + "\n"

    def notes_for(lang):
        es = base
        if lang == "en":
            out = ["# Source notes", "",
                   "> Generated by `scripts/build_references.py build` from `sources.json`; do not edit by hand (notes live in note_en / caveat_en).",
                   "> Each line = in-text short citation → what the work argues (paraphrase) → citation boundary. Read this before citing; do not claim more than the work says.",
                   "> Notes are paraphrases, not excerpts; do not copy original passages into the skill (copyright).", ""]
            themes_en = data.get("themes_en") or {}
        else:
            out = ["# 文献要点卡", "",
                   "> 由 `scripts/build_references.py build` 从 `sources.json` 生成，请勿手改（要点写在 `sources.json` 的 note / caveat 字段）。",
                   "> 每条 = 正文该写的短引用 → 这篇文献说了什么（转述）→ 引用边界。引用前先读这里：不确定一篇文献说了什么，就不要替它说更多。",
                   "> 要点是转述，不是摘录；不要把原文段落复制进 skill（版权）。", ""]
            themes_en = {}
        by_theme = {}
        for e in es:
            by_theme.setdefault(e.get("theme") or ("Ungrouped" if lang == "en" else "未分组"), []).append(e)
        for theme, group in by_theme.items():
            heading = themes_en.get(theme, theme) if lang == "en" else theme
            out.append(f"## {heading}")
            out.append("")
            for e in group:
                title = entry_title(e, lang)
                if lang == "en":
                    line = f"- **{cite_form(e, 'en')} ({e['cite_year']})** {title}."
                    if e.get("note_en"):
                        line += f" {e['note_en']}"
                    if e.get("caveat_en"):
                        line += f" *Caveat*: {e['caveat_en']}"
                else:
                    line = f"- **{cite_form(e)} ({e['cite_year']})** {title}."
                    if e.get("note"):
                        line += f" {e['note']}"
                    if e.get("caveat"):
                        line += f" *边界*：{e['caveat']}"
                out.append(line)
            out.append("")
        return "\n".join(out) + "\n"

    return refs_for("en"), notes_for("en"), refs_for("zh"), notes_for("zh")


def cmd_build(args):
    data = load()
    refs_en, notes_en, refs_zh, notes_zh = build_outputs(data)
    REF_DIR.mkdir(parents=True, exist_ok=True)
    ZH_REF_DIR.mkdir(parents=True, exist_ok=True)
    REFERENCES.write_text(refs_en, encoding="utf-8", newline="\n")
    NOTES.write_text(notes_en, encoding="utf-8", newline="\n")
    ZH_REFERENCES.write_text(refs_zh, encoding="utf-8", newline="\n")
    ZH_NOTES.write_text(notes_zh, encoding="utf-8", newline="\n")
    es = sorted(entries(data), key=sort_key)
    assign_suffixes(es)
    for e in es:
        if not entry_year(e) or not entry_title(e) or not (entry_authors(e) or (e.get("meta") or e.get("manual") or {}).get("editors")):
            print(f"! 字段缺失：{e['id']}  年份={entry_year(e)} 题={entry_title(e)[:40]!r} 作者数={len(entry_authors(e))}")
    suffixed = [e for e in es if e["cite_year"] != str(entry_year(e))]
    if suffixed:
        print("同年份后缀（正文引用要带上）：" + "；".join(f"{cite_form(e)} {e['cite_year']}" for e in suffixed))
    miss_en = [e for e in es if not e.get("note_en") or (e.get("caveat") and not e.get("caveat_en"))]
    if miss_en:
        print(f"! 英文要点/边界缺失 {len(miss_en)} 条（sources.json 的 note_en / caveat_en）。")
    print(f"已生成 references.md / source-notes.md（英文）与 zh/references/（中文）（{len(es)} 条）。")


# ---------------------------------------------------------------- 查找与加入

def fuzzy_ok(expect, title):
    def norm(s):
        return " ".join(re.findall(r"[a-z0-9]+", fold(s)))
    ew = [w for w in norm(expect).split() if len(w) > 2]
    tw = norm(title)
    return bool(ew) and sum(1 for w in ew if w in tw) / len(ew) >= 0.6


def print_items(items):
    if not items:
        print("没有结果。换一种写法再试：作者姓 + 年份 + 题目里的几个实词。")
        return
    for i, m in enumerate(items, 1):
        n = norm_crossref(m)
        au = "; ".join(author_ref(a) for a in n["authors"][:3]) + (" ..." if len(n["authors"]) > 3 else "")
        where = ", ".join(x for x in (n["container"], f"{n['volume']}({n['issue']})" if n["volume"] else "", pages(n["page"])) if x)
        print(f"[{i}] {n['type']}  {n['year']}  DOI {m.get('DOI')}")
        print(f"     {n['title']}")
        print(f"     {au or '（注册记录缺作者）'}")
        if where or n["publisher"]:
            print(f"     {where}  {n['publisher']}")
    print("\n→ 题目、作者、年份都对得上再 add；对不上就换检索词，不要硬加。")


def crossref_search(query, rows=5, year=None):
    q = {"query.bibliographic": query, "rows": rows, "mailto": MAILTO,
         "select": "DOI,title,author,issued,container-title,type,volume,issue,page,publisher,abstract"}
    if year:
        q["filter"] = f"from-pub-date:{year},until-pub-date:{year}"
    return get_json("https://api.crossref.org/works?" + urllib.parse.urlencode(q))["message"]["items"]


def cmd_search(args):
    print_items(crossref_search(args.query, args.n, args.year))


def cmd_find_book(args):
    """书常常没有 Crossref 记录。先查 OpenAlex 有没有带 DOI 的版本，没有再 add-manual。
    不按精确年份过滤（同一本书的不同版次年份不同），而是把年份最接近、带 DOI 的排在前面让人来判断。"""
    def query(filters):
        url = "https://api.openalex.org/works?" + urllib.parse.urlencode({"filter": ",".join(filters), "per-page": 10, "mailto": MAILTO})
        return get_json(url).get("results", [])

    title = "title.search:" + re.sub(r"[,|]", " ", args.title)
    try:
        items = query(["type:book", title] + (["raw_author_name.search:" + args.author] if args.author else []))
        if not items and args.author:
            items = query(["type:book", title])
    except ConnectionError as e:
        sys.exit(str(e))
    if not items:
        print("OpenAlex 里没找到。把书名缩短到最有辨识度的几个词再试；仍没有就用 add-manual + ISBN。")
        return
    items.sort(key=lambda w: (not bool(w.get("doi")), abs((w.get("publication_year") or 0) - (args.year or 0))))
    for i, w in enumerate(items[:8], 1):
        src = ((w.get("primary_location") or {}).get("source") or {}).get("display_name") or ""
        au = "; ".join(a["author"]["display_name"] for a in (w.get("authorships") or [])[:3])
        doi = str(w.get("doi") or "").replace("https://doi.org/", "")
        print(f"[{i}] {w.get('publication_year')}  DOI {doi or '（无）':<40} {src}".rstrip())
        print(f"     {w.get('display_name')}")
        print(f"     {au}")
    if any(w.get("doi") for w in items[:8]):
        print("\n→ 年份、作者、出版社对得上的那一版，用 add 加它的 DOI。")
    else:
        print("\n→ 有记录但都没有 DOI：用 add-manual，给出 ISBN 或出版社页面 URL。")


def cmd_show(args):
    try:
        raw = crossref_work(args.doi)
        n, abstract = norm_crossref(raw), clean(raw.get("abstract") or "")
    except NotFound:
        try:
            raw = datacite_work(args.doi)
            n, abstract = norm_datacite(raw), ""
        except NotFound:
            sys.exit(f"DOI 不存在：{args.doi}")
    for k in ("type", "year", "title", "container", "volume", "issue", "page", "publisher", "isbn"):
        print(f"{k:>10}: {n.get(k)}")
    print(f"{'authors':>10}: " + "; ".join(author_ref(a) for a in n["authors"]))
    if n["editors"]:
        print(f"{'editors':>10}: " + "; ".join(author_ref(a) for a in n["editors"]))
    print("\n摘要（只用来核对要点，不要抄进 skill）：\n  " + (abstract or openalex_abstract(args.doi) or "（无摘要）"))


def bare_doi(s):
    return re.sub(r"^https?://(dx\.)?doi\.org/", "", s.strip(), flags=re.I)


def gates(meta, row):
    """三道闸：第一作者、年份（允许差一年）、题目片段。通过返回 None，否则返回拒绝原因。
    标题检索会把经典标题解析到同名的高仿论文，所以作者和年份不能省。"""
    first = meta["authors"][0] if meta["authors"] else {}
    if not fold(first.get("family") or first.get("name") or "").startswith(fold(row["author"])):
        return f"第一作者不是 {row['author']}（抓到 {author_ref(first) or '注册记录缺作者'}）"
    if row.get("year") and meta.get("year") and abs(int(row["year"]) - int(meta["year"])) > 1:
        return f"年份 {meta['year']}（期望 {row['year']}）"
    if row.get("expect") and not fuzzy_ok(row["expect"], meta["title"]):
        return f"题目对不上：{meta['title']}"
    return None


def fetch_meta(doi):
    try:
        raw = crossref_work(doi)
        return norm_crossref(raw), clean(raw.get("abstract") or "")
    except NotFound:
        return norm_datacite(datacite_work(doi)), ""


def resolve_row(row):
    """按 doi 抓，或按 q 检索后取第一个过闸的候选。失败抛 ValueError。"""
    if row.get("doi"):
        meta, abstract = fetch_meta(bare_doi(row["doi"]))
        why = gates(meta, row)
        if why:
            raise ValueError(f"{why}\n      抓到题目：{meta['title']}")
        meta["doi"] = bare_doi(row["doi"])
        return meta, abstract
    if not row.get("q"):
        raise ValueError("既没有 doi 也没有 q")
    near = []
    for m in crossref_search(row["q"], rows=8):
        meta = norm_crossref(m)
        meta["doi"] = m.get("DOI") or ""
        why = gates(meta, row)
        if why is None:
            return meta, clean(m.get("abstract") or "")
        near.append(f"{meta['year']} {author_ref(meta['authors'][0]) if meta['authors'] else '?'} 《{meta['title'][:70]}》 [{meta['doi']}]")
    raise ValueError("前 8 个候选都对不上作者/年份/题目。最近的候选：\n      " + "\n      ".join(near[:4]))


def entry_from(row, meta, theme):
    entry = {"id": meta["doi"] or meta.get("url") or meta.get("isbn"), "kind": "doi", "theme": theme or "未分组", "meta": meta}
    for k in ("note", "caveat", "cite_as"):
        if row.get(k):
            entry[k] = row[k]
    return entry


def report(data, entry, replaced):
    es = sorted(entries(data), key=sort_key)
    assign_suffixes(es)
    print(("[替换] " if replaced else "[OK] ") + ref_line(next(x for x in es if x["id"] == entry["id"])))


def cmd_add(args):
    meta, abstract = fetch_meta(bare_doi(args.doi))
    why = gates(meta, {"author": args.author, "year": args.year, "expect": args.expect})
    if why:
        sys.exit(f"拒绝：{why}\n  → 换检索词，或走 arXiv 编号 / 会议论文集页面（add-manual）。")
    meta["doi"] = bare_doi(args.doi)
    entry = entry_from({"note": args.note, "caveat": args.caveat, "cite_as": args.cite_as}, meta, args.theme)
    data = load()
    upsert(data, entry)
    save(data)
    report(data, entry, False)
    if abstract:
        print("\n摘要（只用来核对要点，不要抄进 skill）：\n  " + abstract[:1500])
    if not entry.get("note"):
        print("\n→ 用 note 子命令补上这篇说了什么（--note）和不能拿它证明什么（--caveat）。")


def cmd_add_batch(args):
    """批量加入：一个 JSON 数组，每行一条。通过的直接入库，拒绝的写回 <file>.rejected.json 并打印最近的候选。"""
    rows = json.loads(Path(args.file).read_text(encoding="utf-8"))
    data = load()
    rejected, ok = [], 0
    for i, row in enumerate(rows, 1):
        label = f"#{i} {row.get('author', '?')} {row.get('year', '?')} 《{(row.get('expect') or (row.get('manual') or {}).get('title') or row.get('q') or row.get('doi') or '')[:60]}》"
        try:
            if row.get("manual"):
                meta, entry_id = manual_meta(row["manual"]), None
                entry = {"id": row.get("id") or manual_slug(row["manual"]), "kind": "manual", "theme": row.get("theme") or "未分组", "manual": meta}
                for k in ("note", "caveat", "cite_as"):
                    if row.get(k):
                        entry[k] = row[k]
                data["sources"].append(entry)
            else:
                meta, _ = resolve_row(row)
                entry = entry_from(row, meta, row.get("theme"))
                upsert(data, entry)
            ok += 1
            report(data, entry, False)
        except (ValueError, NotFound, ConnectionError) as e:
            rejected.append(row)
            print(f"[拒绝] {label}\n      {e}")
    save(data)
    if rejected:
        Path(args.file + ".rejected.json").write_text(json.dumps(rejected, ensure_ascii=False, indent=2) + "\n", encoding="utf-8", newline="\n")
    print(f"\n加入 {ok} 条，拒绝 {len(rejected)} 条" + (f"（已写回 {Path(args.file).name}.rejected.json，修正后重跑）" if rejected else "") + "。记得 build。")


def cmd_note(args):
    """更新已加入条目的主题/要点/边界，不重新联网。"""
    data = load()
    e = next((x for x in data["sources"] if x["id"] == args.id), None)
    if not e:
        sys.exit(f"没有这条：{args.id}（先 add）")
    for k in ("theme", "note", "caveat"):
        if getattr(args, k):
            e[k] = getattr(args, k)
    if args.cite_as:
        e["cite_as"] = args.cite_as
    save(data)
    report(data, e, True)


def parse_persons(s):
    out = []
    for part in re.split(r"\s*\|\s*", s or ""):
        if not part.strip():
            continue
        if "," in part:
            fam, giv = (x.strip() for x in part.split(",", 1))
            out.append({"family": fam, "given": giv})
        else:
            out.append({"family": part.strip(), "given": ""})
    return out


def manual_meta(d):
    """无 DOI 的书、论文集、报告、网页。没有注册元数据背书，必须有 ISBN 或可访问的 URL 作为核对依据。"""
    meta = {"type": d["type"], "title": (d["title"].strip().rstrip(".,") + (": " + d["subtitle"].strip() if d.get("subtitle") else "")), "year": int(d["year"]),
            "authors": parse_persons(d.get("authors")) + [{"name": o.strip()} for o in re.split(r"\s*\|\s*", d.get("orgs") or "") if o.strip()],
            "editors": parse_persons(d.get("editors")), "container": d.get("container") or "", "volume": d.get("volume") or "",
            "issue": d.get("issue") or "", "page": d.get("page") or "", "publisher": d.get("publisher") or "", "isbn": d.get("isbn") or "", "url": d.get("url") or "",
            "edition": str(d.get("edition") or ""), "number": d.get("number") or "", "date": d.get("date") or "",
            "original": d.get("original") or ""}
    if not meta["authors"] and not meta["editors"]:
        raise ValueError("手工条目需要 authors / orgs / editors 之一")
    if not (meta["isbn"] or meta["url"]):
        raise ValueError("手工条目需要 isbn 或 url 作为核对依据")
    return meta


def manual_slug(d):
    first = (parse_persons(d.get("authors")) or [{"name": (re.split(r"\s*\|\s*", d.get("orgs") or "") + [""])[0]}])[0]
    words = re.findall(r"[a-z0-9]+", fold(f"{first.get('family') or first.get('name') or ''} {d['year']} {d['title']}"))
    stop = {"the", "a", "an", "of", "and", "in", "on", "for", "to", "with", "de", "la", "des", "du"}
    return "-".join([w for w in words if w not in stop][:4])


def cmd_add_manual(args):
    meta = manual_meta(vars(args))
    if args.id and any(x["id"] == args.id for x in load()["sources"]):
        sys.exit(f"id 已存在：{args.id}")
    entry = {"id": args.id or manual_slug(vars(args)), "kind": "manual", "theme": args.theme or "未分组", "manual": meta}
    for k in ("note", "caveat", "cite_as"):
        if getattr(args, k):
            entry[k] = getattr(args, k)
    data = load()
    data["sources"].append(entry)
    save(data)
    report(data, entry, False)


def cmd_fix(args):
    """修正注册元数据的小毛病：标题大小写、期刊/论文集名、卷期页、年份。写进 override，不联网。"""
    data = load()
    e = next((x for x in data["sources"] if x["id"] == args.id), None)
    if not e:
        sys.exit(f"没有这条：{args.id}")
    if args.clear:
        e["override"] = {}
    ov = e.setdefault("override", {})
    for k in ("title", "container", "volume", "issue", "page", "publisher"):
        v = getattr(args, k)
        if v is not None:
            ov[k] = v
    if args.edition is not None:
        ov["edition"] = args.edition
    if args.authors:
        ov["authors"] = parse_persons(args.authors) + [{"name": o[1:].strip()} for o in re.split(r"\s*\|\s*", args.authors) if o.startswith("=")]
    if args.editors:
        ov["editors"] = parse_persons(args.editors)
    if args.original:
        ov["original"] = args.original
    if args.year:
        ov["year"] = args.year
    save(data)
    report(data, e, True)


def cmd_remove(args):
    data = load()
    before = len(data["sources"])
    data["sources"] = [x for x in data["sources"] if x["id"] != args.id]
    if len(data["sources"]) == before:
        sys.exit(f"没有这条：{args.id}")
    save(data)
    print(f"已删除 {args.id}，剩余 {len(data['sources'])} 条。记得 build。")


# ---------------------------------------------------------------- 核对

_PARTICLE = r"(?:(?:van|von|de|del|der|den|di|da|dos|du|le|la|el|bin|ibn|zu|ter|ten|af|peyton|knorr|national|research)\s+)*"
_NAME = _PARTICLE + r"[^\W\d_]+(?:[-'’][^\W\d_]+)*" + r"(?:\s+(?:Jr|Sr)\.?)?"
_AUTHORS = _NAME + r"(?:(?:\s+et\s+al\.?|\s*等)|\s*(?:&|and|和|与)\s*(" + _NAME + r"))?"
_NARR = re.compile(r"(?<![\w])(" + _AUTHORS + r")\s*[（(](\d{4}[a-z]?(?:,\s*\d{4}[a-z]?)*)(?:,\s*(?:pp?|ch|sec|pt)\.?[^)）]*)?[)）]", re.IGNORECASE)
_PAREN = re.compile(r"^\s*(?:see\s+|e\.g\.,\s*|cf\.\s*|also\s+|另见|参见)?\s*(" + _AUTHORS + r")\s*[,，]\s*(\d{4}[a-z]?(?:,\s*\d{4}[a-z]?)*)", re.IGNORECASE)
_GROUP = re.compile(r"[（(]([^（）()]*)[)）]")


def classify(s):
    """把正文里的作者写法分成三类：etal / duo（带第二作者的姓）/ single。and 只在独立成词时才算连接词（Hägerstrand 里也有 and）。"""
    if re.search(r"et\s+al|等", s):
        return "etal", None
    m = re.search(r"&|(?<![A-Za-z])and(?![A-Za-z])|和|与", s)
    if m:
        return "duo", s[m.end():].strip()
    return "single", s.strip()


def check_form(mode, e, second, lang="zh"):
    ca = (e.get("cite_as_en") if lang == "en" else None) or e.get("cite_as")
    if ca:
        return None
    authors = entry_authors(e, lang)
    n = len(authors)
    y = e["cite_year"]
    if mode == "etal":
        return None if n >= 3 else (f"两位作者要写全：{short_cite(e, lang)} & {authors[1].get('family')}, {y}" if n == 2 else "单一作者不要用 et al.")
    if mode == "duo":
        if n != 2:
            return f"作者数为 {n}：两位用 &，三位及以上用 et al."
        return None if fold(second) == fold(authors[1].get("family") or "") else f"第二作者应为 {authors[1].get('family')}"
    if n == 2:
        return f"两位作者要写全：{short_cite(e, lang)} & {authors[1].get('family')}, {y}"
    if n >= 3:
        return f"三位及以上要用 et al.：{short_cite(e, lang)} et al., {y}"
    return None


def scan_file(path, index, lang="zh"):
    """返回 (错误, 警告, 引用到的 id 集合)。全角括号先换成半角，中文的"等 / 和 / 与"按 et al. / & 处理。"""
    errors, warnings, used = [], [], set()
    raw = path.read_text(encoding="utf-8")
    text = raw.replace("（", "(").replace("）", ")").replace("；", ";")
    line_of = lambda pos: text.count("\n", 0, pos) + 1

    def cite_as_of(c):
        return (c.get("cite_as_en") if lang == "en" else None) or c.get("cite_as")

    def resolve(authors, years, pos, shown):
        mode, second = classify(authors)
        first = re.match(_NAME, authors.strip(), re.IGNORECASE)
        key = fold(first.group(0)) if first else fold(authors)
        for y in re.findall(r"\d{4}[a-z]?", years):
            cands = index.get((key, y)) or []
            if not cands:
                errors.append((line_of(pos), shown, "文献表里没有"))
                continue
            # 同一第一作者、同一年可能有多篇（如 Zheng & Zheng 2014 与 Zheng et al. 2014）：
            # 先按引用形态选匹配的那一篇（et al. 要 3+ 作者；duo 要 2 位且第二作者同姓；single 要 1 位）。
            e = None
            for c in cands:
                n = len(entry_authors(c, lang))
                if cite_as_of(c):
                    e = c
                    break
                if mode == "etal" and n >= 3:
                    e = c
                    break
                if mode == "duo" and n == 2 and fold(second or "") == fold(entry_authors(c, lang)[1].get("family") or entry_authors(c, lang)[1].get("name") or ""):
                    e = c
                    break
                if mode == "single" and n <= 1:
                    e = c
                    break
            if e is None:
                shape = {"etal": lambda n: n >= 3, "duo": lambda n: n == 2, "single": lambda n: n <= 1}[mode]
                e = next((c for c in cands if shape(len(entry_authors(c, lang)))), cands[0])
            used.add(e["id"])
            msg = check_form(mode, e, second, lang)
            if msg:
                warnings.append((line_of(pos), shown, msg))

    for m in _NARR.finditer(text):
        resolve(m.group(1), m.group(3), m.start(), m.group(0).strip())
    for g in _GROUP.finditer(text):
        offset = g.start(1)
        for part in g.group(1).split(";"):
            pm = _PAREN.match(part)
            if pm:
                resolve(pm.group(1), pm.group(3), offset, pm.group(0).strip())
            offset += len(part) + 1
    # 字面量补扫：上面的正则只认纯字母作者名；含数字/点号/空格的机构缩写（DPA 2018、OGL 3.0、
    # DATA.GOV.HK Terms）或多词机构名（Open Science Collaboration）会漏。按条目字面量再找一遍。
    for cands in index.values():
        for e in cands:
            if e["id"] in used:
                continue
            ca = cite_as_of(e) or short_cite(e, lang)
            if not ca or ca == "?":
                continue
            y = re.escape(str(e["cite_year"]))
            pat = re.compile(r"(?<![\w])" + re.escape(ca) + r"(?:\s+et\s+al\.?)?\s*(?:[（(]\s*" + y + r"|[,，]\s*" + y + r")")
            if pat.search(text):
                used.add(e["id"])
    for q in re.finditer(r'"([^"\n]{100,})"', raw):
        s = q.group(1)
        if sum(c.isascii() and c.isalpha() for c in s) / len(s) > 0.5:
            warnings.append((raw.count("\n", 0, q.start()) + 1, s[:60] + "…", "长英文引文——只转述，不复制原文（版权）"))
    for q in re.finditer(r"【待核实引用：(?![^\]】]*作者 年份)[^\]】]*】", raw):  # 排除引用规则里的模板字面量
        warnings.append((raw.count("\n", 0, q.start()) + 1, q.group(0)[:60], "还有未落实的引用占位"))
    return errors, warnings, used


def head_ok(url):
    class NoRedirect(urllib.request.HTTPRedirectHandler):
        def redirect_request(self, *a, **k):
            return None
    req = urllib.request.Request(url, headers={"User-Agent": UA}, method="HEAD")
    try:
        urllib.request.build_opener(NoRedirect).open(req, timeout=25)
        return True, "200"
    except urllib.error.HTTPError as e:
        return e.code in (301, 302, 303, 307, 308), str(e.code)
    except Exception as e:  # 超时、断网
        return None, type(e).__name__


def cmd_check(args):
    data = load()
    es = sorted(entries(data), key=sort_key)
    assign_suffixes(es)
    ids = {e["id"] for e in es}

    def index_for(lang):
        idx = {}
        for e in es:
            idx.setdefault((fold(short_cite(e, lang)), e["cite_year"]), []).append(e)
        return idx

    en_files = [SKILL_DIR / "SKILL.md"] + sorted(p for p in REF_DIR.glob("*.md") if p.name not in GENERATED)
    zh_files = ([ZH_DIR / "SKILL.md"] + sorted(p for p in ZH_REF_DIR.glob("*.md") if p.name not in GENERATED)) if (ZH_DIR / "SKILL.md").exists() else []
    all_errors, all_warnings = [], []
    used_by = {"en": set(), "zh": set()}
    for lang, files in (("en", en_files), ("zh", zh_files)):
        index = index_for(lang)
        for f in files:
            if not f.exists():
                continue
            errs, warns, used_here = scan_file(f, index, lang)
            rel = f.relative_to(SKILL_DIR).as_posix()
            all_errors += [(rel,) + x for x in errs]
            all_warnings += [(rel,) + x for x in warns]
            used_by[lang] |= used_here
    print(f"检查了 {len(en_files)} 个英文文件 + {len(zh_files)} 个中文文件，文献表 {len(es)} 条，"
          f"英文正文引用到 {len(used_by['en'] & ids)} 条，中文正文引用到 {len(used_by['zh'] & ids)} 条。")
    if all_errors:
        print(f"\n未落实的引用 {len(all_errors)} 处（文献表里没有——要么改用表里的文献，要么用 search/add 核实后加入）：")
        for rel, line, shown, msg in sorted(all_errors):
            print(f"  {rel}:{line}  {shown}  ← {msg}")
    if all_warnings:
        print(f"\n写法提醒 {len(all_warnings)} 处：")
        for rel, line, shown, msg in sorted(all_warnings):
            print(f"  {rel}:{line}  {shown}\n      {msg}")
    unused = [e for e in es if e["id"] not in (used_by["en"] | used_by["zh"])]
    if unused:
        print(f"\n未被任何语言正文引用的文献 {len(unused)} 条（留作延伸阅读也可以；不想留就 remove）：")
        for e in unused:
            print(f"  {cite_form(e)} ({e['cite_year']})  {entry_title(e)[:70]}")
    if zh_files and (used_by["en"] & ids) != ids:
        miss_en = [e for e in es if e["id"] not in used_by["en"]]
        print(f"\n英文正文未引用的文献 {len(miss_en)} 条（英文版要完整需在英文正文中引用）：")
        for e in miss_en[:30]:
            print(f"  {cite_form(e, 'en')} ({e['cite_year']})  {entry_title(e, 'en')[:70]}")
    miss_txt = [e for e in es if not e.get("note_en") or (e.get("caveat") and not e.get("caveat_en"))]
    if miss_txt:
        print(f"\n英文要点/边界缺失 {len(miss_txt)} 条（sources.json 的 note_en / caveat_en）。")
    if REFERENCES.exists() and NOTES.exists():
        refs_en, notes_en, refs_zh, notes_zh = build_outputs(data)
        stale = []
        for path, want in ((REFERENCES, refs_en), (NOTES, notes_en), (ZH_REFERENCES, refs_zh), (ZH_NOTES, notes_zh)):
            if not path.exists() or path.read_text(encoding="utf-8") != want:
                stale.append(path.relative_to(SKILL_DIR).as_posix())
        if stale:
            all_warnings.append(("", 0, ", ".join(stale), "与 sources.json 不一致，重新运行 build"))
            print(f"\n! 生成文件与 sources.json 不一致（{', '.join(stale)}）——重新运行 build。")
    if args.online:
        bad = []
        for e in es:
            m = e.get("meta") or e.get("manual") or {}
            url = f"https://doi.org/{m['doi']}" if m.get("doi") else m.get("url")
            if not url:
                bad.append((e["id"], "没有 DOI/URL", "未核实"))
                continue
            ok, code = head_ok(url) if m.get("doi") else (None, "未请求")
            if not m.get("doi"):
                try:
                    urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": UA}), timeout=25)
                    ok, code = True, "200"
                except urllib.error.HTTPError as err:
                    ok, code = err.code in (403, 301, 302), str(err.code)
                except Exception as err:
                    ok, code = None, type(err).__name__
            if not ok:
                bad.append((e["id"], code, "无法解析" if ok is False else "未能核实"))
        if bad:
            print(f"\n链接问题 {len(bad)} 条：")
            for i, code, msg in bad:
                print(f"  {i}  {code}  {msg}")
    sys.exit(1 if all_errors else 0)


def cmd_i18n_import(args):
    """导入英文要点/边界/英文元数据：JSON {themes_en:{…}, entries:{id:{note_en,caveat_en,…}}}。"""
    data = load()
    payload = json.loads(Path(args.file).read_text(encoding="utf-8"))
    themes = payload.get("themes_en") or payload.get("themes") or {}
    if themes:
        data.setdefault("themes_en", {}).update(themes)
    trs = payload.get("entries") or {}
    by_id = {e["id"]: e for e in entries(data)}
    unknown, updated = [], 0
    for eid, tr in trs.items():
        e = by_id.get(eid)
        if not e:
            unknown.append(eid)
            continue
        for k in ("note_en", "caveat_en", "cite_as_en", "title_en", "authors_en", "container_en"):
            if k in tr and tr[k] is not None:
                e[k] = tr[k]
        updated += 1
    save(data)
    print(f"i18n-import：更新 {updated} 条，themes {len(themes)}，未知 id {len(unknown)}")
    if unknown:
        print("未知 id：", ", ".join(unknown[:30]))


# ---------------------------------------------------------------- 入口

def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)

    p = sub.add_parser("search", help="Crossref 按题录检索，核对后再 add")
    p.add_argument("query")
    p.add_argument("-n", type=int, default=5)
    p.add_argument("--year", type=int)
    p.set_defaults(fn=cmd_search)

    p = sub.add_parser("find-book", help="OpenAlex 查书的 DOI 版本")
    p.add_argument("title")
    p.add_argument("author", nargs="?")
    p.add_argument("year", nargs="?", type=int)
    p.set_defaults(fn=cmd_find_book)

    p = sub.add_parser("show", help="看一个 DOI 的完整注册元数据与摘要")
    p.add_argument("doi")
    p.set_defaults(fn=cmd_show)

    def note_opts(p):
        p.add_argument("--theme", help="主题分组（与 references/ 文件对应）")
        p.add_argument("--note", help="这篇说了什么：1–3 句转述")
        p.add_argument("--caveat", help="不能拿它证明什么")
        p.add_argument("--cite-as", help="机构作者的正文缩写，如 NASEM")

    p = sub.add_parser("add", help="按 DOI 加入（抓注册元数据；--author 必填，和 --year / --expect 一起防张冠李戴）")
    p.add_argument("doi")
    p.add_argument("--author", required=True, help="第一作者的姓，对不上就拒绝")
    p.add_argument("--year", type=int, help="期望年份（允许差一年）")
    p.add_argument("--expect", help="期望的题目片段")
    note_opts(p)
    p.set_defaults(fn=cmd_add)

    p = sub.add_parser("add-batch", help="批量加入：JSON 数组，每条 {q 或 doi, author, year, expect, theme, note, caveat} 或 {manual:{…}}")
    p.add_argument("file")
    p.set_defaults(fn=cmd_add_batch)

    p = sub.add_parser("note", help="更新已有条目的主题/要点/边界")
    p.add_argument("id")
    note_opts(p)
    p.set_defaults(fn=cmd_note)

    p = sub.add_parser("add-manual", help="手工加入无 DOI 的书/论文集/报告/网页")
    p.add_argument("--type", required=True, choices=["book", "edited-book", "book-chapter", "journal-article", "proceedings-article", "report", "web"])
    p.add_argument("--authors", help='"姓, 名 | 姓, 名"')
    p.add_argument("--orgs", help="机构作者，用 | 分隔")
    p.add_argument("--editors", help='"姓, 名 | 姓, 名"')
    p.add_argument("--year", type=int, required=True)
    p.add_argument("--date", help="网页的完整日期 YYYY-MM-DD")
    p.add_argument("--title", required=True)
    p.add_argument("--subtitle")
    p.add_argument("--container", help="论文集/网站名")
    p.add_argument("--volume")
    p.add_argument("--issue")
    p.add_argument("--page", "--pages", dest="page")
    p.add_argument("--publisher")
    p.add_argument("--edition", type=int)
    p.add_argument("--number", help="报告编号，如 'Report No. 12'")
    p.add_argument("--original", help="译本 / 重印本的原著年份")
    p.add_argument("--isbn")
    p.add_argument("--url")
    p.add_argument("--id", help="条目编号（默认自动生成）")
    note_opts(p)
    p.set_defaults(fn=cmd_add_manual)

    p = sub.add_parser("fix", help="修正标题大小写 / 刊名 / 卷期页 / 年份 / 版次 / 作者 / 编者 / 原著年份（写入 override）")
    p.add_argument("id")
    for k in ("title", "container", "volume", "issue", "page", "publisher"):
        p.add_argument("--" + k)
    p.add_argument("--edition", help="版次数字；0 表示去掉版次")
    p.add_argument("--authors", help='覆盖作者列表："姓, 名 | 姓, 名"，机构作者写 "={机构名}"')
    p.add_argument("--editors", help='章节 / 编著的编者："姓, 名 | 姓, 名"')
    p.add_argument("--original", help="译本 / 重印本的原著年份，显示为 (Original work published 年份)")
    p.add_argument("--year", type=int)
    p.add_argument("--clear", action="store_true", help="清掉全部 override")
    p.set_defaults(fn=cmd_fix)

    p = sub.add_parser("list", help="按主题列出全部文献")
    p.set_defaults(fn=cmd_list)

    p = sub.add_parser("remove")
    p.add_argument("id")
    p.set_defaults(fn=cmd_remove)

    p = sub.add_parser("build", help="sources.json → references.md + source-notes.md")
    p.set_defaults(fn=cmd_build)

    p = sub.add_parser("check", help="核对正文引文：每条都在文献表里、写法合 APA、文献表未过期")
    p.add_argument("--online", action="store_true", help="再核对每个 DOI / URL 能否解析")
    p.set_defaults(fn=cmd_check)

    p = sub.add_parser("i18n-import", help="导入英文要点/边界/英文元数据 JSON（themes_en + entries{id:{note_en,caveat_en,…}}）")
    p.add_argument("file")
    p.set_defaults(fn=cmd_i18n_import)

    args = ap.parse_args()
    try:
        args.fn(args)
    except ConnectionError as e:
        sys.exit(str(e))
    except NotFound as e:
        sys.exit(f"404：{e}")


if __name__ == "__main__":
    main()
