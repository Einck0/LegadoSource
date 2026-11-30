# LegadoSource · 阅读书源集合

本仓库按统一规范维护 Legado（阅读）书源：**一个书源一个 JSON 文件，所有独立源统一放在 `sources/` 目录，并统一使用只含一个书源对象的 JSON 数组格式**。独立源是唯一维护副本，GitHub Actions 自动生成批量导入文件，不手工维护重复规则。

## 当前书源

| 书源 | 类型 | 单独导入 | 状态 |
| --- | --- | --- | --- |
| kakuyomu | 小说（`bookSourceType: 0`） | [`sources/kakuyomu.json`](https://raw.githubusercontent.com/Einck0/LegadoSource/main/sources/kakuyomu.json) | 规则已规范化；尚未完成 Legado 客户端真机导入、登录和阅读验证 |

MangaHub 已从仓库移除：当前站点对命令行请求返回 HTTP 403，浏览器访问停留在 Cloudflare 安全验证页，无法稳定完成搜索、详情、目录和正文图片链路验证。后续如果站点恢复可用，应作为新源重新评估，不直接恢复旧规则。

## 批量导入

按照[官方网络导入说明](https://gedoor.github.io/docs/get-started-quickly/add-sources)，在 Legado 中进入「我的 → 书源管理 → 右上角 ⋮ → 网络导入」，粘贴下面的集合地址并确定，加载完成后勾选书源确认导入：

[`sources/all.json`](https://raw.githubusercontent.com/Einck0/LegadoSource/main/sources/all.json)

也可以复制原始地址：

```text
https://raw.githubusercontent.com/Einck0/LegadoSource/main/sources/all.json
```

批量文件包含当前仓库全部收录书源。维护时只需修改、添加或删除 `sources/` 下的独立源文件；变更合入 `main` 后，GitHub Actions 会自动校验并生成 `sources/all.json`，仅在集合内容变化时由机器人提交回 `main`。无需手动生成或提交集合，等待工作流成功后即可使用上述固定地址。

工作流也可在仓库的 Actions → Build source bundle → Run workflow 中选择 `main` 手动运行。仓库需允许 Actions 写入仓库内容，且 `main` 的分支保护或规则集需允许该机器人提交；若被策略拦截，工作流会失败，不会绕过规则或强制推送。生成期间如有其他提交抢先更新 `main`，普通推送会安全拒绝；等待后续自动运行或手动重跑即可。

## 单独导入

使用相同的「网络导入」入口，粘贴对应源的 raw 地址：

```text
https://raw.githubusercontent.com/Einck0/LegadoSource/main/sources/kakuyomu.json
```

单独导入适合只使用某一个网站，批量导入适合一次加入仓库内全部书源。

## 目录结构

```text
.
├── .github/workflows/
│   └── build-bundle.yml # 合入 main 后生成并提交集合
├── README.md
├── scripts/
│   └── build-bundle.py  # CI 调用的确定性生成器
├── tests/
│   └── test_build_bundle.py
└── sources/
    ├── all.json         # 自动生成的批量导入集合
    └── kakuyomu.json    # 独立书源，唯一维护副本
```

## 维护规范

- 每个独立源必须放在 `sources/` 下，使用只含一个书源对象的 JSON 数组
- `bookSourceName` 必须为非空字符串，`bookSourceUrl` 必须为 HTTP(S) URL，独立源之间不得重复 URL
- `sources/all.json` 是生成文件，源规则只在对应的独立 JSON 中维护；新增或删除源时同步更新上方索引
- CI 按独立文件名排序生成集合；结构校验失败时不会改写已有集合
- 书源规则依赖目标网站页面结构；JSON 结构校验和生成器测试不代表网站可用，也不等于 Legado 客户端导入或真实阅读验证
- Kakuyomu 登录通过官方页面和 CookieJar 完成；不要绕过付费、登录限制、验证码或风控，也不要批量下载或转载作品内容

如需开发生成器，可在仓库根目录本地复现 CI 检查（普通书源维护不需要执行）：

```bash
python3 -m unittest discover -s tests -v
python3 scripts/build-bundle.py
```
