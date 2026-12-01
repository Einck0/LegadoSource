# 阅读订阅 v2 实现与验收边界

## 当前发布合同

唯一书源输入为 `sources/*.json`（不含生成的 `all.json`）。`scripts/build-bundle.py` 从它们生成批量书源、订阅规则和当前目录；不手工维护第二份书源清单。

| 职责 | 当前值 |
|---|---|
| 批量书源 | `sources/all.json`，合法书源数组，空仓库时为 `[]` |
| 订阅规则导入 | `https://raw.githubusercontent.com/Einck0/LegadoSource/main/subscription/source.json?revision=1796108400000` |
| 实际目录请求 | `https://raw.githubusercontent.com/Einck0/LegadoSource/main/subscription/catalog-v2.json` |
| 固定目录分区 | `当前目录 v2` |
| 订阅主键、article origin、配置 namespace | `https://raw.githubusercontent.com/Einck0/LegadoSource/main/subscription/catalog.json`；只作身份，不作当前 HTTP 资源 |
| 当前文章键 | `catalog-v2.json#<业务id>-<展示内容摘要>` 的绝对 URL |

目录只有 `{"contractVersion":2,"entries":[...],"next":""}` 一套 schema。`ruleArticles` 先严格检查版本为数字 2 且 `entries` 是数组，不符抛「订阅目录协议不匹配」，再解析 `$.entries[*]`；不读取旧 `items`、不回退、不把错误响应当成功空列表。

首条「LegadoSource · 当前版本」是控制台，同页提供「更新本订阅规则」与「全部导入仓库书源」，并显示协议、规则修订、集合版本及书源数。后续按 canonical 文件名排列，每源一条，提供简介、分组、文件最近提交、规则版本、单独和全部导入。空仓库也保留控制台。

**已撤销旧版兼容设计**：旧 `catalog.json` 数据文件退出当前发布树，生成器不再双写；旧选择器、旧「全部导入」overview、`sources/all.json` / `source.json` / 独立源 URL 作为文章键的设计均已撤掉。旧规则不再受支持，不提供旧入口别名或迁移正文。Git 历史以及用户本地旧文章、收藏不会被删除。

保留 `sourceUrl` 字符串不是保旧行为：原生 `RssSource.getKey()` 返回它，AES 登录存储和 Kakuyomu 的配置读取依赖同一 namespace；按该键确认导入也只替换一条订阅。[1][11][13][14] 这里将安全身份与网络地址、列表分区、展示身份分开，不搬移凭据、不导出 API Key。登录表单、登录脚本及 canonical Kakuyomu/Wenku8 规则没有因这次订阅修复改变。

## 已核对的真实消费者

源码基线是官方历史提交 `da17bb2bed44f30b12a524c2457e32a20b16fa41`，不是用户 APK 版本或官方当前最新版。固定版本组件可证明其机制，不能推定所有版本和 Android 行为一致。

1. **地址与分区。** 原样 `RssSource.sortUrls()` 解析静态 `名字::URL`。规则显式设置 `sortUrl=当前目录 v2::<绝对catalog-v2.json地址>`、`singleUrl=false`，实际请求不依赖 `sourceUrl` fallback。[18] `RssParserByRule` 把 origin 设为 `sourceUrl`、sort 设为分类名；`flowByOriginSort` 按 origin+sort 查询。旧规则产生的空 sort 文章即使尚未删除，在当前分区首次请求前或请求失败时也不进入列表。[2][8] 分区名属于存储合同，不是可以随构建修改的普通标题。
2. **协议与清旧。** 原样 `AnalyzeRule` / Rhino 执行 guard，JSONPath 读取 entries；`ruleNextPage="$.next"` 保持非空，使原生首页 REPLACE 后按同 origin+sort 清理过期文章。数据 `next=""` 停止分页。不能把规则删空，否则源删除后本地条目可能不清理。[2][3][7][8]
3. **文章与收藏。** 原生文章键为 origin+link；详情读取优先同键 `RssStar`，其次文章表。[4][16] 因此不仅要绕开历史旧键，也要让以后 v2 正文变化产生新键。生成器以协议版本、业务 id/kind、标题、updated、最终安全 HTML（不含 link 自身）的确定性 SHA-256 前 24 位作展示摘要。无变化键不变；简介、规则版本、集合、控制台修订或提交时间变化时对应键变化。它是文章身份，不是导入/执行校验门槛。导入 URL 独立置于正文。
4. **HTML 与详情。** `AnalyzeRule.getString` 会做一次 HTML4 unescape。动态文本/属性先转义，完整 HTML 再转义一层存入 description；原生非空 description 经 `loadDataWithBaseURL(...,"text/html",...)` 显示，不直接加载 raw HTML。[3][4][5] 页面 JS 仍关闭；规则引擎 guard 的 JS 是另一层。
5. **正确导入分派。** `ReadRssActivity` 拦截 `legado` scheme；`OnLineImportActivity` 从 `src` 读出完整目标，按 `/rssSource` 或 `/bookSource` 分派。[5][6] 控制台自更新使用前者，指向带 revision 查询的订阅规则；全部/单源使用后者，指向对应书源数组，不能混用。完整 URL 先百分号编码再放入 HTML。
6. **规则导入与配置。** 固定版 `ImportRssSourceViewModel` 直接用 OkHttp 请求规则 URL，query 保留；按 sourceUrl 和 lastUpdateTime 比较默认选择，只有确认的勾选项进入保存，同键 REPLACE，不删除登录配置。[11][12][13][15] 新修订 `1796108400000`（2026-12-01 07:00 UTC）大于上一修订 `1796104800000`；仅规则改变时推进，书源变动不改变订阅规则。相等版本不默认选中，可手动勾选。revision URL 读取 main 最新文件，不 pin 历史版本，也不保证所有中间缓存失效。

## 已知故障机制与尚未证明的用户根因

用户报告重新导入后仍显示「LegadoSource · 全部导入」、集合版本 `37a2357bb8ba`，并明确拒绝旧版兼容。之前要求旧规则读取新目录、保留 overview 和旧键的实现/测试确实存在，现已撤销；这不等于证明它是用户端旧内容的唯一原因。

- 旧版 `088f586` 收藏与 `09da884` 同键新文章已在原生组件/SQLite 中复现「新文章已写入仍选择旧收藏」。正文非空时详情刷新只 reload，不等于抓新目录。[4][5]
- 仅导入规则不请求目录、不改写文章；已经打开的 `RssSortActivity` 持有规则实例，线上导入不等于该页面重新初始化。[17]
- v2 固定 sort 切断旧空分区列表混入，内容敏感 link 切断同键旧快照遮蔽；不清用户库、不删除收藏。直接打开旧收藏仍可能显示当时快照，这是保存的数据，不代表当前列表内容。
- 用户手机实际安装版本、HTTP 响应、本地保存的规则、打开的页面及收藏状态仍未观测。不能断言是缓存、收藏、没勾选或打开错页；也不能把公网文件存在或本地验证当成手机已恢复。不将重复刷新/导入当作已证修复方案。

## 验证结果与分层边界

### 仓库离线回归

从项目根目录运行：

```bash
PYTHONDONTWRITEBYTECODE=1 python3.12 -m unittest discover -s tests -v
PYTHONDONTWRITEBYTECODE=1 python3.12 scripts/build-bundle.py
git diff --check
```

Python 标准库、Git、Node 参与检查：新增/修改/删除/零源、HTML 安全、导入类型和完整目标、严格协议 guard（含字符串版本拒绝）、规则修订稳定及文章键内容敏感、生成幂等、错误输入保留原产物。CI 的隔离 Git fixture 实际验证首次新增 `catalog-v2.json` 与删除旧 tracked `catalog.json` 同时暂存，重复生成不提交/推送；只拦截外部 push。main-only、普通非 force push、无 PR 写 token 边界不变。

### 最终 v2 的固定原生组件重放

`tmp/subscription-current-20261201/native/` 提供可重放脚本、源码来源、原始命令、日志及结果；`README.md` 说明发布后字节输入接口。重放使用实际生成器隔离地产生变更/删除/零源夹具，不手改摘要冒充新键。

- 原样 `sortUrls`、两个 `NetworkUtils.getAbsoluteURL` overload、`RssParserByRule`、`AnalyzeRule`、JSONPath/Rhino：当前规则得到固定新路径/分区，严格拒绝旧/错协议；解析后 origin、sort、fragment 与正文正确。
- 9 次实际 OkHttp 回环请求：新目录完整 path、订阅规则 revision query、503。HTML 经真实 parser unescape 后用 Jsoup 读取并校验两种导入类型和解码目标。
- 15 个真实 SQLite 状态场景及 12 次原样摘取的 Star-first 选择：旧行有/无收藏、只导规则未请求、503/错误协议、成功、前 v2 收藏后的展示变化、源删除和零源；旧空 sort 行/收藏保留但不成为当前分区候选。同键收藏优先仍作为负对照复现。
- 原样摘取导入比较与保存方法：旧/相等/更新 revision 默认选择，取消零写、确认一次替换；同 namespace 原生 AES 合成配置导入前后可读且不进入导出。

**适配边界必须保留：** 传输执行纯静态 URL 规范化加真实 OkHttp，不是完整 Android `AnalyzeUrl`；SQLite 按原生 DAO 查询及 REPLACE/clearOld 顺序执行，不是 Room；保存、缓存和宿主 API 是隔离适配；取消是未调用确认写入，不是点击 Android 对话框。真实 parser、原生 entities/AES 与原样摘取的方法不是 Android Activity/WebView/用户 APK 验收。早期夹具 Git cwd 和回环 path 断言错误保留了失败日志，修正后决定性路径已重跑通过。

## 发布与实际客户端边界

仓库改动、自测、独审、main 发布、同 SHA CI、公网响应和手机观察分别记证据。发布后须核对带 revision 的规则请求、新目录、书源文件字节，并重放所取公网字节；旧文件从 Git 树退役不保证每个 CDN 节点立即停止返回历史缓存，当前入口不会请求它。

最终手机观察仍应确认当前规则已加载、首条是「LegadoSource · 当前版本」、正文协议为 2 且修订符合本次发布，并能进入正确的订阅/书源原生确认流。内部存储分区是「当前目录 v2」；固定客户端只有一个分类时隐藏分类标签，不要求手机必须显示这个标签。没有实际消费观察，不能宣布用户故障已关闭；缺口是设备消费边界，不是要求删除 App 数据或再造测试平台。

## 指定源与正文刷新

Kakuyomu 与 Wenku8 的 canonical 规则及集合字节未因本次 v2 改动变化。Wenku8 读中文原文，不读取翻译参数；证据见 [Wenku8 说明](wenku8.md)。翻译配置与站点登录分开，API Key 不作为站点凭据；详见 [中文翻译说明](translation.md)。

刷新订阅只更新目录，不替换已导入书源或清除书籍正文缓存。翻译启停或参数改变后，读取新正文可能再次调用 API 并计费；固定版 `ReadBookViewModel.refreshContentDur` 删除本章缓存再加载，大范围刷新影响更多章节。实际菜单和当前安装包仍须核对。

## 源码索引（固定历史 SHA）

以下路径均相对于 [da17bb2bed44f30b12a524c2457e32a20b16fa41](https://github.com/gedoor/legado/tree/da17bb2bed44f30b12a524c2457e32a20b16fa41) 的 `app/src/main/java/io/legado/app/`：

1. `data/entities/RssSource.kt`
2. `model/rss/RssParserByRule.kt`
3. `model/analyzeRule/AnalyzeRule.kt`
4. `ui/rss/read/ReadRssViewModel.kt`
5. `ui/rss/read/ReadRssActivity.kt`
6. `ui/association/OnLineImportActivity.kt`
7. `ui/rss/article/RssArticlesViewModel.kt`
8. `data/dao/RssArticleDao.kt`
9. [官方当前默认分支公告](https://github.com/gedoor/legado)
10. [固定提交元数据](https://api.github.com/repos/gedoor/legado/commits/da17bb2bed44f30b12a524c2457e32a20b16fa41)
11. `ui/association/ImportRssSourceViewModel.kt`
12. `ui/association/ImportRssSourceDialog.kt`
13. `data/dao/RssSourceDao.kt`
14. `data/entities/BaseSource.kt`
15. `help/source/SourceHelp.kt`
16. `data/dao/RssStarDao.kt`
17. `ui/rss/article/RssSortActivity.kt`
18. `help/source/RssSourceExtensions.kt`
