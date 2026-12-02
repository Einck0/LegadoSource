# LegadoSource · 阅读书源集合

LegadoSource 为「阅读」（Legado）提供小说书源。你可以从 Kakuyomu 搜索日文小说，选择读日文或使用自己的接口翻译成中文；也可以在轻小说文库（Wenku8）按书名查找作品，直接阅读分卷中文正文和插图，无需翻译接口。

## 在阅读中添加书源

**通过订阅选书源（推荐）**

1. 打开「订阅 → 订阅源管理 → ⋮ → 网络导入」，粘贴下面的地址，勾选 **LegadoSource · 书源目录** 并确认：

   ```text
   https://raw.githubusercontent.com/Einck0/LegadoSource/main/subscription/source.json
   ```

2. 返回「订阅」，打开刚添加的目录。点进感兴趣的书源，选择「单独导入此书源」；想一次添加多个，打开首条「LegadoSource · 使用与更新」，选择「全部导入仓库书源」。
3. 在弹出的**书源**列表中勾选所需条目并确认。只添加订阅不会安装书源。

**直接导入书源**

在「我的 → 书源管理 → ⋮ → 网络导入」粘贴以下地址，勾选并确认。它打开的是全部书源的选择列表，不是订阅目录：

```text
https://raw.githubusercontent.com/Einck0/LegadoSource/main/sources/all.json
```

也可单独导入 [Kakuyomu](https://raw.githubusercontent.com/Einck0/LegadoSource/main/sources/kakuyomu.json) 或 [轻小说文库 · Wenku8](https://raw.githubusercontent.com/Einck0/LegadoSource/main/sources/wenku8.json)：复制链接到同一「网络导入」入口即可。菜单名称可能因阅读版本而异；网络导入需要能访问 `raw.githubusercontent.com`。

## Kakuyomu：读中文还是日文？

- **读中文：** 默认开启翻译。先打开 **LegadoSource · 书源目录** 的菜单「登录」，填写翻译服务的 `url`、`apiKey` 和 `model`。`maxChars` 控制每次发送的字符数，留空为 2000。即使直接导入了书源，也需先添加订阅才能在这里保存配置；这不是 Kakuyomu 的站点登录。
- **读日文：** 在 Kakuyomu 的书源变量中填写 `{"translateToChinese":false}`，无需配置翻译服务。留空或删除变量会恢复默认翻译。

翻译会把章节正文发送到你指定的接口。预加载、下载、重试和手动刷新都可能产生费用；更改设置不会自动重译已有缓存，只想重读一章时请选择「刷新当前章节」。请确认作品授权允许向该接口发送正文，仅向可信规则提供密钥。详见[翻译设置与费用](docs/translation.md)。

## 更新已添加的内容

| 你想做什么 | 在阅读中怎样操作 |
| --- | --- |
| 查看仓库新收录或变更的书源 | 打开订阅并刷新**目录列表**。这不会改动已安装的书源，也不会删除本地书源。 |
| 更新正在用的书源 | 打开对应条目，点「单独导入此书源」，勾选并确认替换；直接导入的用户也可再次使用书源地址。 |
| 更新订阅规则本身 | 在首条「使用与更新」点「更新本订阅规则」，勾选订阅并确认。返回订阅列表，重新打开目录并刷新。无需删除订阅或重新填写翻译配置。 |

书源仅供个人阅读，不提供作品内容或站点账号，也不绕过付费、登录或访问限制。请遵守站点条款与作品授权。Wenku8 的站点说明见 [Wenku8 使用说明](docs/wenku8.md)。

## 维护

独立书源维护在 [`sources/`](sources/)（不含 `all.json`），订阅页面由 [`scripts/build-bundle.py`](scripts/build-bundle.py) 生成。相关改动进入 `main` 后，GitHub Actions 运行测试并更新集合与订阅文件，不需要手工同步副本。订阅格式、稳定标识及导入机制见[订阅实现说明](docs/subscription.md)。

本地检查需要 Python 3.12、Git 和 Node.js，无需站点账号或翻译密钥：

```bash
python3.12 -m unittest discover -s tests -v
python3.12 scripts/build-bundle.py
git diff --check
```
