# 共享中文翻译设置与 Kakuyomu

本功能使用阅读原生的**订阅登录表单作为配置入口**，没有新增账号、代理服务或翻译服务器。在仓库订阅中保存一次 URL、API Key、Model、最大字符后，Kakuyomu 书源在获取章节正文时调用 **OpenAI-compatible Chat Completions**，目标语言固定为中文。Wenku8 已是中文，不接入此翻译。

**Kakuyomu 源变量未设置／留空时默认翻译；显式 `{"translateToChinese":false}` 保留原文。** 更新前请留意：以前靠删除变量关闭翻译的用户，需要改为显式 false；已有配置时，预加载、下载或刷新正文可能发送请求并计费。没有真实 API 凭据的开发验证只覆盖协议、规则、原生引擎与失败行为，不证明任何付费模型的翻译质量。当前使用的客户端版本边界及手机未验收项见文末。

## 1. 先更新订阅规则和书源

以下为代码发布后的手机操作。本地实现、Git 提交、远端生成发布和手机导入是不同阶段；只刷新旧订阅列表不会把本地代码送到手机。

1. 当前 v2 订阅的「当前目录 v2」分区首条为「LegadoSource · 当前版本」，其中「更新本订阅规则」打开原生订阅导入确认框。旧规则不再读取当前目录；规则入口是「订阅 → 订阅源管理 → ⋮ → 网络导入」，地址如下。确认 **LegadoSource · 书源目录** 的选择并导入，取消不更新；相同修订可能需要手动勾选：

   ```text
   https://raw.githubusercontent.com/Einck0/LegadoSource/main/subscription/source.json?revision=1796108400000
   ```

2. 打开该订阅，在 Kakuyomu 条目里点击「单独导入此书源」，确认更新。也可以在「我的 → 书源管理 → ⋮ → 网络导入」直接导入：

   ```text
   https://raw.githubusercontent.com/Einck0/LegadoSource/main/sources/kakuyomu.json
   ```

   仅刷新订阅目录不会替换已导入的书源。若阅读没有默认勾选，请手动勾选并确认更新。

3. 仍需在 Kakuyomu 站点登录时，使用书源原有的官方网页登录入口。**翻译配置不是 Kakuyomu 用户名/密码，不能替代站点登录。** 官方 `https://kakuyomu.jp/auth/login` 和原有站点 CookieJar 保持不变；不绕过付费、登录限制、验证码或风控。使用前自行确认作品授权、网站条款及向第三方发送正文的权限。

## 2. 在仓库订阅的「登录」里填写四项

打开 **LegadoSource · 书源目录** 的菜单，选择「登录」。某些版本可从订阅源管理中进入该订阅的编辑页，再点菜单「登录」。应出现以下四个输入框；若没有，核对本地保存的订阅规则及客户端版本。`subscription/source.json` 是规则，`catalog-v2.json` 是目录数据，后者不能网络导入。重新导入本身不证明已打开的页面换用了新规则。

| 表单字段 | 填写内容 |
| --- | --- |
| `url` | **完整 HTTPS Chat Completions 请求地址**，例如 `https://api.example.com/v1/chat/completions`。这里是格式示例，不是可用服务。不会自动补 `/v1` 或 `/chat/completions`；不要只填域名，不支持 HTTP、URL 内账号、查询参数或 `#` 片段。 |
| `apiKey` | 自己接口的 Key，只填 Key 本身，不加 `Bearer `。密码框仅隐藏屏幕显示，不代表其他书源脚本无权访问。 |
| `model` | 服务商实际支持的模型标识，原样发送；没有固定白名单。模型须支持 `messages`、非流式文本回复和 `finish_reason`。 |
| `maxChars` | 单次请求的**完整 user JSON 消息上限**，按 Unicode 码点计数，包含数组/对象、ID、引号及字符串转义；不是字节数、JavaScript UTF-16 长度或模型输出 token，也不含系统提示。整数 `128`–`20000`；留空为 `2000`。emoji 按码点计，组合字符可能含多个码点。 |

点右上角确认保存。保存和校验本身不调用模型、不花 API 费用。阅读原生先把输入加密保存，再执行校验；**校验失败不会自动恢复上一次有效配置**，需改正后重新确认。

- 配置按订阅身份 `https://raw.githubusercontent.com/Einck0/LegadoSource/main/subscription/catalog.json` 保存；此字符串现在只作安全存储/单条替换身份，不是当前目录 HTTP 资源，也不是应该网络导入的地址。实际目录请求由 `sortUrl` 指向 `catalog-v2.json`，不保留旧目录兼容。
- 订阅自身和 Kakuyomu 的 `source.put/get` 是隔离的，不靠同名普通变量共享。Kakuyomu 每次获取正文时按上述稳定身份调用 `BaseSource` 的原生加密登录信息接口，不再构造带固定参数个数的 `RssSource`，也不查询数据库；因此修改、清除后不会继续使用脚本闭包中缓存的旧 Key。读取为空时无法区分未保存、原生读取／解密失败等原因，不把它报成确定的「订阅未安装」。
- 不要把 Key 写入书源 HTTP header、书源变量、`jsLib`、JSON 文件或 Git；它不需要随规则导出。也不要选择「登录头」保存 API Key。
- 清除配置：点表单中的「清除已保存的翻译配置（关闭窗口后重新打开）」，然后**直接退出窗口，不再点确认**，重新打开确认输入框为空。否则窗口里尚未清除的文本可能被确认按钮再次保存。也可清空全部四个输入框后确认。仅删「登录头」不等于清除本配置。

## 3. Kakuyomu 默认翻译，显式关闭保留原文

在「书源管理」进入 Kakuyomu 的编辑页，点菜单中的「设置源变量」。也有版本在书籍详情菜单里提供「源变量」入口。

- **未设置变量或整个变量为空字符串：默认翻译。** 也可显式填入 `{"translateToChinese":true}`。
- **关闭并保留原文：** 填入以下 JSON，再确认。关闭时在读取订阅凭据之前直接返回原文，不发 API 请求；即使未配置订阅也可以阅读原文。

  ```json
  {"translateToChinese":false}
  ```

- **其他已设置的有效 JSON：** 为避免旧配置意外触发请求，保持严格布尔判断，只有字段 `translateToChinese` 的值为布尔 `true` 才翻译。`{}`、`null`、缺字段、字符串 `"true"`、数字 `1` 等均不启用；建议使用明确的 true/false 对象。
- 无效 JSON（包括只填空格）显示明确错误，改为上面的 false 对象可关闭。**删除变量会恢复默认翻译，不再是关闭操作。**

**不要修改「登录 UI」或「登录地址」来开关翻译，不要把 Key 填到源变量。** 其他源不会因保存了共享配置而自动启用翻译。

**缓存不会自动失效。** 启用、关闭、改模型或改配置后，需要在阅读的阅读页菜单刷新/重新加载当前章节；对已经下载的正文，先用该版本提供的「清除正文缓存／删除已下载内容」再重新读取。仅刷新书籍目录或仓库订阅不会重新翻译已缓存正文。注意清理的是目标书籍正文，不要误删书架或全 App 数据。已存在的旧缓存可能仍能显示；它不是新请求成功的证明。

## 4. 请求、完整性和失败处理

- 仅提取当前页面的 `.widget-episodeBody`，不发送搜索结果、目录、导航或相邻章节。Kakuyomu 的 `rel=next` 是下一章而非本章续页，因此 `nextContentUrl` 留空；即使目录未提供下一章 URL，也不会沿导航串章。
- **显示结构由本地持有，不再要求模型回显 HTML 标记。** JSoup 遍历正文 DOM，将相邻普通行内文字合成一个单元；块元素、显式 `<br>`、图片及 `<pre>/<code>` 构成边界。段落、空段、显式断行、图片/属性和代码文字按本地顺序保留；除图片外不保留无显示作用的属性。代码对象不发送模型；普通字面反引号不会一概拒绝，也不承诺识别正文中任意 Markdown 代码语法。
- 强调、链接等普通行内标签可展开，但其文字保留；链接属性不发给 API。ruby 本文及 rt/rp 读音文字按原顺序进入同一个单元，不删除读音，也不把它当作单独段落重复翻译。该功能没有新增 ruby 排版或中文注音生成。
- 相邻非空单元合批，以 `[{"id":1,"text":"正文"},…]` 发送，**不是每段一次请求**。只含格式/空白的单元不请求。完整序列化 JSON 计入 `maxChars`，单个超长单元优先在句读/空白处拆分，必要时按码点切分；每片有唯一 ID，不切 Unicode 代理对，成功后按本地顺序拼回，不制造额外段落。长段切分仍可能损失上下文、影响接缝表达，拼回不等于语义无损。
- 每次请求只带系统提示和本批正文，不发送站点 Cookie、专用头、账号或上一章正文。提示保留忠实、文风、术语、事实要求，输出契约改为同 ID 的 JSON 数组；首句仍为 `Translate the source text into Chinese.`。没有旧标签协议回退，也没有大型记忆或外部术语库。
- **同一个单元内允许自然合句、拆句、增减普通空行及调整语序，不再检查非空行数量/逐行归属。** 显式 br 和段落边界留在本地；无法从任意裸 LF 判断诗歌或特殊排版意图。不应把需要逐行排版的内容只依赖裸 LF 表达。
- 接受 JSON 空白、ID 条目乱序和完整回复外围一层无标注/`json` 围栏，按本地 ID 顺序回填；忽略无关字段但绝不渲染。缺少、重复、未知或非整数 ID，非字符串/空白 text、坏 JSON、无效 Unicode 均拒绝。不修补坏 JSON、不猜缺项、不把围栏从 text 内删除。
- **ID 齐全不证明翻译完整。** 同一个单元 `甲\n乙\n丙` 被翻成 `甲丙` 仍会通过；带齐 ID 但内容对调也不能机械检测。`stop`、行数接近、首尾对应都不是逐句完整证明。术语、人物名、漏句和文风质量仍需模型遵守提示及人工阅读检查。
- **所有文字（含本地 pre/code 文字）统一作惰性显示，不只处理模型槽。** 固定版 `BookContent` 在 `HtmlFormatter` 去标签之后还会 HTML4 反转义；本地 `<code>&lt;</code>` 与模型返回的不带括号文字 `img src="…"` 也可能拼成新图片。因此本地代码和译文的半角 `<`/`>` 均显示为全角 `＜`/`＞`，其余文字再转义；实体形似文本不作为标签解析。只复用原站本地图片对象，按最终 `AppPattern` 识别出的 URL/顺序验证，而非只数中间 DOM 标签。代码文字不翻译、不删行，但尖括号显示会改变，**不是可原样复制执行的代码保真模式**；关闭翻译仍按原文路径消费。
- API 使用独立 OkHttp 客户端、默认 TLS 验证和 `NO_COOKIES`，不继承站点 headers/interceptors。只对配置的完整端点发送 `Authorization: Bearer …`。不跟随跳转、不自动重试；网络拦截器阻止 `503 + Retry-After: 0` 特殊重放。3xx 时请自己核实并填写正确最终地址。
- 每次调用总超时 60 秒，响应最多 1 MiB。仍须为单个 `choices`、非空字符串 content、`finish_reason=stop`，拒绝 refusal、`length`/`content_filter` 等未完整结束。没有强设输出 token 上限或改用 `max_completion_tokens`。长度/容量失败可减小 `maxChars` 或检查服务商输出设置；JSON/ID 失败应检查模型协议遵从，不应一律归因于容量或断言漏译。
- 错误以 **「中文翻译失败：第 2/3 批：译文缺少 ID…」** 等形式显示本章本地批号及具体类别，不回显正文、端点、模型、原异常/响应或凭据；不把翻译错误说成站点登录失效。
- 全部批成功后一次返回；后批失败不输出半章、不混回原文、也不会自动拆小重试。已验固定版原生 `BookContent` 异常时不会调用本次模拟 `BookHelp.saveContent`。**这不代表清空已有缓存或验证 Android 真磁盘。** 手动重试从本章开始，已成功批也可能再次计费；不愿再请求可先设为 `{"translateToChinese":false}` 再刷新原文。
- 「未保存或读不到翻译配置」只表示原生接口返回空：请在同身份订阅登录中填写／重新保存四项；没有订阅时先导入。「无法调用原生翻译配置接口」表示接口调用异常；确认书源已更新仍失败时可反馈客户端版本及发行渠道，不发送 Key，不据此确定客户端太旧。截图/反馈也请遮盖个人信息及正文全文。

**原生显示限制：** 目标是当前阅读消费者的显示语义，不是保留所有 HTML 装饰。固定版 `HtmlFormatter` 本就去掉行内强调并折叠空段；新协议保留其可见文字、注音信息及本地结构，不承诺浏览器 ruby 上标或所有 Android 视觉格式。

## 5. 费用、隐私与信任范围

默认开启或显式启用时，章节正文会发送给你配置的 API 服务商；由其服务条款、日志/保留政策和计费规则约束。多段、长章及失败重试可能产生多次请求，每次都带完整提示词；输入/输出通常均计费。阅读本身的预加载、下载或刷新也可能触发翻译，**本规则没有预算限额、付费确认弹窗或自动成本估算**。先关闭预加载/批量下载、用少量章节确认配置和服务商账单，不要默认批量翻译。

配置由阅读的原生 `putLoginInfo/getLoginInfoMap` 使用设备标识派生的 AES 存储，不进入本仓库公开规则与普通变量；但这**不是书源间的访问控制 ACL，也不是密钥保险箱**。同 App 内的其他不可信脚本可能调用相同原生接口读取这个命名空间；只导入可信书源/订阅，保护设备和 App 数据备份。不要将“加密保存”理解为对所有已导入规则保密。

## 6. 开发验证与版本边界

源码基线为固定提交 `da17bb2bed44f30b12a524c2457e32a20b16fa41`：本地只读 checkout 的 remote 是 `hectorqin/legado`；项目另有同 SHA 官方历史源码核对。这不是声明“官方最新版”，也不是用户实际 APK 版本。

本次宽容校验实现（2026-12-01）：

- 保存 jsLib 的 Node 合成回归覆盖同单元合句/拆句、普通换行变化、DOM 分组、ID 乱序/缺失/重复/未知/错类型、外围 JSON 围栏、无效 Unicode、JSON 转义与 emoji 的实际预算、超长单元回组、后批失败原子性、受控错误与原安全配置/协议检查。特意保留同块删乙及 ID 内容对调仍通过的质量反例。
- 当前保存源在宿主 JVM 的受限 Rhino 1.8.1、真实 JSoup、Kotlin 2.3.0 `BaseSource` 桥及 Rhino Android 接口代理分支执行。新协议经原样 `AnalyzeRule → SharedJsScope → BookContent → HtmlFormatter → HTML4 unescape` 和 owned loopback HTTPS，检查本地段落/br/图片/代码、ruby 文字、模型 HTML 不成新对象、ID 错误、后批 length/空回复/缺 ID 不返回且零模拟保存；复验 307 不跟随、503 不重放、不可信 TLS、API 头/Cookie 隔离和关闭零读取/零请求。
- 独立审查 F1 推翻了初版“仅处理模型槽就足够”的安全结论：本地 code 的 `&lt;`/`&gt;` 包住不含尖括号的模型文字，最终图片 URL 从1个增到2个且触发模拟保存。修复为本地文字和模型文字统一惰性表示，不恢复行数门禁。保留修复前原生反例；修复后从保存源定向执行13项，覆盖原例、pre/嵌套代码/纯空白边界、拆分实体、直接/实体模型标签及普通代码/ruby，对最终 `BookContent → AppPattern` 图片 URL/顺序与文字结果断言通过。该检查是实施方增量自测，不代替独审验收；原始安全失败未覆盖。
- 历史保存的公开章在 `maxChars=2000` 下实际 3 批，最终内容与关闭翻译时的原生消费结果完全相等。对端仅确定性回送，这不是翻译质量或真实费用证据。另覆盖 128/2000/20000 完整 JSON 预算；超长单元拆出的纯空白子片段曾误发导致非空 text 检查失败，已保留红/绿回归，修为本地持有空白。
- 探针复用原样原生组件，但站点初始 HTTP 为合成适配器，`BookHelp`、`CacheManager` 等 Android/UI/磁盘依赖为显式替身；不是 ART、R8 发行 APK 或手机验收。真实超时没有等待实测，仅在 Node 异常边界检查分类。
- 请求 694068 的留存证据为：输入 254 个非空行中 115 行仅格式标记，剥标记正文 139 行、输出 142 行，623 个标记变为 0。机械行数不等于漏译量；只删第一道行数检查仍会被标记拒绝。本轮没有该章原 HTML/tags，也未把旧裸文本回复套入新 ID 协议声称该章已修复；没有新收费模型请求。新协议遵从率、真实翻译质量、费用和用户 Android 结果仍未验证。

先前配置读取修复证据（不是本次所有项目重跑）：

- 先前配置读取修复：原生 Rhino 1.8.1 沙箱、`NativeBaseSource`、完整原样 `BaseSource`/AES 及正文消费链，改为 `new BaseSource({getKey, getLoginInfo})`，显式调用公开 `BaseSource.DefaultImpls.getLoginInfo/getLoginInfoMap`。不再依赖 35 参数实体构造或隐藏 setter，不直接访问 cache、数据库、反射或系统类。
- 已查固定版发行配置：release 开启 R8；`app/proguard-rules.pro` 的 `-keep class **.data.entities.**{*;}` 保留该接口及嵌套默认桥接。仅公开但未保留名称的 `SourceHelp` 不作为读取入口。Rhino 的 `NativeJavaClass.construct` 在 Android/Dalvik 使用接口代理，未实现的默认方法会返回空；负对照已复现，当前显式桥接不依赖它自动继承默认实现。
- 先前在宿主 JVM 中选择**原样 Rhino 的 Android 接口代理分支**，复用下述完整原生组件并增量编译新探针：14 项可信 TLS 路径和 1 项不可信 TLS 路径通过。原生保存→新书源空变量正文→受控 HTTPS 成功；修改端点/Key/Model 下次生效；清除/未保存零请求并报可操作错误；false/其他旧关闭值零配置读取、零请求且原文相同。另复验 503 不重放、307 不跳转、API 无站点 Cookie/头、凭据不进入错误日志。选择分支不是运行 Android/ART 或发行 APK。

历史传输、格式与章界证据（不是本次全项重跑；旧行/标签校验已移除，格式行为以本次为准）：

- 包含完整原样 `AnalyzeRule`、`SharedJsScope`、`BookContent` 的 49 份固定版客户端 Kotlin 文件编译，真实 CSS→独立封闭的共享 jsLib scope→订阅配置→实际 HTTPS loopback→Chat Completions 协议→原生 `HtmlFormatter`→保存顺序；52 项可信 TLS 检查和 1 项不可信证书检查通过。
- 已保存的公开 Kakuyomu 章节样本经真实正文规则、分片和原生排版后，174 个原 HTML 段落的完整预期内容匹配；该项回环 API 只原样回送，不冒充实际翻译。相邻章哨兵同时覆盖已知与缺失下一章 URL；旧 `//link[@rel='next']/@href` 负对照证实在下一章未知时会尝试串章，新规则均不请求下一章。
- Unicode、空段、段落顺序、`128`/默认 `2000`/`20000` 上限、超长段回组、空/坏/截断/中途失败、拒绝、格式损坏、HTTP 错误、3xx 同/跨源跳转、503 重放和不可信 TLS。双接收端核验 API 无站点 Cookie/专用头、站点请求无 Key；暴露错误、替身 AppLog 和进程输出无合成 Key。

**没有声称完成：** Android UI 点按、真正 Android `CacheManager` 磁盘持久化、Room/`BookHelp` 真磁盘缓存、设备 WebView 登录、R8 后发行 APK/ART、用户实际 APK、任一真实收费模型或付费 API。原样组件间的 Android/UI/文件缓存依赖使用显式替身；HTTPS/TLS、Rhino、HTML 规则、AES、`BookContent` 控制流则真实执行。增量探针最初复用 Kotlin 2.2.21 编译产物；随后按固定 checkout 声明的 Kotlin 2.3.0、JVM 17 和未覆盖的默认接口选项重新编译原样 `BaseSource`，确认兼容桥生成，并以该产物重跑上述 14+1 项正文/TLS 检查通过。其余未变组件沿用既有构建，未重建客户端发行包。模拟回复只是拼接/协议检查，绝非翻译质量或授权证明。其他版本若移除公开默认桥接或改变原生接口，需要按具体版本重新验证。

**先前配置读取修复的归因边界：** 原用户报错的 catch 同时包含旧实体构造和配置读取，因此只能定位在该区间，不能确定手机上是哪一步失败，也不能归因为「版本太旧」。此次移除了已确定的固定构造签名依赖，并验证替代链；不将固定版探针冒充用户手机版本或宣称已在手机解决。

仓库离线回归：

```bash
PYTHONDONTWRITEBYTECODE=1 python3.12 -m unittest discover -s tests -v
```

Python 合约测试不联网；`test_translation.py` 在找到 Node 时额外运行 `test_translation_engine.js`，执行保存的 jsLib 加边界替身，无 npm 依赖；没有 Node 时明确跳过该项，不冒充 JavaScript 执行。真实 Rhino/JVM 与 HTTPS 探针是独立开发证据，不要求 CI 依赖未跟踪 `tmp/`、外部缓存或私人服务配置。生成产物继续由既有 `scripts/build-bundle.py` 与 CI 生成，不另维护第二份规则或清单。

原生实现参考（固定 SHA，供版本复验）：`data/entities/BaseSource.kt`、`RssSource.kt`、`ui/login/SourceLoginDialog.kt`、`help/rhino/NativeBaseSource.kt`、`model/SharedJsScope.kt`、`model/analyzeRule/AnalyzeRule.kt`、`model/webBook/BookContent.kt`、`app/proguard-rules.pro`；Rhino 1.8.1 的 `NativeJavaClass`、`InterfaceAdapter`；传输使用该客户端依赖的 OkHttp 5.3.2。Chat Completions 字段参考 OpenAI 官方 [Create chat completion](https://developers.openai.com/api/reference/resources/chat/subresources/completions/methods/create)，不替换为 Responses API。
