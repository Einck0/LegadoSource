# 轻小说文库 · Wenku8

本源提供 Wenku8 的书名搜索、详情、分卷目录和中文正文规则。正文保留插图 HTML，不调用翻译 API，也不读取订阅中的翻译配置。唯一维护文件是 [`sources/wenku8.json`](../sources/wenku8.json)；既有生成器自动将它纳入批量书源和仓库订阅，无需新增发布机制。

**当前状态：本地实现与固定版解析器离线检查通过；当前站点在线阅读及 Android 真机尚未验收。** 本次从指定入口 `https://www.wenku8.net/index.php` 正常访问时，HTTP 和浏览器均遇到 Cloudflare 的 “Sorry, you have been blocked”。没有重试刷站、切换身份、绕过验证，也没有以搜索摘要或自造 HTML 代替当今站点验收。

## 手机导入与使用

发布到仓库 `main`、现有 CI 生成成功后，可以在「订阅 → LegadoSource · 书源目录」下拉刷新，打开「轻小说文库 · Wenku8」，点击单独导入并确认。订阅刷新仅更新目录；已导入源需要再次导入确认更新。也可以在「我的 → 书源管理 → 网络导入」填写：

```text
https://raw.githubusercontent.com/Einck0/LegadoSource/main/sources/wenku8.json
```

批量导入仍使用 `sources/all.json`。本地文件也可从书源管理的本地导入入口选择；远端地址只有发布后才会包含本次实现。

启用该源后，在阅读中输入书名搜索，选作品，打开目录并选择章节。已有作品更新规则后，需刷新目录；正文已缓存时需在阅读器菜单刷新当前章或清理该书正文缓存，具体菜单随版本而异。Wenku8 不需要填写 URL、API Key、Model 或翻译字符上限。

保留了站点官方网页登录入口 `https://www.wenku8.net/login.php` 和 CookieJar。若网站提示登录，可在阅读的该书源菜单打开登录网页，再检查后续搜索/阅读是否成功。**本次未验证登录，也未确认当前站点哪些功能必须登录**；点击退出登录页本身不证明账号已经登录。遇到站点验证、版权下架或访问阻挡时保留错误并停止连续重试，不使用其他下载接口绕过限制。

## 规则选择

- 搜索使用 `/modules/article/search.php` 的 `searchtype=articlename`、`searchkey`、`page`。先用原生 `java.encodeURI(key, 'GBK')` 编码单个关键词，再以 `charset: GBK` 请求选项构造 URL；关键词中的 `&`、`+`、`%` 不应变成额外参数。请求选项不强制覆盖响应解码；核对版本按 HTTP charset 或 HTML meta 自动识别响应字符集。
- 列表按作品标题链接 `/book/...` 提取卡片。没有列表时使用阅读原生的详情页搜索回退：`BookList.kt` 在 `collections.isEmpty()` 且未指定 `bookUrlPattern` 时调用 `getInfoItem`，再用 `ruleBookInfo`。若搜索响应发生重定向，保留重定向后的地址；若搜索 URL 直接返回详情，保留该搜索地址，详情中的目录链接仍能继续消费。
- 详情使用原生序号选择器读取 `#content` 的首个粗体标题和首张主封面，按标签提取作者、文库分类、简介和站点给出的目录链接。历史实页中的动画化提示、热度和推荐封面会被排除；不从作品 ID 猜目录路径。
- 目录同时选择 `.vcss` 卷名和含链接的 `.ccss` 章节项；用原生 JS `result.hasClass('vcss')` 标识卷。空占位格不生成章。卷名没有抓取 URL，由客户端作为卷处理；章节相对 URL 基于真实目录 URL 解析，保持页面中的卷章顺序。
- 正文只读取 `#content` 的 HTML，JSoup 的 `html` 规则会去除 script/style，保留段落与图片标签；另外去除已在历史页面确认的 `ul#contentdp` 站点模板节点。不设置 `nextContentUrl` 或 `nextTocUrl`，不将页面“下一章”链接作为本章续页。未加入整站下载或备用下载包接口。

## 结构出处与许可处理

这些第三方来源最初提供的是**实现所描述的结构**，不是当前站点页面。另行取得的公开历史 HTML 及实际验证见下节；历史页面也不能证明当前网站未改版。

1. [zsakvo 的公开旧版书源 Gist](https://gist.github.com/zsakvo/64a79f3f5c3802ac2003ab33d271afb8)，revision `a5d10177d5f14101898338cc8875209203ff052d`（2018）。用于核对搜索路径、GBK、列表/详情两种布局、官方登录地址、目录链接和 `#content` 结构。未找到该 Gist 的明确许可；未复制整份规则或其脚本，仅将路径和选择器作为结构事实线索，按现行 schema 独立编写。
2. [Messiahhh/wenku8-downloader 的解析器](https://github.com/Messiahhh/wenku8-downloader/blob/7945ad30c542e8f9e293013f7b5eff4f0684b1fd/src/site/parser.ts)及[客户端](https://github.com/Messiahhh/wenku8-downloader/blob/7945ad30c542e8f9e293013f7b5eff4f0684b1fd/src/site/client.ts)，核对版本 `7945ad30c542e8f9e293013f7b5eff4f0684b1fd`。交叉核对详情标签、`span b` 标题、`/index.htm` 目录链接、书名搜索参数和编码。其测试 HTML 也是自造测试数据，不能当真实网页。仓库元数据未给出许可证；未复制其实现或夹具，不采用其备用下载逻辑。
3. [popu125/wenku8epub 的 Wenku8 适配器](https://github.com/popu125/wenku8epub/blob/9f9c7dbfc548ae98603e6c40b372fd2f8ed5fc7c/sources/wenku8.go)，版本 `9f9c7dbfc548ae98603e6c40b372fd2f8ed5fc7c`（2021），[许可证 WTFPL](https://github.com/popu125/wenku8epub/blob/9f9c7dbfc548ae98603e6c40b372fd2f8ed5fc7c/LICENSE)。用于独立核对 `.vcss` 卷、`.ccss > a` 章、`#content` 正文与 GBK；没有运行它的下载器或复制其中的作品正文。

仓库测试夹具由本任务自行编写，使用虚构作品与短正文，不含实际小说内容、凭据或真实用户数据。选择器与请求路径线索之间有一致性，仍不足以证明当前网站未改版。

## 实际验证及其边界

仓库常规回归（Python 3.12+、标准库、无网络）：

```bash
PYTHONDONTWRITEBYTECODE=1 python3.12 -m unittest discover -s tests -p 'test_wenku8.py' -v
```

3 项检查保护可导入数组、原生搜索 URL 模板与 GBK 选项、卷章本地取值、官方登录入口、中文正文不调用翻译以及不配置跨章续页。Python 不执行 XPath、CSS 或 JS。

本次另在隔离 JVM 中加载**保存后的实际书源 JSON**：客户端 checkout `da17bb2bed44f30b12a524c2457e32a20b16fa41`，remote 为 `hectorqin/legado`；这是指定固定版本，不能称为用户 APK 或当前官方最新版。使用未修改的 `AnalyzeByJSoup`、`AnalyzeByXPath`、`RuleAnalyzer`、`EncodingDetect` 与字节查找工具；执行从 `AnalyzeRule` 原样提取的模式分派及 `##` 正则替换块，原生 `ScriptBindings` + Rhino 1.8.1，Java 17.0.11。

实际通过的样本结果：

- GBK 编码的虚构关键词「测试旅程 & 100%+」保持为单一参数，页码为 2。
- 两本列表结果书名非空，首本作者、简介及 `/book/1001.htm` 作品身份相符。
- 单详情布局的列表为空、详情书名非空；重定向作品地址与直接返回详情的搜索地址两种情形都得到同一个 `/novel/1/1001/index.htm` 目录。
- 目录保持「第一卷、序章、第一章、第二卷、终章」顺序，卷标志为 `true,false,false,true,false`，首章解析为 `/novel/1/1001/2001.htm`，忽略空格子与页外导航。
- GBK meta 响应解码后，正文包含两段中文和内联强调，图片相对 URL 指向当前章目录；script/style、页外下一章哨兵不进入提取结果。
- 自造的拦截页不能产生假书名或假正文。

首轮原生探针中，`(//div[@id='content']//span/b)[1]/text()` 即使显式指定 XPath 模式也返回空，而不带括号的表达式可返回标题。随后真实历史详情又表明不限制数量会混入其他粗体文字，最终改用已在两类样本执行通过的原生首项选择器 `id.content@tag.b.0@text`；主封面同理使用 `id.content@tag.img.0@src`。测试 classpath 曾因旧 Commons Lang 抢先加载而失败，最终使用配套 Commons Lang 3.17.0 与 Commons Text 1.13.1，未修改客户端源码。

**首轮夹具验证边界**：上述首轮页面全部为自造 GBK 夹具。字段编排、单详情分支、URL 串联和查询快速路径由明确的隔离适配层组织，并经固定版消费源码核对；未运行 Android 完整 `BookList/BookInfo/BookChapterList/BookContent`、OkHttp、数据库缓存或 WebView。响应测试走 HTML meta 分支，不覆盖无 meta 的 ICU 猜测分支。局部原样解析器执行、非空模拟正文不等于当前网站成功抓取、插图真机显示或登录成功。

## 真实历史页面的增量验证

通过 Wayback 的已有公开快照取得一部作品的三份原站 HTML，按原始字节以 GBK 解码，无替换字符：

- [2019-09-22 详情](https://web.archive.org/web/20190922224050id_/https://www.wenku8.net/book/1359.htm)：24,121 字节。
- [2019-08-23 目录](https://web.archive.org/web/20190823090955id_/https://www.wenku8.net/novel/1/1359/index.htm)：29,785 字节。
- [2019-08-23 首章](https://web.archive.org/web/20190823102922id_/https://www.wenku8.net/novel/1/1359/43824.htm)：23,936 字节。

保存后的实际规则在相同固定版原生解析组件与 Rhino 中执行，URL 均以原站地址解析。详情标题、作者、分类、简介、唯一主封面和目录地址与独立 HTMLParser 预期一致；目录取得 22 卷、263 章，排除 33 个空占位格，全部名称、顺序、卷标志和 URL 逐项一致，且目录首章与保存的章节页面对应。正文保留全部 213 个非空内容段和 424 个 `<br>` 的顺序，去除两个 `ul#contentdp` 模板节点，页外 14 个导航链接未进入结果。该章原页没有图片，因此真实图片资源可达性和插图显示仍未验证；图片标签保留仅有自造夹具证据。

真实详情最初复现了标题夹带动画提示/热度、封面夹带九张推荐图片的问题，修正后复验通过。正文清理后，首轮比对仍包含模板文字的旧预期曾导致一次失败；保留该失败记录后，明确改为与只排除模板节点的独立原文预期比较，所有 213 个内容段和换行仍完全一致。

这是**不同时间历史快照的离线详情→目录→首章链**，不是同一时刻的在线全链。真实搜索仍缺页面样本；当前站点、登录、完整 Android 消费类、缓存、实际显示和用户安装版本均未验证。没有再次请求当前被阻挡的站点，也未绕过访问控制。

本轮证据位于 `tmp/wenku8-20261201/`（首轮夹具探针）和 `tmp/wenku8-archive-20261201/`（原始历史 HTML、抓取元数据、`verify_archive.py`、`verify_chain.py` 和摘要）。这些只是当前工作区临时验证工件；作品正文不纳入正式仓库或 CI，已发布书源不依赖这些目录或外部客户端缓存。

后续在线最小复验：在能正常访问指定站点的阅读安装中，用一部当前可读作品依次检查书名搜索的多结果与单详情布局、详情目录链接、卷章顺序、首章和相邻章的完整中文正文及插图。记录客户端版本和实际 URL；若当前页面结构与本规则不同，应取得获准的页面样本后修正规则，而不是把上述离线通过当成在线验收完成。
