# LegadoSource · 阅读书源集合

本仓库按统一规范维护 Legado（阅读）书源：**一个书源一个 JSON 文件，所有独立源统一放在 `sources/` 目录，并统一使用 JSON 数组格式**。批量导入文件由脚本从独立源生成，不手工维护重复规则。

## 当前书源

| 书源 | 类型 | 单独导入 | 状态 |
| --- | --- | --- | --- |
| kakuyomu | 小说（`bookSourceType: 0`） | [`sources/kakuyomu.json`](https://raw.githubusercontent.com/Einck0/LegadoSource/main/sources/kakuyomu.json) | 规则已规范化；尚未完成 Legado 客户端真机导入、登录和阅读验证 |

MangaHub 已从仓库移除：当前站点对命令行请求返回 HTTP 403，浏览器访问停留在 Cloudflare 安全验证页，无法稳定完成搜索、详情、目录和正文图片链路验证。后续如果站点恢复可用，应作为新源重新评估，不直接恢复旧规则。

## 批量导入

在 Legado 中导入下面的集合地址：

[`sources/all.json`](https://raw.githubusercontent.com/Einck0/LegadoSource/main/sources/all.json)

也可以复制原始地址：

```text
https://raw.githubusercontent.com/Einck0/LegadoSource/main/sources/all.json
```

批量文件包含当前仓库全部可用书源。新增或删除独立源后，在仓库根目录运行：

```bash
python3 scripts/build-bundle.py
```

然后提交更新后的 `sources/all.json`。

## 单独导入

在 Legado 中导入对应源的 raw 地址：

```text
https://raw.githubusercontent.com/Einck0/LegadoSource/main/sources/kakuyomu.json
```

单独导入适合只使用某一个网站，批量导入适合一次加入仓库内全部书源。

## 目录结构

```text
.
├── README.md
├── scripts/
│   └── build-bundle.py   # 从独立源生成批量导入文件
└── sources/
    ├── all.json          # 批量导入集合
    └── kakuyomu.json     # 独立书源，唯一维护副本
```

## 维护规范

- 每个独立源必须放在 `sources/` 下，并使用 JSON 数组，即使文件只包含一个书源
- `sources/all.json` 是生成文件，源规则只在对应的独立 JSON 中维护
- 新增源时同步运行 `python3 scripts/build-bundle.py`，检查 JSON 后再提交
- 书源规则依赖目标网站页面结构；网页样本核对不等于 Legado 客户端导入或真实阅读验证
- Kakuyomu 登录通过官方页面和 CookieJar 完成；不要绕过付费、登录限制、验证码或风控，也不要批量下载或转载作品内容
