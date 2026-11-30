# LegadoSource · 阅读书源集合

本仓库集中维护 Legado（阅读）的独立书源 JSON。每个文件均可单独下载或通过 raw URL 导入；暂不生成会复制书源数据的合并 JSON，避免维护多份内容造成分叉。

## 书源索引

| 书源 | 类型 | JSON / 直接导入 | 状态 |
| --- | --- | --- | --- |
| MangaHub | 漫画（`bookSourceType: 2`） | [`mangahub.json`](https://raw.githubusercontent.com/Einck0/LegadoSource/main/mangahub.json) | 搜索、详情、目录和漫画页图片规则根据公开页面样本核对；未在 Legado 客户端实测 |
| kakuyomu | 小说（`bookSourceType: 0`） | [`sources/kakuyomu.json`](https://raw.githubusercontent.com/Einck0/LegadoSource/main/sources/kakuyomu.json) | 草稿；尚未完成客户端导入、登录与阅读验证 |

Legado 中可从对应 raw 链接下载/导入单个 JSON。MangaHub 保留原来的根路径 `mangahub.json`，所以既有直接 raw 导入 URL 不变；新增书源放入 `sources/`，目前无需聚合文件。

## 目录

```text
.
├── README.md
├── mangahub.json          # 保留旧仓库根路径，继续作为 MangaHub 唯一维护副本
└── sources/
    └── kakuyomu.json      # 新迁入书源
```

## 迁移说明

仓库沿用原 MangaHub 仓库与历史，未合并 Git 历史，也未删除、归档或重命名其他仓库。Kakuyomu 从 [`Einck0/legado-book-sources`](https://github.com/Einck0/legado-book-sources) 迁入；原始 [raw JSON 导入链接](https://raw.githubusercontent.com/Einck0/legado-book-sources/main/sources/kakuyomu.json) 仍保留，供已有链接使用。本仓库的 `sources/kakuyomu.json` 是后续集中维护入口；旧链接作为迁移时的来源快照，不承诺与本仓库未来更新同步。迁移时保持 Kakuyomu 书源 JSON 内容与来源仓库当前版一致。

## 维护与使用提示

- 新增书源优先采用“一源一个 JSON”的独立文件；新增后同时更新本索引和导入状态。
- 若为了兼容现有 raw URL 必须保留根路径文件，应把该文件定为唯一维护副本，不再在新路径复制一份。
- 书源规则依赖目标网站页面结构，页面样本核对不等于 Legado 客户端导入或真实阅读验证；状态应如实区分。
- 使用前请自行确认网站服务条款与作品授权。官方登录不等于网站授权自动访问；不要绕过付费、登录限制、验证码或风控，也不要批量下载或转载作品内容。
