#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""MangaWeave / Yealico 站点规则离线校验器。

只做两件事：
  1. 结构校验：字段是否齐全、类型是否正确、占位符/正则/函数名是否合法；
  2. 样本校验：给几份本地 HTML/JSON 样本，检查每条选择器能否命中、能取到什么值。

不联网、不需要 App。运行：
  python scripts/validate_rule.py 规则.json
  python scripts/validate_rule.py 规则.json \\
      --page list=samples/list.html \\
      --page detail=samples/detail.html \\
      --page gallery=samples/chapter.html

退出码：0 通过（允许警告）；1 有错误；2 规则文件读不了 / 不是 JSON。
"""

from __future__ import annotations

import argparse
import base64
import json
import os
import re
import sys
import urllib.parse
from pathlib import Path

try:
    from bs4 import BeautifulSoup
except ImportError:  # 结构校验不依赖第三方库
    BeautifulSoup = None


# ---------------------------------------------------------------- 输出

class Report:
    def __init__(self) -> None:
        self.errors = 0
        self.warns = 0

    @staticmethod
    def _out(tag: str, msg: str) -> None:
        print(f"{tag} {msg}")

    def error(self, path: str, msg: str, hint: str = "") -> None:
        self.errors += 1
        self._out("[错误]", f"{path}: {msg}")
        if hint:
            self._out("      ", f"→ {hint}")

    def warn(self, path: str, msg: str, hint: str = "") -> None:
        self.warns += 1
        self._out("[警告]", f"{path}: {msg}")
        if hint:
            self._out("      ", f"→ {hint}")

    def ok(self, path: str, msg: str) -> None:
        self._out("[通过]", f"{path}: {msg}")

    def info(self, path: str, msg: str) -> None:
        self._out("[信息]", f"{path}: {msg}")


def utf8_stdout() -> None:
    for stream in (sys.stdout, sys.stderr):
        try:
            stream.reconfigure(encoding="utf-8")
        except Exception:
            pass


def at(obj, path: str):
    """按点号路径取字典字段；失败返回 None。"""
    cur = obj
    for part in path.split("."):
        if not isinstance(cur, dict):
            return None
        cur = cur.get(part)
    return cur


# ---------------------------------------------------------------- 字段白名单

BASE_FUNCTIONS = {"text", "html", "attr"}
STRING_FUNCTIONS = {
    "pageUrl", "decodeBase64", "decompressFromBase64",
    "removingPercentEncoding", "addingPercentEncoding",
    "replace", "reversed", "regexReplacement", "decryptAES",
}
ALIASES = {
    "decodebase64": "decodeBase64",
    "decompressfrombase64": "decompressFromBase64",
    "removingpercentencoding": "removingPercentEncoding",
    "addingpercentencoding": "addingPercentEncoding",
    "regexreplacement": "regexReplacement",
    "decryptaes": "decryptAES",
}
KNOWN_FUNCTIONS = BASE_FUNCTIONS | STRING_FUNCTIONS
FIXED_FLAGS = {
    "postAll", "gbkUrlEncodingAll", "userAgentMobile",
    "jsNeededAll", "jsNeededList", "jsNeededLatest", "jsNeededCategory",
    "jsNeededCategoryList", "jsNeededDetail", "jsNeededGallery", "jsNeededSearch",
    "scrollList", "scrollLatest", "scrollCategory", "scrollCategoryList",
    "scrollDetail", "scrollGallery", "scrollSearch",
    "postList", "postLatest", "postCategory", "postCategoryList",
    "postDetail", "postGallery", "postSearch",
    "gbkCharsetList", "gbkCharsetLatest", "gbkCharsetCategory",
    "gbkCharsetCategoryList", "gbkCharsetDetail", "gbkCharsetGallery", "gbkCharsetSearch",
    "big5CharsetList", "big5CharsetLatest", "big5CharsetCategory",
    "big5CharsetCategoryList", "big5CharsetDetail", "big5CharsetGallery", "big5CharsetSearch",
}
TAGS = ("All", "List", "Latest", "Category", "CategoryList", "Detail", "Gallery", "Search")


def split_top(text: str, sep: str) -> list[str]:
    """按顶层分隔符切分，忽略括号内的分隔符（正则里常见逗号和点）。"""
    parts, buf, depth = [], [], 0
    for ch in text:
        if ch == "(":
            depth += 1
        elif ch == ")":
            depth = max(0, depth - 1)
        if ch == sep and depth == 0:
            parts.append("".join(buf))
            buf = []
        else:
            buf.append(ch)
    parts.append("".join(buf))
    return [p for p in parts if p != ""]


def function_names(chain: str) -> list[str]:
    names = []
    for alternative in split_top(chain, ","):
        for step in split_top(alternative, "."):
            name = step.split("(", 1)[0].strip()
            names.append(ALIASES.get(name, name))
    return names


# ---------------------------------------------------------------- 结构校验

def check_selector(spec, path: str, rep: Report) -> None:
    if spec is None:
        return
    if not isinstance(spec, dict):
        rep.error(path, "选择器必须是对象，例如 {\"selector\": \"a\", \"function\": \"attr\", \"param\": \"href\"}")
        return
    selector = spec.get("selector")
    if not isinstance(selector, str) or not selector.strip():
        rep.error(path + ".selector", "选择器为空", "写 CSS 选择器；取当前列表项的属性时写 \"this\"")
        return
    selector = selector.strip()
    if selector == "this" and path.endswith(".item"):
        rep.warn(path + ".selector", "item 不应该写 \"this\"", "item 要写能选中多个条目的 CSS 选择器")
    if selector.startswith("this") and selector != "this":
        rep.warn(path + ".selector", f"选择器 {selector!r} 不是合法写法", "当前节点请只写 \"this\"，再用 function 处理")

    chain = spec.get("function")
    if chain is not None:
        if not isinstance(chain, str) or not chain.strip():
            rep.error(path + ".function", "function 不能为空字符串", "不需要处理时删掉该字段，默认按 text 取文本")
        else:
            if chain.count("(") != chain.count(")"):
                rep.error(path + ".function", f"括号不配对：{chain}")
            for name in function_names(chain):
                if name not in KNOWN_FUNCTIONS:
                    rep.error(
                        path + ".function",
                        f"未知函数 {name}",
                        "只支持：text / html / attr / pageUrl / decodeBase64 / "
                        "decompressFromBase64 / removingPercentEncoding / addingPercentEncoding / "
                        "replace / reversed / regexReplacement / decryptAES",
                    )
            if "attr" in function_names(chain) and not (spec.get("param") or "").strip():
                rep.warn(path + ".param", "用了 attr 但没写 param", "例如 \"param\": \"href\" 或 \"param\": \"data-src,src\"")

    param = spec.get("param")
    if param is not None and (not isinstance(param, str) or not param.strip()):
        rep.warn(path + ".param", "param 是空字符串", "attr 需要属性名；其它函数不需要 param")
    if isinstance(param, str) and " " in param.strip():
        rep.warn(path + ".param", "多个属性请用英文逗号分隔", "例如 \"data-src,src\"；用空格会拼出坏 URL")

    regex = spec.get("regex")
    if regex is not None:
        if not isinstance(regex, str) or not regex:
            rep.error(path + ".regex", "regex 必须是非空字符串")
        else:
            try:
                compiled = re.compile(regex)
            except re.error as exc:
                rep.error(path + ".regex", f"正则无法编译：{exc}")
            else:
                replacement = spec.get("replacement") or "$1"
                if isinstance(replacement, str):
                    for num in re.findall(r"\$(\d+)", replacement):
                        if int(num) > compiled.groups:
                            rep.warn(
                                path + ".replacement",
                                f"引用了 ${num}，但正则只有 {compiled.groups} 个分组",
                                "用 {source:} 可以在不匹配时保留原值",
                            )


def walk_selectors(node, prefix: str):
    if isinstance(node, dict):
        if "selector" in node:
            yield prefix, node
        for key, value in node.items():
            if key == "selector":
                continue
            yield from walk_selectors(value, f"{prefix}.{key}")
    elif isinstance(node, list):
        for idx, value in enumerate(node):
            yield from walk_selectors(value, f"{prefix}[{idx}]")


def check_flags(site: dict, rep: Report) -> None:
    flags = site.get("flags")
    if flags is None:
        return
    if isinstance(flags, dict):
        rep.info("site.flags", "flags 写成对象也可以；引擎会按 true/false 合并")
        return
    if not isinstance(flags, list):
        rep.error("site.flags", "flags 必须是数组或对象")
        return
    for flag in flags:
        if not isinstance(flag, str):
            rep.error("site.flags", f"flag 必须是字符串，收到 {flag!r}")
            continue
        if flag == "scrollAll":
            rep.warn("site.flags", "scrollAll 无效", "滚动要写成 scrollList / scrollGallery 等带页面类型的形式")
        elif flag == "http1Only":
            rep.warn("site.flags", "http1Only 不是 flag", "请写成 site.http1Only: true")
        elif flag not in FIXED_FLAGS:
            rep.warn("site.flags", f"未知 flag：{flag}", "拼写错误时不会生效；确认是引擎支持的 flag")


# ---------------------------------------------------------------- chapterApi JSONPath

# 这些字段由 App 的简化 JSONPath 读取器（ImagePayloadDecoder.readJsonPath）直接取值，
# 只支持 $.a.b[0].c 形式：点号取键 + 非负数字下标。其它选择器走 Jayway JSONPath，不在此列。
CHAPTER_API_JSON_PATH_FIELDS = (
    ("items", True),
    ("title", False),
    ("chapterSlug", False),
    ("chapterId", False),
    ("desc", False),
    ("pageItems", True),
    ("pageOrder", True),
)

_JSONPATH_BRACKET = re.compile(r"\[([^\]]*)\]")
_JSONPATH_STAR_INDEX = re.compile(r"\[\s*\*\s*\]")
_JSONPATH_TRAILING_STAR = re.compile(r"(?:\[\s*\*\s*\])+$")
_JSONPATH_INTEGER = re.compile(r"[-+]?\d+")


def _unsupported_json_path(raw: str, array_field: bool) -> list[tuple[str, str]]:
    """返回简化 JSONPath 中读不到（或语义与 Jayway 不同）的写法；合法路径返回空列表。"""
    path = raw.strip()
    problems: list[tuple[str, str]] = []
    outside = _JSONPATH_BRACKET.sub("", path)
    if ".." in outside:
        problems.append(("..（递归下降）", "递归下降请写出完整键路径，例如把 $..chapters 写成 $.data.chapters"))
    if "?(" in path:
        problems.append(("?()（过滤表达式）", "过滤表达式请改为具体下标，例如 $.results.list[0]"))

    star_matches = list(_JSONPATH_STAR_INDEX.finditer(path))
    for match in _JSONPATH_BRACKET.finditer(path):
        content = match.group(1).strip()
        if not content:
            problems.append(("[]（空下标）", "下标不能为空，例如 $.a[0]"))
            continue
        if content == "*" or "?" in content:
            continue  # [*] 与过滤表达式单独处理
        if ":" in content:
            problems.append((f"[{content}]（切片）", "切片请改成单个下标，例如 $.a[0]"))
        elif "," in content:
            problems.append((f"[{content}]（并集）", "并集请改成单个下标，例如 $.a[0]"))
        elif _JSONPATH_INTEGER.fullmatch(content):
            if content.startswith("-"):
                problems.append((f"[{content}]（负数下标）", "下标只能是非负整数，例如 [-1] 写成 [0]"))
        elif content.startswith("'") or content.startswith('"'):
            problems.append((f"[{content}]（引号键）", "带引号的键请改成点号写法，例如 $['results'] 写成 $.results"))
        else:
            problems.append((f"[{content}]（非数字下标）", "下标只能是非负整数，例如 $.a[0]"))

    if star_matches:
        trailing_only = len(star_matches) == 1 and star_matches[0].end() == len(path)
        if trailing_only:
            stripped = _JSONPATH_TRAILING_STAR.sub("", path)
            if array_field:
                hint = f"去掉尾随的 [*] 写成 {stripped}，引擎会自动逐项遍历数组"
            else:
                hint = f"去掉尾随的 [*] 写成 {stripped}；该字段只接收单个值，只有 items/pageItems/pageOrder 指向数组"
        else:
            replaced = _JSONPATH_STAR_INDEX.sub("[0]", path)
            hint = f"简化语法不能自动展开数组，请改用数字下标，例如把 [*] 换成 [0] 写成 {replaced}"
        problems.append(("[*]（通配下标）", hint))
    if "*" in outside:
        problems.append(("*（通配键）", "通配键请写具体键名，例如 $.*.title 写成 $.results.title"))
    return problems


def check_chapter_api_json_paths(chapter_api: dict, rep: Report) -> None:
    for field, array_field in CHAPTER_API_JSON_PATH_FIELDS:
        value = chapter_api.get(field)
        if not isinstance(value, str):
            continue
        path = value.strip()
        if not path:
            continue
        problems = _unsupported_json_path(path, array_field)
        if not problems:
            continue
        kinds = "、".join(token for token, _ in problems)
        hints = "；".join(dict.fromkeys(hint for _, hint in problems))
        rep.warn(
            f"ext.chapterApi.{field}",
            f"JSONPath {path!r} 含有简化读取器不支持的写法：{kinds}。"
            "chapterApi 的 JSONPath 只支持 “$.a.b[0].c”（点号取键 + 非负数字下标），"
            "例如 $.data.chapters、$.results.list[0].title。",
            f"建议：{hints}",
        )


def check_structure(root: dict, rep: Report) -> dict | None:
    if not isinstance(root, dict):
        rep.error("规则", "顶层必须是 JSON 对象")
        return None

    version = root.get("schemaVersion")
    if version is None:
        rep.info("schemaVersion", "未写，按默认值 1 处理")
    elif not isinstance(version, int):
        rep.error("schemaVersion", "必须是整数", "推荐写 \"schemaVersion\": 1")
    elif version != 1:
        rep.warn("schemaVersion", f"当前版本是 {version}，本文档按 1 描述", "确认 App 支持该版本")

    site = root.get("site")
    if site is None:
        site = root
        rep.warn("规则", "没有 site 节点，已按旧格式把根对象当作 site", "推荐外层写 {\"schemaVersion\":1,\"site\":{...}}")
    if not isinstance(site, dict):
        rep.error("site", "必须是对象")
        return None

    name = site.get("name")
    if not isinstance(name, str) or not name.strip():
        rep.error("site.name", "缺少站点名称", "这是 App 里显示的源名称")
    domain = site.get("domain")
    if not isinstance(domain, str) or not domain.strip():
        rep.warn("site.domain", "缺少域名", "相对链接要靠它补全；写主机名，例如 www.example.com")
    elif "://" in domain or "/" in domain:
        rep.warn("site.domain", f"domain 应该只写主机名，当前是 {domain!r}", "去掉协议和路径，例如 www.example.com")

    index_url = site.get("indexUrl")
    if not isinstance(index_url, str) or not index_url.strip():
        rep.error("site.indexUrl", "缺少列表页地址", "列表规则会用它来抓第一页")
    else:
        if not re.match(r"^https?://", index_url):
            rep.error("site.indexUrl", "必须是 http:// 或 https:// 开头的绝对地址")
        if "{page" not in index_url and "{offset" not in index_url:
            rep.warn("site.indexUrl", "不含 {page:1} 或 {offset:1}", "只能看第 1 页；有分页时写成 .../list-{page:1}.html")

    for key in ("latestUrl", "searchUrl"):
        value = site.get(key)
        if value is not None and (not isinstance(value, str) or not value.strip()):
            rep.warn(f"site.{key}", "是空字符串，等同于没写")
        elif isinstance(value, str) and not re.match(r"^https?://", value):
            rep.error(f"site.{key}", "必须是绝对地址")

    # detailUrl
    detail_url = site.get("detailUrl")
    if detail_url is not None and not isinstance(detail_url, str):
        rep.error("site.detailUrl", "必须是字符串模板")

    # 列表规则
    index_rule = site.get("indexRule")
    list_rules = site.get("listRules")
    if index_rule is None and not list_rules:
        rep.error("site.indexRule", "缺少列表规则", "至少写 indexRule，或在 listRules 里给一组规则")
    if list_rules is not None:
        if not isinstance(list_rules, list) or not list_rules:
            rep.error("site.listRules", "必须是非空数组")
        else:
            for idx, rule in enumerate(list_rules):
                if not isinstance(rule, dict):
                    rep.error(f"site.listRules[{idx}]", "必须是对象")
    rule = index_rule if isinstance(index_rule, dict) else (
        list_rules[0] if isinstance(list_rules, list) and list_rules and isinstance(list_rules[0], dict) else {})
    if not (rule.get("item") or {}).get("selector"):
        rep.error("site.indexRule.item", "缺少 item.selector", "先找列表里重复出现的那一层容器，例如 .comic-card")
    if not rule.get("title") and not rule.get("name"):
        rep.warn("site.indexRule.title", "缺少标题选择器", "列表会没有标题")
    if not rule.get("cover") and not rule.get("url") and not rule.get("link"):
        rep.warn("site.indexRule", "既没有封面也没有详情链接", "列表项点不进详情页")

    # 详情规则
    detail_rule = site.get("detailRule")
    if not isinstance(detail_rule, dict):
        rep.error("site.detailRule", "缺少详情规则", "没有它就无法打开作品详情和章节")
        detail_rule = {}
    chapter_rule = detail_rule.get("chapterRule")
    chapter_api = (site.get("ext") or {}).get("chapterApi") if isinstance(site.get("ext"), dict) else None
    if not (isinstance(chapter_rule, dict) and (chapter_rule.get("item") or {}).get("selector")) and not (
        isinstance(chapter_api, dict) and chapter_api.get("url")
    ):
        rep.warn("site.detailRule.chapterRule.item", "没有章节项选择器", "详情页会没有章节；章节由接口返回时改用 ext.chapterApi")
    if isinstance(chapter_rule, dict) and (chapter_rule.get("item") or {}).get("selector"):
        if not chapter_rule.get("url") and not chapter_rule.get("link"):
            rep.warn("site.detailRule.chapterRule.url", "没有章节地址选择器", "章节点不开")

    if isinstance(chapter_api, dict) and chapter_api:
        if chapter_api.get("url"):
            if not chapter_api.get("items"):
                rep.warn("ext.chapterApi.items", "有 url 但缺 items", "章节数组的 JSON 路径，例如 $.data.chapters")
            if not (chapter_api.get("chapterUrl") or chapter_api.get("chapterSlug")):
                rep.warn("ext.chapterApi", "拼不出章节地址", "需要 chapterUrl 或 chapterSlug")
        if chapter_api.get("pageApi") and not chapter_api.get("pageItems"):
            rep.warn("ext.chapterApi.pageItems", "有 pageApi 但缺 pageItems", "图片数组在响应里的 JSON 路径")
        check_chapter_api_json_paths(chapter_api, rep)

    # 阅读规则
    gallery = site.get("galleryRule")
    has_page_api = isinstance(chapter_api, dict) and bool(chapter_api.get("pageApi"))
    if not isinstance(gallery, dict):
        if not has_page_api:
            rep.error("site.galleryRule", "缺少阅读规则", "没有它就无法显示章节图片")
        gallery = {}
    if not has_page_api:
        image = gallery.get("image")
        item = gallery.get("item")
        if not image and not item:
            rep.error("site.galleryRule", "item 和 image 都为空", "至少要能取到图片地址")
        elif not image:
            rep.error("site.galleryRule.image", "缺少图片选择器", "写 {\"selector\":\"this\",\"function\":\"attr\",\"param\":\"src\"}")
        if item and not image:
            rep.error("site.galleryRule.image", "有 item 但没有 image，取不到图片")
        if image and not item:
            rep.info("site.galleryRule", "只有 image：按单图/整页规则处理")
    if gallery.get("secondLevelPageUrl") and not gallery.get("item"):
        rep.warn("site.galleryRule.secondLevelPageUrl", "需要 item 才能逐项进入二级页")

    page_templates = gallery.get("chapterPageUrls")
    if page_templates is not None:
        if not isinstance(page_templates, list):
            rep.error("site.galleryRule.chapterPageUrls", "必须是数组")
        else:
            for idx, tpl in enumerate(page_templates):
                path = f"site.galleryRule.chapterPageUrls[{idx}]"
                if not isinstance(tpl, dict):
                    rep.error(path, "必须是对象")
                    continue
                url = tpl.get("url")
                if not isinstance(url, str) or not url.strip():
                    rep.error(path + ".url", "缺少模板地址")
                elif "{page" not in url and "{chapter" not in url:
                    rep.warn(path + ".url", "不含 {page}/{chapter} 占位符", "推不出第 2 页")
                match = tpl.get("match")
                if match:
                    try:
                        re.compile(match)
                    except (re.error, TypeError) as exc:
                        rep.error(path + ".match", f"正则无法编译：{exc}")
    chapter_page_url = gallery.get("chapterPageUrl")
    if chapter_page_url is not None:
        if not isinstance(chapter_page_url, str):
            rep.error("site.galleryRule.chapterPageUrl", "必须是字符串")
        elif "{page" not in chapter_page_url and "{chapter" not in chapter_page_url:
            rep.warn("site.galleryRule.chapterPageUrl", "不含 {page}/{chapter} 占位符", "第 2 页会与第 1 页相同")
    if gallery.get("totalPages") and not (
        page_templates or chapter_page_url or gallery.get("nextPage")
    ):
        rep.warn(
            "site.galleryRule.totalPages",
            "只声明总页数，不会自动翻页",
            "多页章节还要写 chapterPageUrl / chapterPageUrls / nextPage",
        )
    sequence = gallery.get("imageSequence")
    if isinstance(sequence, dict):
        if not sequence.get("total") and not isinstance(sequence.get("totalCount"), int):
            rep.warn("site.galleryRule.imageSequence", "缺少 total 或 totalCount", "图集规则需要知道总张数")
        if not sequence.get("regex") or not sequence.get("replacement"):
            rep.error("site.galleryRule.imageSequence", "缺少 regex 或 replacement", "用首图地址推导后续图片")

    # 详情页的章节目录分页
    chapter_page = detail_rule.get("chapterPageUrl")
    if chapter_page is not None:
        if not isinstance(chapter_page, str):
            rep.error("site.detailRule.chapterPageUrl", "必须是字符串")
        elif "{page" not in chapter_page:
            rep.warn("site.detailRule.chapterPageUrl", "不含 {page} 占位符", "推不出章节目录第 2 页")
        if not (isinstance(chapter_rule, dict) and (chapter_rule.get("item") or {}).get("selector")):
            rep.error("site.detailRule.chapterPageUrl", "需要 chapterRule.item 才能合并章节")

    # 搜索
    search_url = site.get("searchUrl")
    ext = site.get("ext") if isinstance(site.get("ext"), dict) else {}
    if not search_url:
        if not (ext.get("searchUnavailable") or "").strip():
            rep.info("site.searchUrl", "未配置搜索；若站点确实没有站内搜索，建议在 ext.searchUnavailable 写明原因")
    else:
        if "{keyword" not in search_url:
            rep.warn("site.searchUrl", "不含 {keyword:} 占位符", "搜索结果不会随关键词变化")
        if not (site.get("searchRule") or {}).get("item"):
            rep.info("site.searchRule", "未单独写搜索结果规则，会回退 indexRule")
    search_prepare = site.get("searchPrepare")
    if search_prepare is not None:
        if not isinstance(search_prepare, dict):
            rep.error("site.searchPrepare", "必须是对象")
        elif not search_prepare.get("url"):
            rep.error("site.searchPrepare.url", "缺少预请求地址")

    # 分类
    category = site.get("category")
    if category is not None:
        if not isinstance(category, dict):
            rep.error("site.category", "必须是对象")
        else:
            items = category.get("items")
            valid_items = 0
            if items is not None:
                if not isinstance(items, list):
                    rep.error("site.category.items", "必须是数组")
                else:
                    for idx, item in enumerate(items):
                        if not isinstance(item, dict) or not item.get("title") or not item.get("url"):
                            rep.warn(f"site.category.items[{idx}]", "缺少 title 或 url", "静态分类项必须两者都有")
                        else:
                            valid_items += 1
            cat_rule = category.get("rule")
            if valid_items == 0:
                if not category.get("url"):
                    rep.warn("site.category.url", "没有静态 items，也没有分类总览地址", "App 不会显示分类筛选")
                if not (isinstance(cat_rule, dict) and (cat_rule.get("item") or {}).get("selector")):
                    rep.warn("site.category.rule.item", "缺少分类项选择器", "解析不出分类")
            list_url = category.get("listUrl")
            if isinstance(list_url, str) and list_url and "{page" not in list_url:
                rep.warn("site.category.listUrl", "不含 {page:1}", "分类内只能看第 1 页")
            page_url = category.get("pageUrl")
            if isinstance(page_url, str) and page_url and "{page" not in page_url:
                rep.warn("site.category.pageUrl", "不含 {page}", "分类总览第 2 页会重复第 1 页")

    # 镜像
    mirrors = site.get("mirrors")
    if mirrors is not None:
        if not isinstance(mirrors, list):
            rep.error("site.mirrors", "必须是数组")
        else:
            for idx, mirror in enumerate(mirrors):
                if not isinstance(mirror, str) or not mirror.strip():
                    rep.error(f"site.mirrors[{idx}]", "必须是非空字符串")
                elif "://" in mirror or "/" in mirror:
                    rep.warn(
                        f"site.mirrors[{idx}]",
                        f"只写主机名，当前是 {mirror!r}",
                        "引擎只替换域名、保留路径；跨路径结构的镜像不能放这里",
                    )

    # headers / http1Only / pages
    headers = site.get("headers")
    if headers is not None and not isinstance(headers, dict):
        rep.error("site.headers", "必须是对象，例如 {\"user-agent\": \"...\"}")
    http1 = site.get("http1Only")
    if http1 is not None and not isinstance(http1, bool):
        rep.error("site.http1Only", "必须是 true / false")
    pages = site.get("pages")
    if pages is not None:
        if not isinstance(pages, list) or not all(isinstance(p, dict) for p in pages):
            rep.error("site.pages", "必须是对象数组（多页规则覆盖）")
    ext_headers = ext.get("imageHeaders") if isinstance(ext, dict) else None
    if ext_headers is not None and not isinstance(ext_headers, dict):
        rep.error("ext.imageHeaders", "必须是对象，例如 {\"referer\": \"https://example.com/\"}")

    check_flags(site, rep)

    for path, spec in walk_selectors(site, "site"):
        check_selector(spec, path, rep)

    return site


# ---------------------------------------------------------------- 样本解析辅助

def json_path(data, expr: str):
    """极简 JSONPath：$.a.b、$.a[*].b、$root、+ 多路径。"""
    results = []
    for path in split_top(expr, "+"):
        path = path.strip()
        if path.startswith("$root"):
            path = "$" + path[len("$root"):]
        if not path.startswith("$"):
            continue
        body = path[1:]
        if body.startswith("."):
            body = body[1:]
        nodes = [data]
        for raw in [p for p in body.split(".") if p]:
            is_list = raw.endswith("[*]")
            key = raw[:-3] if is_list else raw
            nxt = []
            for node in nodes:
                if isinstance(node, dict) and key in node:
                    nxt.append(node[key])
                elif isinstance(node, list):
                    nxt.extend(x.get(key) for x in node if isinstance(x, dict))
            if is_list:
                expanded = []
                for item in nxt:
                    expanded.extend(item if isinstance(item, list) else [item])
                nxt = expanded
            nodes = nxt
        results.extend(nodes)
    return results


def select_all(soup, selector: str):
    selector = (selector or "").strip()
    if not selector:
        return []
    if selector.startswith("$"):
        return json_path(soup, selector) if isinstance(soup, (dict, list)) else []
    if BeautifulSoup is None:
        return []
    try:
        return soup.select(selector)
    except Exception:
        return []


def apply_string(name: str, text: str, spec: dict) -> str:
    if name == "pageUrl":
        return spec.get("_page_url", "")
    if name == "decodeBase64":
        try:
            return base64.b64decode(text + "=" * (-len(text) % 4)).decode("utf-8", "replace")
        except Exception:
            return ""
    if name == "removingPercentEncoding":
        return urllib.parse.unquote(text)
    if name == "addingPercentEncoding":
        return urllib.parse.quote(text, safe="")
    if name == "replace":
        # replace(old,new) / replace(old,with:new)；命名参数用冒号（与引擎一致）
        chain = spec.get("function", "")
        match = re.search(r"replace\((.*)\)", chain)
        if not match:
            return text
        parts = split_top(match.group(1), ",")
        old = parts[0].strip().strip("'\"") if parts else ""
        new = ""
        if len(parts) > 1:
            second = parts[1].strip()
            new = second[5:].strip().strip("'\"") if second.startswith("with:") else second.strip("'\"")
        return text.replace(old, new) if old else text
    if name == "reversed":
        return text[::-1]
    if name == "regexReplacement":
        regex = spec.get("regex")
        if not regex:
            return text
        return apply_regex(text, spec)
    # decompressFromBase64 / decryptAES 需要额外实现，样本校验时保留原值
    return text


def apply_regex(value: str, spec: dict) -> str:
    regex = spec.get("regex")
    if not regex:
        return value
    replacement = spec.get("replacement") or "$1"
    fallback = "{source:}" in replacement
    template = replacement.replace("{source:}", "")
    try:
        match = re.search(regex, value)
    except re.error:
        return value
    if not match:
        return value if fallback else ""
    return re.sub(r"\$(\d+)", lambda m: match.group(int(m.group(1))) if int(m.group(1)) <= match.re.groups else "", template)


def apply_field(spec, soup, item=None) -> str:
    if not spec or not isinstance(spec, dict):
        return ""
    selector = (spec.get("selector") or "").strip()
    if not selector:
        return ""
    if selector == "this":
        nodes = [item] if item is not None else []
    else:
        nodes = select_all(item if item is not None else soup, selector)
    if not nodes:
        return ""
    first = nodes[0]
    if isinstance(first, (dict, list)):
        value = json.dumps(first, ensure_ascii=False) if isinstance(soup, (dict, list)) else str(first)
    elif isinstance(first, str):
        value = first
    else:
        chain = (spec.get("function") or "text").strip()
        value = ""
        for alternative in split_top(chain, ",") or ["text"]:
            steps = split_top(alternative, ".") or ["text"]
            name = steps[0].split("(", 1)[0].strip()
            if name == "attr":
                attrs = [p.strip() for p in (spec.get("param") or "href").split(",") if p.strip()]
                for attr in attrs:
                    candidate = first.get(attr) or ""
                    if candidate:
                        value = candidate
                        break
            elif name == "html":
                value = first.decode_contents()
            elif name == "text":
                value = first.get_text(" ", strip=True)
            else:
                value = apply_string(name, first.get_text(" ", strip=True), spec)
            for step in steps[1:]:
                value = apply_string(step.split("(", 1)[0].strip(), value, spec)
            if value:
                break
    value = value.strip()
    if spec.get("regex") and "regexReplacement" not in (spec.get("function") or ""):
        value = apply_regex(value, spec)
    return value


def load_sample(path: str):
    text = Path(path).read_text(encoding="utf-8", errors="replace")
    if path.lower().endswith(".json") or text.lstrip().startswith("{"):
        return json.loads(text)
    if BeautifulSoup is None:
        return None
    return BeautifulSoup(text, "html.parser")


def check_list(rule: dict, soup, rep: Report, role: str) -> None:
    site = rule.get("site") or rule
    list_rule = (site.get("searchRule") if role == "search" else None) or site.get("indexRule") or \
        (site.get("listRules") or [{}])[0]
    item_sel = ((list_rule.get("item") or {}).get("selector") or "").strip()
    if not item_sel:
        return
    nodes = select_all(soup, item_sel)
    if not nodes:
        hint = "先用浏览器确认页面里真的有这些节点；若内容是 JS 注入，改用 jsNeeded" + (
            "Search" if role == "search" else "List") + "；若选择器写错，从外层容器开始逐级收窄"
        rep.error(f"{role}.item", f"选择器 0 命中：{item_sel}", hint)
        return
    rep.ok(f"{role}.item", f"命中 {len(nodes)} 个条目（{item_sel}）")
    rows = []
    for node in nodes[:5]:
        rows.append({
            "title": apply_field(list_rule.get("title") or list_rule.get("name"), soup, node),
            "cover": apply_field(list_rule.get("cover") or list_rule.get("thumbnail"), soup, node),
            "url": apply_field(list_rule.get("url") or list_rule.get("link"), soup, node),
        })
    bad = [i + 1 for i, row in enumerate(rows) if not row["title"] or not (row["cover"] or row["url"])]
    if bad:
        rep.warn(f"{role}.item", f"前 5 项中的第 {bad} 项缺标题或链接/封面", "检查 title/url/cover 选择器是否相对 item 生效")
    for i, row in enumerate(rows[:3], 1):
        print(f"        · [{i}] {row['title'][:24]:24} | {row['cover'][:44]:44} | {row['url'][:40]}")


def check_detail(rule: dict, soup, rep: Report) -> None:
    site = rule.get("site") or rule
    detail = site.get("detailRule") or {}
    for field in ("title", "cover", "author", "category", "description", "status"):
        spec = detail.get(field)
        if not spec:
            continue
        nodes = select_all(soup, spec.get("selector", "")) if (spec.get("selector") or "").strip() not in ("", "this") else []
        value = apply_field(spec, soup)
        if not nodes and (spec.get("selector") or "").strip() != "this":
            rep.error(f"detail.{field}", f"选择器 0 命中：{spec.get('selector')}")
        elif not value:
            rep.warn(f"detail.{field}", f"命中 {len(nodes)} 个但取值为空")
        else:
            rep.ok(f"detail.{field}", value[:50])

    chapter_rule = detail.get("chapterRule") or {}
    chapter_sel = ((chapter_rule.get("item") or {}).get("selector") or "").strip()
    api = (site.get("ext") or {}).get("chapterApi") or {}
    album = detail.get("photoAlbumLink")
    if album:
        album_value = apply_field(album, soup)
        if album_value:
            rep.ok("detail.photoAlbumLink", album_value[:70])
        else:
            rep.error("detail.photoAlbumLink", "取值为空", "章节在二级目录页时，这里要能取到目录页地址")
    if not chapter_sel:
        if api.get("url"):
            rep.info("detail.chapterRule", "章节由 ext.chapterApi 获取，静态样本里没有章节 DOM")
        return
    nodes = select_all(soup, chapter_sel)
    if not nodes:
        rep.error(
            "detail.chapterRule.item",
            f"选择器 0 命中：{chapter_sel}",
            "先确认详情页 HTML 里真的有章节；没有就是 JS 注入（jsNeededDetail）、二级目录页（photoAlbumLink）或接口（ext.chapterApi）",
        )
        return
    rep.ok("detail.chapterRule.item", f"命中 {len(nodes)} 章")
    for node in nodes[:3]:
        title = apply_field(chapter_rule.get("title") or chapter_rule.get("name"), soup, node)
        url = apply_field(chapter_rule.get("url") or chapter_rule.get("link"), soup, node)
        print(f"        · {title[:28]:28} | {url[:56]}")
        if not url:
            rep.warn("detail.chapterRule.url", "有章节项但章节地址为空", "检查选择器是否指向 <a>，以及 attr param 是否为 href")


def check_gallery(rule: dict, soup, rep: Report) -> None:
    site = rule.get("site") or rule
    api = (site.get("ext") or {}).get("chapterApi") or {}
    if api.get("pageApi"):
        rep.info("gallery", "图片由 ext.chapterApi.pageApi 获取，静态样本跳过")
        return
    gallery = site.get("galleryRule") or {}
    item_sel = ((gallery.get("item") or {}).get("selector") or "").strip()
    image = gallery.get("image") or {}
    if gallery.get("secondLevelPageUrl"):
        if not item_sel:
            rep.warn("gallery.secondLevelPageUrl", "需要 item 才能逐项进入二级页")
            return
        nodes = select_all(soup, item_sel)
        if not nodes:
            rep.error("gallery.item", f"选择器 0 命中：{item_sel}")
            return
        rep.ok("gallery.item", f"命中 {len(nodes)} 个二级页入口；请再提供一张二级页 HTML 校对 image")
        return
    if not item_sel:
        value = apply_field(image, soup)
        if value:
            rep.ok("gallery.image", f"单图规则取到：{value[:80]}")
        else:
            rep.warn("gallery.image", "单图规则取值为空", "确认图片在页面根节点，或需要 jsNeededGallery")
        return
    nodes = select_all(soup, item_sel)
    if not nodes:
        if "jsNeededGallery" in str(site.get("flags") or ""):
            rep.info("gallery.item", "静态 HTML 里 0 命中；声明了 jsNeededGallery，需以 App 渲染后为准")
        else:
            rep.error(
                "gallery.item",
                f"选择器 0 命中：{item_sel}",
                "先看页面源码里图片是否真的在 HTML 中；不在就判断是否需要 jsNeededGallery",
            )
        return
    rep.ok("gallery.item", f"命中 {len(nodes)} 张图")
    samples = [apply_field(image, soup, node) for node in nodes[:5]]
    for value in samples[:3]:
        print(f"        · {value[:96]}")
    if not any(samples):
        rep.warn("gallery.image", "图片选择器取值为空", "懒加载站常把真实地址放在 data-src / data-original")
    if gallery.get("chapterPageUrl") or gallery.get("chapterPageUrls") or gallery.get("nextPage"):
        rep.info("gallery", "已声明章内翻页；离线校验只看当前样本页，整话页数需在 App 中核对")
    total_spec = gallery.get("totalPages")
    if total_spec:
        total = apply_field(total_spec, soup)
        if total:
            rep.ok("gallery.totalPages", f"从样本读到总页数 {total}")
        else:
            rep.warn("gallery.totalPages", "样本里没读到总页数", "检查选择器和 regex；读不到时不会自动并发生成后续页")


def check_category(rule: dict, soup, rep: Report) -> None:
    category = (rule.get("site") or rule).get("category") or {}
    if category.get("items"):
        rep.ok("category.items", f"静态分类 {len(category.get('items') or [])} 项")
        return
    sel = ((category.get("rule") or {}).get("item") or {}).get("selector") or ""
    if not sel:
        return
    nodes = select_all(soup, sel)
    if not nodes:
        rep.error("category.rule.item", f"选择器 0 命中：{sel}")
        return
    rep.ok("category.rule.item", f"命中 {len(nodes)} 个分类")
    spec = category.get("rule") or {}
    for node in nodes[:5]:
        title = apply_field(spec.get("title") or spec.get("name"), soup, node)
        url = apply_field(spec.get("url") or spec.get("link"), soup, node)
        print(f"        · {title[:20]:20} | {url[:56]}")


# ---------------------------------------------------------------- 主流程

def main() -> int:
    utf8_stdout()
    parser = argparse.ArgumentParser(
        description="校验 MangaWeave / Yealico 站点规则（离线，不联网）",
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    parser.add_argument("rule", help="规则 JSON 文件")
    parser.add_argument(
        "--page", action="append", default=[], metavar="ROLE=FILE",
        help="样本页，可重复。ROLE: list / latest / search / detail / gallery / category",
    )
    args = parser.parse_args()

    try:
        root = json.loads(Path(args.rule).read_text(encoding="utf-8-sig"))
    except FileNotFoundError:
        print(f"[错误] 找不到规则文件：{args.rule}")
        return 2
    except json.JSONDecodeError as exc:
        print(f"[错误] 规则不是合法 JSON：第 {exc.lineno} 行第 {exc.colno} 列，{exc.msg}")
        return 2
    except Exception as exc:
        print(f"[错误] 读取规则失败：{exc}")
        return 2

    print(f"规则：{args.rule}")
    print("=" * 72)
    rep = Report()
    site = check_structure(root, rep)
    if site is None:
        print(f"\n合计：{rep.errors} 个错误 / {rep.warns} 个警告")
        return 1

    pages = []
    for raw in args.page:
        if "=" not in raw:
            print(f"[错误] --page 需要 ROLE=FILE，收到：{raw}")
            return 2
        role, path = raw.split("=", 1)
        if not os.path.exists(path):
            print(f"[错误] 样本文件不存在：{path}")
            return 2
        pages.append((role, path))

    if pages:
        if BeautifulSoup is None:
            print("[警告] 未安装 beautifulsoup4，跳过选择器命中检查；安装：pip install beautifulsoup4")
        else:
            for role, path in pages:
                print(f"\n—— 样本 {role}: {path} ——")
                try:
                    soup = load_sample(path)
                except Exception as exc:
                    rep.error(role, f"样本读取失败：{exc}")
                    continue
                if soup is None:
                    rep.error(role, "无法解析该样本")
                elif role in ("list", "latest", "search"):
                    check_list(root, soup, rep, role)
                elif role == "detail":
                    check_detail(root, soup, rep)
                elif role == "gallery":
                    check_gallery(root, soup, rep)
                elif role == "category":
                    check_category(root, soup, rep)
                else:
                    rep.warn(role, "未知样本角色", "可用：list / latest / search / detail / gallery / category")
    else:
        rep.info("样本", "只做了结构校验；建议加 --page 验证选择器，例如 --page list=samples/list.html")

    print("\n" + "=" * 72)
    print(f"合计：{rep.errors} 个错误 / {rep.warns} 个警告")
    if rep.errors:
        print("结果：未通过。先按上面的 [错误] 逐项修复，再导入 App。")
        return 1
    print("结果：结构校验通过。仍建议在 App 里实际打开列表 / 详情 / 章节 / 阅读页各看一次。")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
