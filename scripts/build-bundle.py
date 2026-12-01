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
CATALOG_URL = f"{RAW_ROOT}/subscription/catalog.json"
SUBSCRIPTION_URL = f"{RAW_ROOT}/subscription/source.json"
# Subscription rule revision, Unix milliseconds (2026-12-01T06:00:00Z).
# Advance only when revising the subscription rule, never on routine catalog builds.
SUBSCRIPTION_REVISION = 1796104800000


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


def build_subscription(sources: list[tuple[Path, dict]], bundle: str) -> tuple[list, dict]:
    """Keep complete, escaped article bodies in the catalog, not raw HTML pages."""
    items = []
    commit_times = []
    batch_url = f"{RAW_ROOT}/sources/all.json"
    for path, source in sources:
        relative = path.relative_to(ROOT).as_posix()
        raw_url = f"{RAW_ROOT}/{quote(relative, safe='/')}"
        history_url = f"{REPOSITORY}/commits/main/{quote(relative, safe='/')}"
        committed = subprocess.run(
            ["git", "--literal-pathspecs", "log", "-1", "--format=%cI", "--", relative],
            cwd=ROOT, check=True, capture_output=True, text=True, timeout=10,
        ).stdout.strip()
        if committed:
            commit_times.append(committed)
        updated = committed or "尚无提交记录"
        version = hashlib.sha256(
            json.dumps(source, ensure_ascii=False, sort_keys=True).encode("utf-8")
        ).hexdigest()[:12]
        name = escape(source["bookSourceName"])
        comment = escape(source.get("bookSourceComment") or "未提供书源简介。")
        group = escape(source.get("bookSourceGroup") or "未分组")
        declared = source.get("lastUpdateTime", 0)
        declared_text = f"{declared}（Unix 毫秒）" if declared else "未声明"
        html = (
            f"<h1>{name}</h1>"
            + import_link(raw_url, "单独导入此书源")
            + import_link(batch_url, "全部导入仓库书源")
            + f'<p>分组：{group}</p><p style="white-space:pre-wrap">{comment}</p>'
            + f"<p>文件最近提交：{escape(updated)}</p>"
            + f"<p>规则版本：{version}</p><p>源声明更新时间：{declared_text}</p>"
            + f"<p>书源标识：{escape(source['bookSourceUrl'])}</p>"
            + f'<p><a href="{escape(history_url, quote=True)}">查看文件更新记录</a></p>'
            + f"<p>网络导入原始地址（也可复制到书源管理）：</p><p>{escape(raw_url)}</p>"
            + "<p>点击导入只会打开确认界面；请自行勾选并确认。订阅刷新不会自动覆盖已导入规则。"
            + "规则结构校验不代表网站可用；尚未完成 Legado 真机验收。</p>"
        )
        items.append({
            "title": source["bookSourceName"],
            "link": raw_url,
            "updated": updated,
            # AnalyzeRule.getString unescapes HTML4 once before WebView rendering.
            "description": escape(html, quote=False),
        })
    bundle_version = hashlib.sha256(bundle.encode("utf-8")).hexdigest()[:12]
    update = (
        "<h1>更新本订阅规则 · LegadoSource</h1>"
        + import_link(SUBSCRIPTION_URL, "更新本订阅规则", "rssSource")
        + "<p>此入口更新 LegadoSource 订阅规则本身。打开后确认「LegadoSource · 书源目录」的选择并导入；"
        + "旧规则会被识别为更新，相同版本可能需要手动勾选。取消不会更新。</p>"
        + "<p>稳定订阅标识不变，已保存的翻译配置沿用原标识；无需删除订阅或收藏。</p>"
        + "<p>重新导入规则不等于重新请求目录或替换已显示的正文。请从目录中的独立「更新本订阅规则」条目进入；"
        + "旧「全部导入」正文可能仍保存在本地或收藏中。</p>"
        + f"<p>订阅规则原始地址：</p><p>{escape(SUBSCRIPTION_URL)}</p>"
        + "<p>本操作始终获取上述地址的最新规则；目录刷新和书源导入仍需分别执行。</p>"
    )
    overview = (
        "<h1>LegadoSource · 全部导入</h1>"
        + f"<p>当前收录 {len(sources)} 个书源。列表按独立文件名排序。</p>"
        + import_link(batch_url, "全部导入仓库书源")
        + f"<p>集合版本：{bundle_version}</p>"
        + f"<p>网络导入原始地址：</p><p>{batch_url}</p>"
        + "<p>返回列表可逐个查看简介、文件最近提交和规则版本，并单独导入。"
        + "新增、修改、删除书源后由 CI 自动同步；在阅读中刷新本订阅即可获取新列表。"
        + "删除条目不会删除你已导入的书源；刷新不会后台覆盖规则，导入仍需手动确认。</p>"
        + f'<p><a href="{REPOSITORY}/commits/main/sources">查看仓库书源更新记录</a></p>'
    )
    items.insert(0, {
        "title": "全部导入 · LegadoSource",
        "link": batch_url,
        "updated": max(commit_times, key=datetime.fromisoformat, default="尚无书源提交记录"),
        "description": escape(overview, quote=False),
    })
    items.insert(0, {
        "title": "更新本订阅规则 · LegadoSource",
        # Independent article key avoids the old overview's saved/starred body.
        "link": SUBSCRIPTION_URL,
        "updated": datetime.fromtimestamp(SUBSCRIPTION_REVISION / 1000, timezone.utc).isoformat(),
        "description": escape(update, quote=False),
    })
    rule = {
        "sourceUrl": CATALOG_URL,
        "lastUpdateTime": SUBSCRIPTION_REVISION,
        "sourceName": "LegadoSource · 书源目录",
        "sourceGroup": "书源仓库",
        "sourceComment": "目录首条可更新本订阅规则（需勾选确认），也可手动导入书源；登录/配置可填写共享的 url、apiKey、model、maxChars，用于指定书源中文翻译。正文会发送到自填接口，可能产生 API 费用；仅导入可信规则。配置不是网站账号，不会后台覆盖已导入规则。详见仓库 docs/translation.md。",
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
        "variableComment": "四项配置在本订阅登录中填写，不在变量里存 Key。详见仓库 docs/translation.md。",
        "singleUrl": False,
        "articleStyle": 0,
        "ruleArticles": "$.items[*]",
        "ruleTitle": "$.title",
        "rulePubDate": "$.updated",
        "ruleDescription": "$.description",
        "ruleLink": "$.link",
        # A non-empty rule enables clearOld on refresh; empty next ends pagination.
        "ruleNextPage": "$.next",
        "enableJs": False,
        "loadWithBaseUrl": True,
    }
    return [rule], {"items": items, "next": ""}


def main() -> None:
    """Generate all artifacts from the same validated, deterministically ordered set."""
    sources = read_sources()
    bundle = json.dumps([source for _, source in sources], ensure_ascii=False, indent=2) + "\n"
    rule, catalog = build_subscription(sources, bundle)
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
