# 阅读订阅实现与验收边界

## 发布形态

仅使用仓库 raw 发布 JSON，不新增 Pages 或服务：

- `sources/*.json`（不含 `all.json`）是唯一书源输入。
- `sources/all.json` 是书源批量导入数组。
- `subscription/source.json` 是阅读 `RssSource` 订阅规则数组。
- `subscription/catalog.json` 是目录快照；每条 `description` 携带完整详情正文，第一条是「全部导入 / 更新订阅」入口。无需单独下载 raw HTML 正文页。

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

1. 已安装旧版仓库订阅时，先返回订阅目录下拉刷新，再打开首条「全部导入 / 更新订阅」。该条仍使用原来的 `sources/all.json` 链接作为文章身份、相同目录字段和非空内嵌正文；旧规则能直接读到新的更新入口，不需要先复制 raw 地址重新导入。即使仓库没有书源，此入口仍存在。
2. 点击「更新本订阅规则」，由阅读打开订阅源导入框。手动勾选 **LegadoSource · 书源目录** 后确认；核对版本按 `lastUpdateTime` 决定已有项是否默认勾选，本订阅可能显示「已有」且未选中。取消只关闭窗口，不写入订阅。首次使用则仍从订阅源管理网络导入 `subscription/source.json`。
3. 这是用户确认后的订阅规则替换；普通下拉刷新只获取目录，单独／全部导入仍用于书源，不会因更新订阅而改写书源或正文缓存。

固定版 `ImportRssSourceViewModel` 下载并解码目标数组，按 `sourceUrl` 对比，确认时仅将勾选项交给 `SourceHelp.insertRssSource`，再由 `RssSourceDao.insert` 的 `REPLACE` 保存；不删除登录配置缓存。[11][12][13][15] 更新前后 `sourceUrl` 逐字保持为 `https://raw.githubusercontent.com/Einck0/LegadoSource/main/subscription/catalog.json`，`RssSource.getKey()` 返回这个标识，`BaseSource` 的加密登录配置使用独立的 `userInfo_${getKey()}` 命名空间。[1][14] 因此同键导入继续读取已保存的四项翻译配置，无需先删除原订阅或重新填写 Key；导出的 JSON 只含表单定义，没有输入值。

同键模型探针已将旧规则和新规则实际解析为两个原生 `RssSource`：旧对象通过原样 `BaseSource.putLoginInfo` 保存四项合成设置，替换后新对象用原样 `getLoginInfoMap` 及 AES 读回相同值；不同身份读不到，导出规则也不含输入值。DAO 替换与 `CacheManager` 使用显式内存适配器，未执行 Room 或 Android 磁盘。

源码链核对、上述合成设备/配置的原生 AES 探针及目录/链接检查，与真实 Android UI、Room 磁盘保存和 WebView 点按是不同证据。本次不宣称已在用户手机上实测；客户端升级或接口变化仍需按实际版本验证。

## 本地测试覆盖

运行：

```bash
python3 -m unittest discover -s tests -v
python3 scripts/build-bundle.py
git diff --check
```

测试只使用 Python 标准库、Git 和临时目录，不访问 Kakuyomu 或任何书源站点：

- 同一源集合生成确定性的批量文件、目录与订阅规则。
- 新增、修改、删除及零源快照：不要求源自行填 `lastUpdateTime`。
- 订阅模型必要字段与 JSONPath 字段对应，快照清理规则和无下一页哨兵。
- 完整单独/全部书源导入 URI 仍走 `/bookSource`，自更新走 `/rssSource`，解码后分别指向真正的书源或订阅数组；文件名空格、引号、非 ASCII、`&` 正确编码。
- 已发布旧版的目录选择器保持兼容，零/有书源时首条都有自更新入口；目标订阅身份及翻译四项表单保持稳定。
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
