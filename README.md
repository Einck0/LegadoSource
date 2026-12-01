# LegadoSource · 阅读书源集合

独立书源只维护在 `sources/*.json`（每个文件是只含一个书源对象的 JSON 数组）。同一个生成器从这些文件生成批量导入集合和「阅读 → 订阅」的仓库目录，无需手工维护第二份书源清单。

## 添加仓库订阅（推荐）

在 Legado（阅读）进入「订阅 → 订阅源管理 → 右上角 ⋮ → 网络导入」，粘贴下面的**订阅规则地址**，勾选并确认添加：

```text
https://raw.githubusercontent.com/Einck0/LegadoSource/main/subscription/source.json?revision=1796108400000
```

返回「订阅」，打开 **LegadoSource · 书源目录**：

- 当前分区名为「当前目录 v2」，第一条「LegadoSource · 当前版本」是控制台，正文同时提供「更新本订阅规则」与「全部导入仓库书源」。固定客户端仅有一个分类时会隐藏分类标签，识别当前版本应看控制台标题及正文协议／修订，不要求界面显示分区标签。
- 其余条目是当前独立书源，打开可查看简介、分组、文件最近提交时间、规则版本和更新记录，并点击「单独导入此书源」。每条详情也有「全部导入」入口。
- 点击书源导入会打开阅读的书源选择/确认界面；点击「更新本订阅规则」会打开订阅源导入确认界面。都需要检查选择并手动确认。**订阅只是浏览和获取规则的入口，不会后台覆盖、更新或删除已导入规则。**
- 仓库的书源新增、修改、删除合入 `main` 并完成 CI 后，阅读的目录列表需要成功请求新目录才能展示变化；重新导入规则或在正文页刷新不等于完成了此请求。删除源会从刷新后的目录消失，但不会删除你已导入的源；已收藏的旧条目也不在仓库控制范围内。
- 菜单文字可能因阅读版本不同而异。需能访问 `raw.githubusercontent.com`；没有 Pages、服务器或额外服务需要启用。

`subscription/source.json` 是订阅规则；[`subscription/catalog-v2.json`](https://raw.githubusercontent.com/Einck0/LegadoSource/main/subscription/catalog-v2.json) 是实际请求的 v2 目录及内嵌正文数据，不用于网络导入。规则严格检查协议版本 2 和 `entries` 数组，协议不符会报错。旧 `catalog.json` 数据文件已退役，旧规则不再受支持。

**从当前订阅内部更新规则：** 在「当前目录 v2」打开首条「LegadoSource · 当前版本」，点击「更新本订阅规则」。原生订阅导入框中确认 **LegadoSource · 书源目录** 已选中并导入；取消则不更新。规则修订为 `1796108400000`，比本地新的规则默认选中，相同版本可能需要手动勾选。上方地址及控制台链接携带该修订查询参数，仍读取 main 最新规则，不锁定历史版本，也不能保证所有中间缓存失效。

此前保留旧选择器、旧「全部导入」布局与文章键的路线已撤销。当前目录有独立分区，旧空分区数据不会进入当前列表；全部文章使用随展示内容变化的键，避免同键旧收藏优先展示旧正文。用户旧文章与收藏保留，直接打开旧收藏仍可能显示当时快照。**导入规则、请求目录、读取正文是不同环节**；这些仓库改动及组件验证不证明用户手机已执行到当前版本。尚未观测手机实际规则、请求及页面状态，不能断言旧内容唯一来自缓存、收藏或勾选操作。

`sourceUrl` 中仍有 `subscription/catalog.json` 字符串，它只作原生订阅替换身份、文章 origin 和 AES 配置命名空间，不是当前 HTTP 请求或旧目录兼容入口。Kakuyomu 仍从该命名空间读取配置，登录表单不变，不需搬移 API Key。**刷新目录、更新订阅规则、单独／全部导入书源是三个动作**；更新订阅不会自动替换书源或已缓存正文。固定版本验证及手机未验边界见 [订阅说明](docs/subscription.md)。

## 不添加订阅，直接导入书源

在「我的 → 书源管理 → 右上角 ⋮ → 网络导入」粘贴批量文件地址，加载后勾选并确认：

```text
https://raw.githubusercontent.com/Einck0/LegadoSource/main/sources/all.json
```

仅导入一个书源时，使用 `sources/` 中对应独立文件的 raw 地址。**当前完整目录以自动生成的订阅列表及 [`sources/`](sources/) 为准**，README 不重复维护书源表。例如：

```text
https://raw.githubusercontent.com/Einck0/LegadoSource/main/sources/kakuyomu.json
```

## Kakuyomu 中文翻译与 Wenku8

Kakuyomu 未设置源变量时默认启用中文翻译，需先在 LegadoSource 订阅的登录/配置中保存 Chat Completions 设置；将源变量设为 `{"translateToChinese":false}` 可读取原文。**以前靠删除变量关闭翻译的用户，更新后需改为显式 false；已有 API 配置时，预加载、下载或刷新可能发请求并计费。** 翻译设置与站点账号登录分开。四项设置、开关、错误处理和费用说明见 [翻译使用说明](docs/translation.md)。设置改变后，阅读已缓存的正文不会自动重译；在阅读器菜单选择「刷新当前章节」可重新获取，批量刷新会增加请求和可能的 API 费用。

翻译会恢复能逐行对应的普通空白差异，非空行缺失、格式标记跨行或代码区空行变化仍会失败。报错显示正文片段和请求块位置、具体原因及处理建议；失败不会返回半章，也不会自动重试，手动重试可能再次计费。

新增的 [轻小说文库 · Wenku8](docs/wenku8.md) 直接读取中文原文，不使用翻译 API。已完成固定版原生解析组件检查及一部作品的历史详情、22 卷 263 章目录和首章验证；真实搜索仅有离线夹具检查，当前网站访问受阻，在线搜索、登录和 Android 显示仍待验。

也可通过书源管理的本地导入入口导入规则文件。远端网络地址以 `main` 上经既有 CI 生成的规则为准；本地修改和验证不代表已经发布。

## 更新信息与验证边界

- 文件最近提交时间来自 Git 历史（CI 拉取完整历史），不是生成时的当前时间；尚未提交的新增文件明确显示「尚无提交记录」。本地未提交修改仍显示该文件上一次提交时间。
- 规则版本取当前源对象的确定性摘要；即使源声明的 `lastUpdateTime` 为 `0`，规则修改也会改变版本。摘要用于展示变更，不作为执行或导入门禁。集合版本同样反映当前全部源内容，包括新增和删除。
- 独立书源内 `lastUpdateTime` 仅按原值展示（Unix 毫秒；缺失或 `0` 表示未声明），不擅自改写书源规则来制造更新提示。本仓库的订阅规则另有确定性修订时间，仅修改订阅规则时递增，不随每次构建或书源更新而变；已导入项是否默认勾选仍由阅读自身比较逻辑决定。
- Kakuyomu 目录将站点每章 `publishedAt` 按日本时间（JST，UTC+09:00）换算为日期，显示为 `原章节名（YYYY-MM-DD）`；它是发布日期，不是最近编辑时间。缺失或无效日期只显示原名，不移除章节或更改顺序、URL。已导入旧版书源时，需要从订阅条目或网络导入入口重新导入并确认更新，再刷新该书的目录；仅刷新仓库订阅不会替换已导入规则或缓存目录。
- Kakuyomu 日期规则在隔离 Rhino 1.8.1/Java 17 中验证了保存页面的 436 章及转义、跨日、时区偏移、缺失/无效日期夹具，检查完整最终标题和原 URL/顺序；仓库 Python 离线测试仅保护规则语法和条目捕获，不执行 JavaScript，也不代表 Android 显示验收。
- 已完成生成器、导入链接和安全转义回归；翻译另执行固定版原生 Rhino/正文消费链与隔离 HTTPS 检查，Wenku8 执行原生组件和历史页面检查。各自覆盖范围见 [翻译说明](docs/translation.md) 和 [Wenku8 说明](docs/wenku8.md)。**未完成 Legado Android 真机导入、登录和阅读验收，也未调用真实付费模型验证翻译质量。** JSON 校验与离线通过不能代替当前站点可用性。
- Kakuyomu 用户实测：阅读内官方登录页曾出现站点自身的 403 风控提示，随后在未修改书源登录配置的情况下恢复登录；当时的触发原因尚未确定，不能据此断言全站失效或某项配置已被修复。遇到拦截时避免连续重试。源保留官方页面和 CookieJar；不绕过付费、登录限制、验证码或风控，不批量下载或转载作品。
- MangaHub 已移除；此前访问受 Cloudflare 验证阻挡，未完成核心链路验证，不作为当前收录源。

## 自动生成与维护

```text
.
├── .github/workflows/build-bundle.yml
├── scripts/build-bundle.py
├── tests/
│   ├── test_build_bundle.py
│   ├── test_source_rules.py      # Kakuyomu 离线语法/条目捕获回归
│   ├── test_translation.py       # 翻译合约及 Node 行为测试入口
│   ├── test_translation_engine.js
│   └── test_wenku8.py            # Wenku8 离线 guard，原生探针另记边界
├── sources/
│   ├── all.json                 # 自动生成：全部书源
│   ├── kakuyomu.json            # 独立源：唯一规则维护副本
│   └── wenku8.json              # 独立源：中文原文
└── subscription/
    ├── source.json              # 自动生成：阅读订阅规则
    └── catalog-v2.json          # 自动生成：严格 v2 目录与内嵌详情
```

维护时只需修改、添加或删除 `sources/` 中的独立文件。GitHub Actions 的 **Build source bundle** 工作流在相关变更合入 `main` 后运行测试、生成集合及订阅数据，仅在产物变化时由机器人提交回 `main`。生成器不联网，不需要手工修改生成文件或 README 清单。也可在 Actions 中选择 `main` 手动运行。

安全边界保持不变：仅 `main` 的推送/手动运行具备仓库内容写权限，没有 PR 写 token；需要仓库与分支策略允许机器人普通提交。若生成期间其他提交抢先更新 `main`，普通 push 会拒绝，不 force push、不绕过分支保护；等待后续运行或手动重跑。

输入要求：

- 每个独立源都是只含一个对象的 JSON 数组，文件名决定目录顺序。
- `bookSourceName` 为非空字符串，`bookSourceUrl` 为 HTTP(S) URL，源之间不得重复 URL。
- 若提供 `bookSourceComment`、`bookSourceGroup`，必须为字符串；若提供 `lastUpdateTime`，必须为非负整数。
- 所有输入通过校验且元数据生成完成后才写出产物；输入错误不会改写现有生成文件。

本地复验（Python 3.12+ 标准库、Git 和 Node；测试只创建隔离的临时仓库，不访问站点）：

```bash
python3 -m unittest discover -s tests -v
python3 scripts/build-bundle.py
# 再运行生成器应没有新增内容变化
git diff --check
```

协议选择、官方历史源码证据和待真机检查项见 [订阅实现说明](docs/subscription.md)。
