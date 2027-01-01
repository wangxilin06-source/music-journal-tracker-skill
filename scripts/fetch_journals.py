#!/usr/bin/env python3
"""抓取 journals.yaml 中各刊「最新一期」的元数据，输出供模型直接阅读的 JSON。

数据源：CrossRef 为主，OpenAlex 仅作摘要回退。不做任何网页抓取。
仅用标准库（urllib + json），无第三方依赖。

用法：
    python3 scripts/fetch_journals.py                  # 跑全部
    python3 scripts/fetch_journals.py --journal 0022-2909   # 只跑一本
    python3 scripts/fetch_journals.py --out /tmp/x.json
"""

import argparse
import datetime
import html
import json
import os
import re
import sys
import time
import urllib.error
import urllib.parse
import urllib.request

SKILL_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DEFAULT_JOURNALS = os.path.join(SKILL_DIR, "journals.yaml")
DEFAULT_OUT = os.path.join(SKILL_DIR, "out", "latest.json")

# 可选：通过环境变量 CROSSREF_MAILTO 提供联系邮箱，接入 CrossRef / OpenAlex 的 polite pool
# 以获得更稳定的速率；不设置也能走公开通道正常运行。
CONTACT_EMAIL = os.environ.get("CROSSREF_MAILTO", "").strip()

USER_AGENT = (
    f"music-journal-tracker/1.0 (mailto:{CONTACT_EMAIL})"
    if CONTACT_EMAIL else "music-journal-tracker/1.0"
)
ROWS = 100          # 每页条数
MAX_PAGES = 6       # 每刊最多翻几页（防 online-first 刷屏把已编期文章挤出窗口）
ENOUGH_ISSUED = 60  # 已编期条目够这么多就不再翻页
TIMEOUT = 60
MAX_RETRY = 3

SELECT = ",".join([
    "DOI", "title", "author", "volume", "issue", "page",
    "published-print", "published-online", "container-title", "type", "abstract",
])


# ---------------------------------------------------------------- journals.yaml

def load_journals(path):
    """解析 journals.yaml。只支持本文件所用的受限子集：
    顶层 `journals:`，其下为 `- key: value` 的映射列表，value 可为标量或字符串列表。
    """
    journals, cur, pending_list_key = [], None, None
    with open(path, encoding="utf-8") as fh:
        for raw in fh:
            line = raw.rstrip("\n")
            if not line.strip() or line.lstrip().startswith("#"):
                continue
            if line.rstrip() == "journals:":
                continue
            stripped = line.strip()
            indent = len(line) - len(line.lstrip())

            if stripped.startswith("- ") and indent <= 2:
                if cur:
                    journals.append(cur)
                cur, pending_list_key = {}, None
                stripped = stripped[2:].strip()
            elif stripped.startswith("- "):          # 列表值的一项
                if cur is not None and pending_list_key:
                    cur[pending_list_key].append(_scalar(stripped[2:].strip()))
                continue

            if cur is None or ":" not in stripped:
                continue
            key, _, val = stripped.partition(":")
            key, val = key.strip(), val.strip()
            if val == "":
                cur[key], pending_list_key = [], key
            else:
                cur[key], pending_list_key = _scalar(val), None
    if cur:
        journals.append(cur)
    return journals


def _scalar(val):
    val = val.strip().strip('"').strip("'")
    if val.lower() in ("true", "false"):
        return val.lower() == "true"
    return val


# ----------------------------------------------------------------------- HTTP

def http_json(url):
    """GET 并解析 JSON。遇 429 / 5xx 指数退避重试，最多 MAX_RETRY 次。
    404 直接返回 None（表示该 ISSN 不在库中）。"""
    delay = 2.0
    for attempt in range(MAX_RETRY + 1):
        req = urllib.request.Request(url, headers={
            "User-Agent": USER_AGENT,
            "Accept": "application/json",
        })
        try:
            with urllib.request.urlopen(req, timeout=TIMEOUT) as resp:
                return json.load(resp)
        except urllib.error.HTTPError as exc:
            if exc.code == 404:
                return None
            if exc.code in (429, 500, 502, 503, 504) and attempt < MAX_RETRY:
                time.sleep(delay)
                delay *= 2
                continue
            raise
        except (urllib.error.URLError, TimeoutError):
            if attempt < MAX_RETRY:
                time.sleep(delay)
                delay *= 2
                continue
            raise
    return None


def crossref_url(issn, offset):
    params = {
        "sort": "published", "order": "desc", "rows": ROWS, "offset": offset,
        "select": SELECT,
    }
    if CONTACT_EMAIL:
        params["mailto"] = CONTACT_EMAIL
    return f"https://api.crossref.org/journals/{issn}/works?" + urllib.parse.urlencode(params)


# -------------------------------------------------------------- 摘要：纯文本化

_JATS_LABEL = re.compile(
    r"<(jats:)?title[^>]*>\s*(abstract|summary|摘要)\s*</(jats:)?title>", re.I)
_PARA_END = re.compile(r"</(jats:)?(p|sec|title|abstract)\s*>", re.I)
_TAG = re.compile(r"<[^>]+>")


def jats_to_text(raw):
    """把 CrossRef 的 JATS XML 摘要剥成纯文本。不截断、不改写。"""
    if not raw:
        return None
    text = _JATS_LABEL.sub(" ", raw)          # 去掉 "Abstract" 这类小标题
    text = _PARA_END.sub("\n\n", text)        # 段落边界
    text = _TAG.sub("", text)                 # 其余标签
    text = html.unescape(text)
    text = text.replace(" ", " ")
    text = re.sub(r"[ \t]+", " ", text)
    text = re.sub(r" *\n *", "\n", text)
    text = re.sub(r"\n{3,}", "\n\n", text).strip()
    # 兜底：个别刊把标签写成纯文字前缀
    text = re.sub(r"^(abstract|summary)\s*[:.]?\s*", "", text, flags=re.I).strip()
    return text or None


def inverted_index_to_text(index):
    """把 OpenAlex 的 abstract_inverted_index 还原成正常语序的纯文本。"""
    if not index:
        return None
    slots = {}
    for word, positions in index.items():
        for pos in positions:
            slots[pos] = word
    if not slots:
        return None
    text = " ".join(slots[k] for k in sorted(slots))
    text = re.sub(r"\s+", " ", html.unescape(text)).strip()
    # OpenAlex 的分词常把句末标点和下一句首词粘成一个 token（"scales.The"）。
    # 只在「小写字母 + 句末标点 + 大写字母」时补回丢掉的空格，不改动任何字符。
    text = re.sub(r"(?<=[a-z])([.!?])(?=[A-Z])", r"\1 ", text)
    text = re.sub(r"^(abstract|summary)\s*[:.]?\s*", "", text, flags=re.I).strip()
    return text or None


def openalex_abstract(doi):
    """CrossRef 无摘要时，用 DOI 查 OpenAlex 回退。"""
    url = "https://api.openalex.org/works/doi:" + urllib.parse.quote(doi, safe="")
    params = {"select": "abstract_inverted_index"}
    if CONTACT_EMAIL:
        params["mailto"] = CONTACT_EMAIL
    url += "?" + urllib.parse.urlencode(params)
    try:
        data = http_json(url)
    except Exception:
        return None
    if not data:
        return None
    return inverted_index_to_text(data.get("abstract_inverted_index"))


# ----------------------------------------------------------- 「最新一期」判定

def date_parts(item):
    """取出版日期的 date-parts，印刷优先、网络其次。返回补齐到三位的元组。"""
    for key in ("published-print", "published-online", "published", "issued"):
        parts = (item.get(key) or {}).get("date-parts") or []
        if parts and parts[0] and parts[0][0]:
            nums = [int(n) for n in parts[0] if n is not None]
            return tuple(nums + [0] * (3 - len(nums)))[:3]
    return (0, 0, 0)


def date_string(item):
    for key in ("published-print", "published-online", "published", "issued"):
        parts = (item.get(key) or {}).get("date-parts") or []
        if parts and parts[0] and parts[0][0]:
            nums = [int(n) for n in parts[0] if n is not None]
            return "-".join(f"{n:02d}" if i else str(n) for i, n in enumerate(nums))
    return None


def is_issued(item):
    """只保留同时含 volume 和 issue 的条目，排除尚未编期的 online-first 文章；
    整期本身的 journal-issue 记录（无标题无页码）也排除。"""
    if item.get("type") == "journal-issue":
        return False
    return bool(str(item.get("volume") or "").strip()) and \
           bool(str(item.get("issue") or "").strip())


def _doi_tail(item):
    """DOI 末段的数字，用作稳定的次级排序键（如 MTO 这类无页码的网刊）。"""
    nums = re.findall(r"\d+", str(item.get("DOI") or "").rsplit("/", 1)[-1])
    return tuple(int(n) for n in nums[-3:])


def page_key(item):
    """按起始页升序；页码形如 "217-245"，取前半段转 int；无页码者排末尾。"""
    pages = str(item.get("page") or "").strip()
    first = re.split(r"[-–—,]", pages)[0] if pages else ""
    digits = re.sub(r"\D", "", first)
    tail = _doi_tail(item)
    return (0, int(digits), tail) if digits else (1, 0, tail)


def fetch_latest_issue(issn, log):
    """返回 (volume, issue, pub_date, [crossref item, ...])；查不到则返回 None。"""
    items, target = [], None
    for page in range(MAX_PAGES):
        data = http_json(crossref_url(issn, page * ROWS))
        if data is None:
            return None
        batch = (data.get("message") or {}).get("items") or []
        if not batch:
            break
        items.extend(batch)
        issued = [it for it in items if is_issued(it)]
        if issued:
            newest = max(issued, key=date_parts)
            target = (str(newest.get("volume")).strip(), str(newest.get("issue")).strip())
            in_target = [it for it in issued
                         if (str(it.get("volume")).strip(), str(it.get("issue")).strip()) == target]
            # 已见到目标期之外的条目 → 该期已完整落在窗口内
            if len(in_target) < len(issued):
                break
        if len(batch) < ROWS:
            break
        if page + 1 < MAX_PAGES:
            log(f"      翻页（已编期条目 {len(issued)} 条，目标期可能未取尽）")
    if not target:
        return None
    issued = [it for it in items if is_issued(it)]
    in_target = [it for it in issued
                 if (str(it.get("volume")).strip(), str(it.get("issue")).strip()) == target]
    in_target.sort(key=page_key)
    pub_date = date_string(max(in_target, key=date_parts))
    return target[0], target[1], pub_date, in_target


# --------------------------------------------------------------------- 组装

def format_authors(item):
    out = []
    for author in item.get("author") or []:
        family, given = author.get("family"), author.get("given")
        if family and given:
            out.append(f"{family}, {given}")
        elif family or given:
            out.append(family or given)
        elif author.get("name"):
            out.append(author["name"])
    return out


def build_article(item, stats, log):
    article = {}
    titles = [t for t in (item.get("title") or []) if t]
    if titles:
        article["title"] = re.sub(r"\s+", " ", _TAG.sub("", html.unescape(titles[0]))).strip()
    authors = format_authors(item)
    if authors:
        article["authors"] = authors
    if str(item.get("page") or "").strip():
        article["pages"] = str(item["page"]).strip()
    if item.get("DOI"):
        article["doi"] = item["DOI"]
    if item.get("type"):
        article["type"] = item["type"]

    abstract = jats_to_text(item.get("abstract"))
    if abstract:
        stats["abstract_crossref"] += 1
    elif item.get("DOI"):
        abstract = openalex_abstract(item["DOI"])
        if abstract:
            stats["abstract_openalex"] += 1
    if abstract:
        article["abstract"] = abstract
    else:
        stats["abstract_none"] += 1
    return article


def process(journal, stats, log):
    name = journal.get("name_en", "?")
    entry = {"name_en": name}
    if journal.get("publisher"):
        entry["publisher"] = journal["publisher"]

    issns = journal.get("issn") or []
    if isinstance(issns, str):
        issns = [issns]
    if not issns:
        entry["status"] = "error"
        entry["message"] = "journals.yaml 未给出 ISSN"
        log(f"   - {name}: error（缺 ISSN）")
        return entry

    best, errors = None, []
    for issn in issns:
        try:
            found = fetch_latest_issue(issn, log)
        except Exception as exc:                      # 一本失败不中断整轮
            errors.append(f"{issn}: {type(exc).__name__}: {exc}")
            continue
        if not found:
            continue
        if best is None or _issue_sort_key(found) > _issue_sort_key(best[1]):
            best = (issn, found)

    if best is None:
        if errors:
            entry["status"] = "error"
            entry["message"] = "；".join(errors)
            log(f"   - {name}: error — {entry['message']}")
        else:
            entry["status"] = "not_found"
            entry["message"] = "CrossRef 与 OpenAlex 均无该刊最新一期记录"
            log(f"   - {name}: not_found")
        if len(issns) == 1:
            entry["issn"] = issns[0]
        return entry

    issn, (volume, issue, pub_date, items) = best
    entry["issn"] = issn
    entry["status"] = "ok"
    entry["volume"] = volume
    entry["issue"] = issue
    if pub_date:
        entry["pub_date"] = pub_date
    container = [c for c in (items[0].get("container-title") or []) if c]
    if container:
        entry["container_title"] = container[0]
    entry["articles"] = [build_article(it, stats, log) for it in items]
    log(f"   - {name}: v{volume} i{issue}（{pub_date}）{len(entry['articles'])} 篇"
        f" | CrossRef 返回刊名 = {container[0] if container else '—'}")
    return entry


def _issue_sort_key(found):
    """多 ISSN 时比较哪条记录更新：先比日期，再比卷、期的数值部分。"""
    _volume, _issue, pub_date, _items = found
    parts = [int(p) for p in re.findall(r"\d+", pub_date or "")] or [0]
    parts += [0] * (3 - len(parts))
    nums = [int(re.sub(r"\D", "", str(x)) or 0) for x in (_volume, _issue)]
    return tuple(parts[:3]) + tuple(nums)


# ---------------------------------------------------------------------- main

def main(argv=None):
    parser = argparse.ArgumentParser(description="抓取音乐学期刊最新一期元数据")
    parser.add_argument("--journals", default=DEFAULT_JOURNALS, help="journals.yaml 路径")
    parser.add_argument("--journal", metavar="ISSN", help="只跑这一个 ISSN")
    parser.add_argument("--out", default=DEFAULT_OUT, help="输出 JSON 路径")
    args = parser.parse_args(argv)

    def log(msg):
        print(msg, file=sys.stdout, flush=True)

    journals = load_journals(args.journals)
    if args.journal:
        wanted = args.journal.strip()
        journals = [j for j in journals
                    if wanted in ([j["issn"]] if isinstance(j.get("issn"), str)
                                  else (j.get("issn") or []))]
        if not journals:
            log(f"journals.yaml 中没有 ISSN {wanted}")
            return 1

    stats = {"abstract_crossref": 0, "abstract_openalex": 0, "abstract_none": 0}
    log(f"开始抓取 {len(journals)} 本刊……")
    results = []
    for journal in journals:
        try:
            results.append(process(journal, stats, log))
        except Exception as exc:                      # 兜底：绝不中断整轮
            log(f"   - {journal.get('name_en','?')}: error — {exc}")
            results.append({
                "name_en": journal.get("name_en", "?"),
                "publisher": journal.get("publisher"),
                "status": "error",
                "message": f"{type(exc).__name__}: {exc}",
            })

    payload = {
        "fetched_at": datetime.date.today().isoformat(),
        "journals": [{k: v for k, v in j.items() if v not in (None, "", [], {})}
                     for j in results],
    }
    out_dir = os.path.dirname(os.path.abspath(args.out))
    if out_dir:
        os.makedirs(out_dir, exist_ok=True)
    with open(args.out, "w", encoding="utf-8") as fh:
        json.dump(payload, fh, ensure_ascii=False, indent=1)
        fh.write("\n")

    ok = sum(1 for j in results if j.get("status") == "ok")
    nf = sum(1 for j in results if j.get("status") == "not_found")
    er = sum(1 for j in results if j.get("status") == "error")
    arts = sum(len(j.get("articles") or []) for j in results)
    log("")
    log(f"完成：ok {ok} / not_found {nf} / error {er}，共 {arts} 篇文章")
    log(f"摘要来源：CrossRef {stats['abstract_crossref']}，"
        f"OpenAlex 回退 {stats['abstract_openalex']}，无摘要 {stats['abstract_none']}")
    log(f"已写入 {args.out}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
