# 阅读书源订阅

## 导入与更新

在阅读的「订阅 → 订阅源管理 → 网络导入」粘贴这个固定地址，勾选 **LegadoSource · 书源目录** 并确认：

```text
https://raw.githubusercontent.com/Einck0/LegadoSource/main/subscription/source.json
```

如果已经添加过订阅但刷新失败，可在订阅源管理中用上面的地址重新导入并确认，不必先删除订阅。返回订阅列表，重新打开目录，首页第一条是「LegadoSource · 使用与更新」。

| 你想做什么 | 操作 |
| --- | --- |
| 浏览仓库里的书源 | 打开订阅并刷新目录。刷新只更新列表，不会覆盖已安装的书源。 |
| 添加或更新书源 | 打开书源详情，点「单独导入此书源」；也可在「使用与更新」中选「全部导入仓库书源」。在弹出的书源列表中勾选并确认。 |
| 更新订阅规则 | 在「使用与更新」中点「更新本订阅规则」，在订阅源列表中确认替换。 |

翻译配置仍保存在同一订阅下，不用重新输入。刷新目录不会清除任何已缓存的章节；如果只想重新获取本章，在阅读器里选「刷新当前章节」。开启翻译时，这可能产生 API 费用。参见[翻译设置](translation.md)。

## 仓库怎样生成订阅

- 独立书源维护在 `sources/`，`scripts/build-bundle.py` 从这些文件生成批量导入文件 `sources/all.json`、订阅规则 `subscription/source.json` 和目录数据 `subscription/catalog.json`。目录数据不是单独的导入文件。
- 目录包含 `entries` 列表和空的 `next` 字段。阅读用前者取条目，用后者结束分页并在刷新时移除过期条目。每条详情提供简介、导入链接和 Git 更新记录。
- 变更历史只看 [Git 提交](https://github.com/Einck0/LegadoSource/commits/main/)。阅读用于提示订阅更新的原生 `lastUpdateTime` 自动取生成脚本最近一次 Git 提交的时间，不需手动改号。
- 订阅的 `sourceUrl` 同时标识目录与阅读保存配置的位置，不应随文案或提交变化。文章链接片段用于区分展示内容，避免阅读优先打开同键旧收藏；它不是规则版本，也不影响导入地址。直接打开旧收藏仍会看到收藏时的内容。
- 订阅详情嵌在目录中，文本按阅读解析器的 HTML 转义方式处理。`legado://import/rssSource` 导入订阅规则，`legado://import/bookSource` 导入书源，两者都需要读者确认。这些机制可对照[阅读源码](https://github.com/gedoor/legado/tree/da17bb2bed44f30b12a524c2457e32a20b16fa41)查看。

本地生成及测试命令见 [README](../README.md#维护)。
