#!/usr/bin/env python3
"""Build the batch import and Legado subscription from canonical source files."""

import hashlib
from datetime import datetime, timezone
from html import escape
import json
from pathlib import Path
import subprocess
from urllib.parse import quote, urlsplit


ROOT = Path(__file__).resolve().parents[1]
SOURCES_DIR = ROOT / "sources"
BUNDLE_PATH = SOURCES_DIR / "all.json"
SUBSCRIPTION_DIR = ROOT / "subscription"
RAW_ROOT = "https://raw.githubusercontent.com/Einck0/LegadoSource/main"
REPOSITORY = "https://github.com/Einck0/LegadoSource"
# Legado also uses this URL to identify the subscription and its saved settings.
CATALOG_URL = f"{RAW_ROOT}/subscription/catalog.json"
SUBSCRIPTION_URL = f"{RAW_ROOT}/subscription/source.json"


def read_sources() -> list[tuple[Path, dict]]:
    """Validate all inputs before any generated file is replaced."""
    sources = []
    seen_urls = set()
    for path in sorted(SOURCES_DIR.glob("*.json")):
        if path.name == BUNDLE_PATH.name:
            continue
        value = json.loads(path.read_text(encoding="utf-8"))
        if not isinstance(value, list):
            raise ValueError(f"{path} must contain a JSON array")
        if len(value) != 1 or not isinstance(value[0], dict):
            raise ValueError(f"{path} must contain exactly one source object")
        source = value[0]
        name = source.get("bookSourceName")
        if not isinstance(name, str) or not name.strip():
            raise ValueError(f"{path}: bookSourceName must be a non-empty string")
        url = source.get("bookSourceUrl")
        if not isinstance(url, str) or not url or any(c.isspace() for c in url):
            raise ValueError(f"{path}: bookSourceUrl must be an HTTP(S) URL")
        parsed_url = urlsplit(url)
        if parsed_url.scheme not in ("http", "https") or not parsed_url.hostname:
            raise ValueError(f"{path}: bookSourceUrl must be an HTTP(S) URL")
        if url in seen_urls:
            raise ValueError(f"{path}: duplicate bookSourceUrl: {url}")
        for field in ("bookSourceComment", "bookSourceGroup"):
            if field in source and not isinstance(source[field], str):
                raise ValueError(f"{path}: {field} must be a string")
        if "lastUpdateTime" in source:
            timestamp = source["lastUpdateTime"]
            if type(timestamp) is not int or timestamp < 0:
                raise ValueError(f"{path}: lastUpdateTime must be a non-negative integer")
        seen_urls.add(url)
        sources.append((path, source))
    return sources


def import_link(raw_url: str, label: str, source_type: str = "bookSource") -> str:
    """Encode the URL as one src parameter, then escape the HTML attribute."""
    url = f"legado://import/{source_type}?src=" + quote(raw_url, safe="")
    return f'<p><a href="{escape(url, quote=True)}">{escape(label)}</a></p>'


def catalog_entry(business_id: str, kind: str, title: str, updated: str, html: str) -> dict:
    """A saved/starred body must not shadow a later presentation of this entry."""
    entry = {
        "id": business_id, "kind": kind, "title": title, "updated": updated,
        # AnalyzeRule.getString unescapes HTML4 once before WebView rendering.
        "description": escape(html, quote=False),
    }
    presentation = json.dumps(entry, ensure_ascii=False, sort_keys=True)
    digest = hashlib.sha256(presentation.encode("utf-8")).hexdigest()[:24]
    entry["link"] = f"{CATALOG_URL}#{business_id}-{digest}"
    return entry


def build_subscription(sources: list[tuple[Path, dict]]) -> tuple[list, dict]:
    """Keep complete, escaped article bodies in the catalog, not raw HTML pages."""
    # Legado compares this native timestamp when offering to update an installed rule.
    rule_commit = subprocess.run(
        ["git", "log", "-1", "--format=%ct", "--", "scripts/build-bundle.py"],
        cwd=ROOT, check=True, capture_output=True, text=True, timeout=10,
    ).stdout.strip()
    rule_time = int(rule_commit) * 1000
    entries = []
    batch_url = f"{RAW_ROOT}/sources/all.json"
    for path, source in sources:
        relative = path.relative_to(ROOT).as_posix()
        raw_url = f"{RAW_ROOT}/{quote(relative, safe='/')}"
        history_url = f"{REPOSITORY}/commits/main/{quote(relative, safe='/')}"
        committed = subprocess.run(
            ["git", "--literal-pathspecs", "log", "-1", "--format=%cI", "--", relative],
            cwd=ROOT, check=True, capture_output=True, text=True, timeout=10,
        ).stdout.strip()
        updated = committed or "尚无提交记录"
        name = escape(source["bookSourceName"])
        comment = escape(source.get("bookSourceComment") or "未提供书源简介。")
        group = escape(source.get("bookSourceGroup") or "未分组")
        html = (
            f"<h1>{name}</h1>"
            + f'<p>分组：{group}</p><p style="white-space:pre-wrap">{comment}</p>'
            + import_link(raw_url, "单独导入此书源")
            + import_link(batch_url, "全部导入仓库书源")
            + "<p>点击导入后，请在阅读的确认界面勾选书源并确认；取消不会更新。"
            + "刷新订阅只获取目录，不会自动添加、更新或删除已导入的书源。</p>"
            + "<h2>更新信息</h2>"
            + f"<p>文件最近提交：{escape(updated)}</p>"
            + f'<p><a href="{escape(history_url, quote=True)}">查看书源更新记录</a></p>'
            + "<h2>手动导入</h2>"
            + "<p>也可复制下面的地址，在「我的 → 书源管理 → 网络导入」中添加：</p>"
            + f"<p>{escape(raw_url)}</p>"
        )
        entries.append(catalog_entry(
            "source-" + quote(path.stem, safe=""), "source", source["bookSourceName"], updated, html,
        ))
    console = (
        "<h1>LegadoSource · 使用与更新</h1>"
        + f"<p>当前收录 {len(sources)} 个书源。返回列表可查看各书源简介，选择适合自己的阅读来源。</p>"
        + "<h2>添加或更新书源</h2>"
        + import_link(batch_url, "全部导入仓库书源")
        + "<p>只想添加一个？返回列表，打开书源详情，点击「单独导入此书源」。</p>"
        + "<p>点击导入后，请在阅读的确认界面勾选所需书源并确认；取消不会更新。</p>"
        + "<h2>刷新与更新订阅</h2>"
        + "<p>刷新订阅只获取最新目录，不会自动添加、更新或删除已导入的书源。</p>"
        + import_link(SUBSCRIPTION_URL, "更新本订阅规则", "rssSource")
        + "<p>此按钮只更新本订阅，不会替换书源或改动已保存的翻译配置。"
        + "请在订阅导入界面勾选「LegadoSource · 书源目录」并确认；取消不会更新。"
        + "若未默认选中，请手动勾选。更新后请返回订阅列表，重新打开本订阅并刷新目录。</p>"
        + "<h2>中文翻译</h2>"
        + "<p>Kakuyomu 默认翻译为中文，使用前请在本订阅菜单的「登录」中填写翻译接口；"
        + "正文会发送至你填写的接口，可能产生 API 费用。翻译配置不是站点账号。"
        + "Wenku8 直接阅读中文原文，无需翻译接口。</p>"
        + f'<p><a href="{REPOSITORY}/blob/main/docs/translation.md">查看翻译设置与费用说明</a></p>'
        + "<h2>手动导入地址</h2>"
        + f"<p>订阅源管理 → 网络导入：</p><p>{escape(SUBSCRIPTION_URL)}</p>"
        + f"<p>书源管理 → 网络导入（全部书源）：</p><p>{batch_url}</p>"
        + "<h2>更新信息</h2>"
        + f'<p><a href="{REPOSITORY}/commits/main/sources">查看仓库书源更新记录</a></p>'
    )
    entries.insert(0, catalog_entry(
        "control", "control", "LegadoSource · 使用与更新",
        datetime.fromtimestamp(rule_time / 1000, timezone.utc).isoformat(), console,
    ))
    rule = {
        "sourceUrl": CATALOG_URL,
        "lastUpdateTime": rule_time,
        "sourceName": "LegadoSource · 书源目录",
        "sourceGroup": "书源仓库",
        "sourceComment": "浏览本仓库的书源，查看简介并按需导入。首条「使用与更新」提供全部导入和订阅规则更新入口，各书源详情可单独导入。刷新订阅只获取目录；添加或更新书源仍需勾选确认，不会后台覆盖或删除。Kakuyomu 默认翻译为中文，请在本订阅菜单的「登录」中填写翻译接口；正文会发送至该接口，可能产生 API 费用。Wenku8 直接阅读中文原文。翻译配置不是站点账号；请仅导入可信规则。",
        "enabled": True,
        "enabledCookieJar": False,
        "loginUi": json.dumps([
            {"name": "url", "type": "text"},
            {"name": "apiKey", "type": "password"},
            {"name": "model", "type": "text"},
            {"name": "maxChars", "type": "text"},
            {"name": "清除已保存的翻译配置（关闭窗口后重新打开）", "type": "button",
             "action": "source.removeLoginInfo();"},
        ], ensure_ascii=False),
        # SourceLoginDialog encrypts the four fields BEFORE calling login().
        # No network call, plaintext cache, LoginHeader or exportable source field.
        "loginUrl": (
            "@js:function login() {"
            "var info = source.getLoginInfoMap();"
            "function value(name) { var v = info === null ? null : info.get(name);"
            "return v === null ? '' : String(v).trim(); }"
            "var url = value('url'), key = value('apiKey'), model = value('model'),"
            "maximum = value('maxChars') || '2000';"
            "if (!url && !key && !model && !value('maxChars')) { source.removeLoginInfo(); return; }"
            "if (!url || !key || !model) throw new Error('请填写 url、apiKey、model；不是站点账号');"
            "if (/[\\r\\n]/.test(key) || /[\\r\\n]/.test(model)) throw new Error('Key 或 Model 含有非法换行');"
            "if (!/^\\d+$/.test(maximum) || Number(maximum) < 128 || Number(maximum) > 20000)"
            "throw new Error('maxChars 必须为 128 到 20000 的整数，留空默认 2000');"
            "var uri; try { uri = new Packages.java.net.URI(url); }"
            "catch (ignored) { throw new Error('url 格式无效'); }"
            "if (String(uri.getScheme()) !== 'https' || uri.getHost() === null ||"
            "uri.getUserInfo() !== null || uri.getQuery() !== null || uri.getFragment() !== null)"
            "throw new Error('url 必须是无账号、查询参数和片段的完整 HTTPS Chat Completions 地址');"
            "}"
        ),
        "variableComment": "翻译设置请在本订阅菜单的「登录」中填写，不要在订阅变量里保存密钥。url 为完整 HTTPS Chat Completions 地址，apiKey 为接口密钥，model 为模型名称，maxChars 为每次请求的字符上限（留空为 2000）。这些设置不是站点账号。正文会发送至该接口，可能产生 API 费用；请确认有权向第三方发送作品内容。完整说明见仓库 docs/translation.md。",
        "singleUrl": False,
        "articleStyle": 0,
        "sortUrl": f"书源目录::{CATALOG_URL}",
        "ruleArticles": (
            "<js>var d=JSON.parse(result);"
            "if(!d || !Array.isArray(d.entries)) "
            "throw new Error('订阅目录缺少条目列表');result;</js>$.entries[*]"
        ),
        "ruleTitle": "$.title",
        "rulePubDate": "$.updated",
        "ruleDescription": "$.description",
        "ruleLink": "$.link",
        # A non-empty rule enables clearOld on refresh; empty next ends pagination.
        "ruleNextPage": "$.next",
        "enableJs": False,
        "loadWithBaseUrl": True,
    }
    return [rule], {"entries": entries, "next": ""}


def main() -> None:
    """Generate all artifacts from the same validated, deterministically ordered set."""
    sources = read_sources()
    bundle = json.dumps([source for _, source in sources], ensure_ascii=False, indent=2) + "\n"
    rule, catalog = build_subscription(sources)
    outputs = {
        BUNDLE_PATH: bundle,
        SUBSCRIPTION_DIR / "source.json": json.dumps(rule, ensure_ascii=False, indent=2) + "\n",
        SUBSCRIPTION_DIR / "catalog.json": json.dumps(catalog, ensure_ascii=False, indent=2) + "\n",
    }
    SUBSCRIPTION_DIR.mkdir(exist_ok=True)
    for path, content in outputs.items():
        path.write_text(content, encoding="utf-8")


if __name__ == "__main__":
    main()
