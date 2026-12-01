# 阅读订阅实现与验收边界

## 发布形态

仅使用仓库 raw 发布 JSON，不新增 Pages 或服务：

- `sources/*.json`（不含 `all.json`）是唯一书源输入。
- `sources/all.json` 是书源批量导入数组。
- `subscription/source.json` 是阅读 `RssSource` 订阅规则数组。
- `subscription/catalog.json` 是目录快照；每条 `description` 携带完整详情正文。首条「更新本订阅规则」使用独立文章键 `subscription/source.json`；第二条「全部导入」保留 `sources/all.json` 原键。无需单独下载 raw HTML 正文页。

源简介直接取 `bookSourceComment`，分组取 `bookSourceGroup`，更新时间取文件最近一次 Git 提交；当前规则版本取源对象摘要。修改源规则会同步改变目录详情中的版本，不要求维护另一份条目清单。

## 已核对的官方消费链

核对版本：官方仓库历史提交 `da17bb2bed44f30b12a524c2457e32a20b16fa41`（2026-04-27），通过 `api.github.com/repos/gedoor/legado/commits/<SHA>` 和官方 raw 固定 SHA 地址实际取回。[10] 调查时官方默认分支已仅剩公告，不能把该历史版本说成当前最新版，也不能保证所有分支/旧版行为一致。[9]

1. **规则模型**：`RssSource.kt` 第 15–92 行定义 `sourceUrl`、`singleUrl`、`ruleArticles`、`ruleDescription`、`ruleLink`、`enableJs`、`loadWithBaseUrl` 等字段；生成的是可导入的 JSON 数组，不是把书源数组伪装成订阅规则。[1]
2. **目录解析**：`RssParserByRule.kt` 第 39–88、104–125 行用 `AnalyzeRule` 解析列表、标题、日期、描述和链接；生成器使用 `$.items[*]`、`$.title`、`$.updated`、`$.description`、`$.link`，每条链接是稳定的 raw 文件 URL。[2]
3. **JSONPath 和转义**：`AnalyzeRule.kt` 第 293–315 行将 JSONPath 规则交给 JSONPath 解析，并在 `getString` 返回前做一次 HTML4 unescape。因此详情先将所有动态内容做 HTML 文本/属性转义，再把**整段 HTML 再转义一层**存入 `description`，抵消规则引擎的那次 unescape；不能只转义动态内容一次，否则名称或简介中的标签可能重新变成活动 HTML。[3]
4. **正文加载绕开 raw HTML MIME 差异**：`ReadRssViewModel.kt` 第 55–65 行优先使用非空 `description` 作为正文；`ReadRssActivity.kt` 第 288–301 行把正文交给 `loadDataWithBaseURL(..., "text/html", ...)`。因此使用目录中内嵌正文，不走直接 `loadUrl(raw.html)`；GitHub raw 的 `text/plain` / `nosniff` 不决定正文是否被当 HTML 展示。本订阅不开启页面 JS，不依赖脚本注入。[4][5]
5. **点击导入协议**：`ReadRssActivity.kt` 第 500–509 行拦截 `legado`/`yuedu` scheme 并启动 `OnLineImportActivity`；后者第 51–64 行读取 `src` 查询参数，按路径 `/bookSource` 或 `/rssSource` 打开对应导入确认界面。单独及全部书源入口使用 `legado://import/bookSource?src=<百分号编码后的完整raw地址>`，分别指向独立源数组和 `sources/all.json`；「更新本订阅规则」使用 `legado://import/rssSource?src=<编码后的subscription/source.json地址>`，目标是只含本仓库订阅的 `RssSource` 数组。两种入口沿用相同的 URL 编码和 HTML 转义，不依赖网页 JavaScript。[5][6]
6. **新增/修改/删除同步**：`RssArticlesViewModel.kt` 第 34–49 行刷新时按链接 REPLACE 插入，并且**只有 `ruleNextPage` 非空才清理旧条目**；`RssArticleDao.kt` 第 22–29 行确认替换和清理语义。故规则保留 `ruleNextPage: "$.next"`，目录明确给出 `next: ""`：开启快照清理，但实际没有下一页请求。不能随意删掉这个规则，否则仓库删除源后，阅读本地可能继续显示旧条目。客户端可能短暂显示加载更多，下一页为空时立即结束，不再发请求。[7][8]

## 从现有订阅更新规则

1. 从仓库订阅的**目录列表**打开独立首条「更新本订阅规则 · LegadoSource」，再点击正文的同名链接。旧版规则的目录字段不变，成功取得新目录后即可解析该条目；无需先更新规则才能发现入口。即使仓库没有书源，此入口仍存在。
2. 阅读打开订阅源导入框后，确认 **LegadoSource · 书源目录** 被选中并导入。核对版本按 `lastUpdateTime` 决定默认勾选；本规则声明确定性的 Unix 毫秒修订时间 `1796104800000`（2026-12-01 06:00 UTC），新于旧版的 `0`。相等版本不会默认选中，可手动勾选；取消不写入。该时间只随订阅规则修订递增，不随生成时间或书源内容变化。首次使用仍从订阅源管理网络导入 `subscription/source.json`。
3. 这是用户确认后的订阅规则替换；不会自动请求目录、改写书源或替换正文缓存。更新动作的文章键及目标始终是稳定的 `subscription/source.json`，因此收藏该操作也仍指向最新规则地址。旧汇总文章和收藏无需删除；它们的书源导入入口仍有效。

**撤回此前“重新导入即可解决”的确定说法。** 用户实际仍看到 `37a2357bb8ba` 的旧汇总正文，旧发布检查只证明服务器文件已更新，不证明手机收到新目录或选用了新正文。不要把这一反馈归因为用户没刷新或没勾选。目录首条标题／脱敏截图可先区分“未取得新目录”与“新目录后仍读旧正文”；必要时再查实际阅读版本。不能要求先清数据再使用。

固定版 `ImportRssSourceViewModel` 下载并解码目标数组，按 `sourceUrl` 对比，确认时仅将勾选项交给 `SourceHelp.insertRssSource`，再由 `RssSourceDao.insert` 的 `REPLACE` 保存；不删除登录配置缓存。[11][12][13][15] 更新前后 `sourceUrl` 逐字保持为 `https://raw.githubusercontent.com/Einck0/LegadoSource/main/subscription/catalog.json`，`RssSource.getKey()` 返回这个标识，`BaseSource` 的加密登录配置使用独立的 `userInfo_${getKey()}` 命名空间。[1][14] 因此同键导入继续读取已保存的四项翻译配置，无需先删除原订阅或重新填写 Key；导出的 JSON 只含表单定义，没有输入值。

### 旧正文的可复现机制与证据边界

- **导入与请求不同层**：固定版确认导入只保存规则，不由此保证已打开页面重新请求。`RssSortActivity` 持有的 `rssSource` 在创建页面和编辑源返回成功时初始化；在线导入不是该编辑返回路径。[17] 未请求或请求失败时，旧文章仍可显示。
- **文章与收藏不同层**：文章主键是 `origin + link`。目录首页 REPLACE 更新文章表，分页 append 为 IGNORE；`ReadRssViewModel.initData` 却先读同键收藏，找不到再读文章表。[4][7][8][16] 因此即使从新列表点入，旧收藏仍可能提供旧正文。非空 description 直接显示，正文页刷新仅 finish/reload，不等于重新抓目录。[4][5]
- **修复对应关系**：仅在旧 `sources/all.json` 正文加按钮不足以避开上述收藏优先链。独立更新条目使用不同文章键，既保留旧汇总及收藏，又使新操作可达。修订时间解决旧／新规则的默认选择识别，不解决网络未取得目录的问题。

使用真实 Git `088f586` 旧目录（汇总正文 `37a2357bb8ba`）、`09da884` 同键新目录（`846b76a167be`）与本次产物，在固定版组件及隔离 SQLite 中执行了以下检查：

| 检查 | 实际结果与执行边界 |
|---|---|
| 真实 HTTP → 真实规则解析 | OkHttp 从受控回环服务取得一次新目录响应，原样 `RssParserByRule`、`AnalyzeRule`、JSONPath 分别用旧／新规则解析同一响应，输出四条完全相同的文章，首条为独立更新动作。不是 Android `AnalyzeUrl` 网络路径或手机实际请求。 |
| 未请求／请求失败负对照 | 新规则替换后不请求目录，以及实际受控 HTTP 503 后不写入解析行，均保留旧正文；失败保留由探针驱动，不冒充 Android 调度。 |
| 本地文章／收藏选择 | 真实 SQLite 执行实体主键与 DAO 的 REPLACE、IGNORE、查询和清理语义；原样摘取的 Kotlin 选择语句及原生 `RssStar.toRssArticle` 处理 SQL 结果。14 个状态场景、20 组选择验证了同键旧收藏可遮蔽 `09da884` 正文，而无法遮蔽独立更新条目。SQLite DDL 为测试适配，不是 Android Room。 |
| 导入与版本比较 | 从原生解析正文用 HTML 解析器取得 `/rssSource` 锚点。WebView → `OnLineImportActivity` 分派为固定源码核对；实际 HTTP 规则响应经摘取的原样 URL 导入解码、比较、确认方法执行。旧版默认选中，相等版不选，取消不调用保存，确认同键替换；UI 确认框未运行。 |
| 配置保护 | 原生 `RssSource`／`BaseSource`／AES 使用合成设备标识和设置，同键新对象读回相同值，不同身份读不到，导出不含输入值或密文。导入方法保存边界和 `CacheManager` 为内存适配；SQLite 同键替换另行验证，不声称 Android 磁盘持久化已验。 |

这些结果证明已存在可复现的缺陷机制，以及独立入口在所测状态下的效果；**未证明用户有收藏、请求失败或使用相同 APK**。本轮主机有 adb 但无连接设备，也没有现成 emulator／SDK 命令。没有搭建新平台，未运行 Android UI、WebView 点按、Room 或用户设备；发布后仍待 Android 实测，不能以组件自测或远端 HTTP 200 关闭用户问题。

## 本地测试覆盖

运行：

```bash
python3 -m unittest discover -s tests -v
python3 scripts/build-bundle.py
git diff --check
```

生成器测试只使用 Python 标准库、Git 和临时目录，不访问 Kakuyomu 或任何书源站点（全套回归另包含 Node 翻译测试）：

- 同一源集合生成确定性的批量文件、目录与订阅规则。
- 新增、修改、删除及零源快照：不要求源自行填 `lastUpdateTime`。
- 订阅模型必要字段与 JSONPath 字段对应，快照清理规则和无下一页哨兵。
- 完整单独/全部书源导入 URI 仍走 `/bookSource`，自更新走 `/rssSource`，解码后分别指向真正的书源或订阅数组；文件名空格、引号、非 ASCII、`&` 正确编码。
- 已发布旧版的目录选择器保持兼容，零/有书源时首条都是独立更新入口，旧汇总键与批量入口保留且不与更新动作重键；目标订阅身份及翻译四项表单保持稳定。
- 订阅修订时间及操作正文不随书源新增、修改、删除或重复生成而变化，避免每次构建制造更新。
- 模拟消费链的一次 HTML unescape 后，用 HTMLParser 检查恶意名称/简介仍为文本，无活动标签和事件属性。
- CI 暂存首次生成的未跟踪文件；重复生成无变化时不再提交或推送（测试仅拦截外部 push，临时 Git 的暂存和提交是真实执行）。
- 错误输入不会改写既有全部产物。

这些测试不是 Android 解析器执行测试。Python 的 `html.unescape` 与 Java 的 HTML4 unescape 并非所有实体都相同；生成器外层只使用两者共有的 `&amp;`、`&lt;`、`&gt;`，HTML 属性引号与动态文本在内层编码。官方源码核对与本地模拟分别提供证据，不冒充真机端到端验收。

## 指定源与正文刷新

仓库目录仍由 `sources/*.json` 自动发现；Wenku8 的独立文件会同时进入单独导入、批量集合和目录，不另维护名单。Wenku8 直接显示中文原文，不读取翻译参数或请求模型。搜索、详情、目录和正文的原生组件/历史页面证据及在线缺口见 [Wenku8 说明](wenku8.md)。

翻译配置与 Kakuyomu 的网站账号登录是两件事：保留原站官方登录与 CookieJar，不将 API Key 作为网站凭据。具体共享方式、四项配置、指定源开关和兼容性见 [中文翻译说明](translation.md)。本地实现不等于远端发布；只有发布后重新导入订阅规则及对应书源，手机上才会得到本次规则。

刷新订阅只更新目录，不会替换已导入书源或清除正文缓存。更新规则后要确认重新导入；翻译启停或参数改变后，优先在阅读器中选择「刷新当前章节」。已核对的固定版 `ReadBookViewModel.refreshContentDur` 会删除本章缓存并重新加载；「刷新之后章节」与「刷新全部章节」的影响范围更大，可能重新触发多次 API 请求与费用。以上菜单与实现来自固定历史版本，用户安装包仍需实际核对。

## 发布后待 Android 实测

- 在用户实际阅读版本中网络导入 `subscription/source.json`，出现「LegadoSource · 书源目录」。
- 打开订阅，看见「全部导入 / 更新订阅」及每个现存源，详情显示中文、简介、更新时间和版本；无原始 JSON / HTML 源码直出。
- 从旧订阅刷新后点击「更新本订阅规则」：加载订阅导入框，取消不更新；手动勾选同一订阅确认后仍能打开原翻译配置。
- 点击单独导入，只加载该源；点击全部导入，加载全量选择列表；取消导入不会写入书源。
- CI 生成后刷新目录，新增/修改出现，删除不再显示；已导入的规则不被后台覆盖或删除。
- 验证用户实际版本的分页底栏表现、raw 域名网络可达性与 WebView scheme 拦截行为。收藏旧条目、客户端版本差异、raw 缓存延迟不由本仓库控制。

## Sources

[1] https://raw.githubusercontent.com/gedoor/legado/da17bb2bed44f30b12a524c2457e32a20b16fa41/app/src/main/java/io/legado/app/data/entities/RssSource.kt — data/entities/RssSource.kt
[2] https://raw.githubusercontent.com/gedoor/legado/da17bb2bed44f30b12a524c2457e32a20b16fa41/app/src/main/java/io/legado/app/model/rss/RssParserByRule.kt — model/rss/RssParserByRule.kt
[3] https://raw.githubusercontent.com/gedoor/legado/da17bb2bed44f30b12a524c2457e32a20b16fa41/app/src/main/java/io/legado/app/model/analyzeRule/AnalyzeRule.kt — model/analyzeRule/AnalyzeRule.kt
[4] https://raw.githubusercontent.com/gedoor/legado/da17bb2bed44f30b12a524c2457e32a20b16fa41/app/src/main/java/io/legado/app/ui/rss/read/ReadRssViewModel.kt — ui/rss/read/ReadRssViewModel.kt
[5] https://raw.githubusercontent.com/gedoor/legado/da17bb2bed44f30b12a524c2457e32a20b16fa41/app/src/main/java/io/legado/app/ui/rss/read/ReadRssActivity.kt — ui/rss/read/ReadRssActivity.kt
[6] https://raw.githubusercontent.com/gedoor/legado/da17bb2bed44f30b12a524c2457e32a20b16fa41/app/src/main/java/io/legado/app/ui/association/OnLineImportActivity.kt — ui/association/OnLineImportActivity.kt
[7] https://raw.githubusercontent.com/gedoor/legado/da17bb2bed44f30b12a524c2457e32a20b16fa41/app/src/main/java/io/legado/app/ui/rss/article/RssArticlesViewModel.kt — ui/rss/article/RssArticlesViewModel.kt
[8] https://raw.githubusercontent.com/gedoor/legado/da17bb2bed44f30b12a524c2457e32a20b16fa41/app/src/main/java/io/legado/app/data/dao/RssArticleDao.kt — data/dao/RssArticleDao.kt
[9] https://raw.githubusercontent.com/gedoor/legado/main/README.md — 官方当前默认分支公告
[10] https://api.github.com/repos/gedoor/legado/commits/da17bb2bed44f30b12a524c2457e32a20b16fa41 — 官方历史提交元数据
[11] https://raw.githubusercontent.com/gedoor/legado/da17bb2bed44f30b12a524c2457e32a20b16fa41/app/src/main/java/io/legado/app/ui/association/ImportRssSourceViewModel.kt — 下载、解码、比较、勾选保存
[12] https://raw.githubusercontent.com/gedoor/legado/da17bb2bed44f30b12a524c2457e32a20b16fa41/app/src/main/java/io/legado/app/ui/association/ImportRssSourceDialog.kt — 取消及确认事件
[13] https://raw.githubusercontent.com/gedoor/legado/da17bb2bed44f30b12a524c2457e32a20b16fa41/app/src/main/java/io/legado/app/data/dao/RssSourceDao.kt — 按同键 REPLACE
[14] https://raw.githubusercontent.com/gedoor/legado/da17bb2bed44f30b12a524c2457e32a20b16fa41/app/src/main/java/io/legado/app/data/entities/BaseSource.kt — 设备相关 AES 登录配置命名空间
[15] https://raw.githubusercontent.com/gedoor/legado/da17bb2bed44f30b12a524c2457e32a20b16fa41/app/src/main/java/io/legado/app/help/source/SourceHelp.kt — 订阅插入路径
[16] https://raw.githubusercontent.com/gedoor/legado/da17bb2bed44f30b12a524c2457e32a20b16fa41/app/src/main/java/io/legado/app/data/dao/RssStarDao.kt — 收藏单键查询
[17] https://raw.githubusercontent.com/gedoor/legado/da17bb2bed44f30b12a524c2457e32a20b16fa41/app/src/main/java/io/legado/app/ui/rss/article/RssSortActivity.kt — 页面持有规则的初始化边界
