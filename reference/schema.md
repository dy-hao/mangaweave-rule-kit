# 规则字段说明（schemaVersion 1）

规则文件的推荐形态：

```json
{
  "schemaVersion": 1,
  "site": { ... }
}
```

为了兼容旧规则，解析器也接受「根对象直接就是 site」的写法；新规则统一写外层 `site`。

字段全部可空，缺省时用默认值；但下面标了 **必填** 的字段缺失会导致源不可用。

---

## 1. 顶层

| 字段 | 类型 | 必填 | 说明 |
| --- | --- | --- | --- |
| `schemaVersion` | int | 否 | 默认 1；当前工具按 1 校验 |
| `site` | object | 是 | 站点定义，见下 |

---

## 2. `site` 通用字段

| 字段 | 类型 | 必填 | 说明 |
| --- | --- | --- | --- |
| `name` | string | 是 | App 里显示的源名称 |
| `domain` | string | 建议 | 主机名，例如 `www.example.com`；不带协议和路径。相对链接补全、镜像判断会用到 |
| `displayMode` | string | 否 | 展示模式，现有示例统一写 `"collection"`；引擎当前不靠它分支 |
| `indexUrl` | string | 是 | 列表入口，可含 `{page:1}` / `{offset:0:20}` |
| `latestUrl` | string | 否 | 「最新更新」入口；缺省回退 `indexUrl`。若它不带 `{page}` 而 `indexUrl` 带，翻页会回退 `indexUrl` |
| `detailUrl` | string | 否 | 详情地址模板；列表项只有 `idCode` 没有 URL 时，用它拼详情地址 |
| `searchUrl` | string | 否 | 搜索地址，必须含 `{keyword:}`；没有站内搜索时不要写 |
| `mirrors` | string[] | 否 | 镜像主机名数组，只换域名、路径不变；主域 403/429/5xx/连接失败时回退 |
| `searchRule` | ListRule | 否 | 搜索结果页的列表规则；缺省回退 `indexRule` |
| `searchPrepare` | object | 否 | 搜索前先访问一页取令牌，见 §11 |
| `headers` | object | 否 | 全站请求头，例如 `user-agent`、`accept-language`、`cookie` |
| `http1Only` | bool | 否 | 只对**图片**请求强制 HTTP/1.1；页面请求不受影响 |
| `indexRule` | ListRule | 是* | 列表解析规则；*若写了 `listRules` / `seriesRules`，可取第一个兜底 |
| `listRules` | ListRule[] | 否 | 多套列表规则；当前引擎只取第一个，主要兼容旧规则 |
| `seriesRules` | ListRule[] | 否 | 同上 |
| `category` | object | 否 | 源内分类，见 §7 |
| `detailRule` | DetailRule | 是 | 详情解析规则 |
| `galleryRule` | GalleryRule | 是* | 阅读解析规则；*若 `ext.chapterApi.pageApi` 存在，可由接口取图 |
| `pages` | object[] | 否 | 多页规则覆盖；每一项按页覆盖 `site` 字段（高级用法） |
| `flags` | string[] / object | 否 | 页面渲染、编码、POST 等开关，见 §10 |
| `ext` | object | 否 | 扩展字段，见 §9 |
| `galleryUrl` | string | 否 | 旧字段；当前规则模型保留但引擎未使用，新规则不要依赖 |

### 页面级 headers

`ListRule` / `DetailRule` / `GalleryRule` / `CategoryDef.listRule` 都有 `headers` 字段。
规则级 headers 覆盖 `site.headers`，只作用于对应页面。常见用途：

- 列表要求桌面 UA、阅读页要求手机 UA；
- 阅读页需要额外 `referer`；
- 搜索结果页需要不同 Cookie。

---

## 3. 选择器对象 `SelectorDef`

所有字段（`item`、`title`、`cover`、`image` 等）的值都是同一个五参数对象：

```json
{
  "selector": "CSS 或 $JSONPath",
  "function": "text",
  "param": "href",
  "regex": "/(\\d+)",
  "replacement": "$1"
}
```

| 字段 | 类型 | 说明 |
| --- | --- | --- |
| `selector` | string | CSS 选择器；`this` 表示当前列表项；`$` 开头按 JSONPath 解析 |
| `function` | string | 取值方式；默认 `text`。可用 `.` 串后处理，用 `,` 写多方案 |
| `param` | string | `attr` 的属性名；多个属性用英文逗号分隔，按顺序取第一个非空 |
| `regex` | string | 对取值再做一次正则匹配 |
| `replacement` | string | 正则替换模板，默认 `$1`；含 `{source:}` 时不匹配就保留原值 |

CSS 细节、函数列表和 JSONPath 写法见 [selectors.md](selectors.md)。

---

## 4. `ListRule`（列表 / 搜索结果 / 分类列表共用）

| 字段 | 类型 | 说明 |
| --- | --- | --- |
| `item` | SelectorDef | **必填**。选中每一部作品的容器 |
| `title` | SelectorDef | 标题；缺省回退 `name` |
| `name` | SelectorDef | 标题别名 |
| `cover` | SelectorDef | 封面；缺省回退 `thumbnail` |
| `thumbnail` | SelectorDef | 封面别名 |
| `url` | SelectorDef | 详情链接；缺省回退 `link` |
| `link` | SelectorDef | 详情链接别名 |
| `idCode` | SelectorDef | 站点内部 id；没有 `url` 时可用 `detailUrl` 拼详情地址 |
| `author` | SelectorDef | 作者 / 上传者（可选） |
| `category` | SelectorDef | 分类文本（可选） |
| `rating` | SelectorDef | 评分（可选） |
| `published` | SelectorDef | 更新时间（可选） |
| `status` | SelectorDef | 状态（可选） |
| `totalImages` | SelectorDef | 图片总数（可选） |
| `text` | SelectorDef | 先把页面某段文本/JSON 取出来，再在该文本上重新解析（高级） |
| `headers` | object | 该页面专用请求头 |

最少要能取到「标题 + 详情链接」；只有标题没有链接时列表点不进详情。

---

## 5. `DetailRule`

| 字段 | 类型 | 说明 |
| --- | --- | --- |
| `title` | SelectorDef | 作品标题；缺省回退 `name` |
| `name` | SelectorDef | 标题别名 |
| `cover` | SelectorDef | 封面；缺省回退 `thumbnail` |
| `thumbnail` | SelectorDef | 封面别名 |
| `author` | SelectorDef | 作者 |
| `category` | SelectorDef | 分类 / 题材 |
| `description` | SelectorDef | 简介 |
| `status` | SelectorDef | 连载状态 |
| `photoAlbumLink` | SelectorDef | 章节在二级目录页时，指向该页的链接 |
| `chapterRule` | ChapterRule | 章节列表，见 §6 |
| `tagRule` | ChapterRule | 标签列表（用 `title` 取标签文本） |
| `totalImages` | SelectorDef | 图片总数（可选） |
| `headers` | object | 详情页专用请求头 |

`photoAlbumLink` 的用法：详情页只显示简介和一个「查看目录」入口时，把入口地址交给它；
引擎会抓二级页，并在二级页上应用 `chapterRule`。

> 旧版技能文档里的 `detailRule.chapterPageUrl`（章节目录翻页）在当前规则模型中没有对应字段。
> 遇到目录分页的站点，优先用 `ext.chapterApi`，或直接请求目录页；不要假设它一定生效。

---

## 6. `ChapterRule`

| 字段 | 类型 | 说明 |
| --- | --- | --- |
| `item` | SelectorDef | **必填**。选中每一话的容器 |
| `title` | SelectorDef | 章节标题；缺省回退 `name` |
| `name` | SelectorDef | 标题别名 |
| `url` | SelectorDef | 章节地址；缺省回退 `link` |
| `link` | SelectorDef | 地址别名 |
| `idCode` | SelectorDef | 章节 id（可选） |
| `datetime` | SelectorDef | 更新时间（可选） |

章节 `url` 取不到时，阅读器打不开；这是「有章节但点不进去」的第一排查项。

---

## 7. `CategoryDef`（源内分类）

| 字段 | 类型 | 说明 |
| --- | --- | --- |
| `url` | string | 分类总览页；可含 `{page:1}`，表示分类索引本身可翻页 |
| `pageUrl` | string | 分类索引第 2 页起的模板；`url` 不带页占位符时用 |
| `rule` | ListRule | 分类项解析；`item` 选分类节点，`title`/`name` 取名称，`url`/`link` 取地址 |
| `items` | object[] | 静态分类列表；每项 `{title, url}`，`url` 可自带 `{page:1}` |
| `listUrl` | string | 分类下作品列表第 2 页起的模板，必须含 `{page:1}` |
| `listRule` | ListRule | 分类列表解析；缺省回退 `indexRule` |

- `items` 与 `url + rule` 二选一：导航是静态的就写 `items`，是 HTML 能解析的就写 `url + rule`；
- 静态 `items[].url` 里带 `{page:1}` 时，分类内可无限下滑；
- 只写 `items` 不发分类总览请求；第 1 页直接请求每项自己的地址；
- 没有分类的站点不要硬造分类；App 不显示筛选入口即可。

---

## 8. `GalleryRule`

| 字段 | 类型 | 说明 |
| --- | --- | --- |
| `item` | SelectorDef | 图片 / 图片容器；单图规则可省略 |
| `image` | SelectorDef | **必填**（接口取图除外）。图片地址 |
| `totalPages` | SelectorDef | 总页数（如 `1/27` 里的 27）；只声明，不驱动翻页 |
| `chapterPageUrl` | string | 章内分页模板，第 2 页起；支持 `{chapterSlug}` / `{chapterUrl}` / `{page:N}` |
| `chapterPageUrls` | array | 多条章内分页模板：`{match: 正则, url: 模板}`，按章节 URL 选 |
| `nextPage` | SelectorDef | 章内「下一页」链接选择器；与模板二选一 |
| `secondLevelPageUrl` | SelectorDef | 图片在二级页：每个条目先取二级页地址，再在该页应用 `image` |
| `imageSequence` | object | 图集：从首图推导整组地址，见下 |
| `headers` | object | 阅读页专用请求头 |

章内分页语义：

- 第 1 页永远请求章节原始地址；
- `chapterPageUrl` / `chapterPageUrls[].url` 只负责第 2 页起，`{page:2}` 表示从 2 开始；
- `chapterPageUrls` 先按 `match` 匹配章节 URL，再退到 `match` 为空的兜底项，最后才用 `chapterPageUrl`；
- `totalPages` 只用于提前终止和进度显示；只写它不会自动生成第 2 页；
- 单话最多 200 页 / 4000 图；页 404/410、空页、重复页都视为结束。

`imageSequence`：

| 字段 | 类型 | 说明 |
| --- | --- | --- |
| `total` | SelectorDef | 从当前页读总张数 |
| `totalCount` | int | 直接写死总张数 |
| `regex` | string | 匹配首图地址，例如 `/1\.webp$` |
| `replacement` | string | 替换模板，可含 `{page:1}`，例如 `/{page:1}.webp` |
| `start` | int | 起始序号，默认 1 |

---

## 9. `ext`

| 字段 | 类型 | 说明 |
| --- | --- | --- |
| `note` | string | 备注，不参与解析 |
| `imageHeaders` | object | 只给图片请求用的头，常见 `referer`、`user-agent` |
| `searchUnavailable` | string | 站点确实没有可用搜索时，写明原因；App 会据此标注「不支持搜索」 |
| `requiresProxy` | bool | 提示该源在网络受限时需要代理；App 可据此分组 |
| `chapterApi` | object | 章节 / 图片由 JSON 接口返回时使用，见 §12 |
| `id` / `version` / `createdAt` | - | 元数据，不影响解析 |
| `mirrors` / `rateLimitMs` | - | 旧字段；当前引擎镜像只看 `site.mirrors`，不要用 `ext.mirrors` |

---

## 10. `flags`

```json
"flags": ["jsNeededList", "jsNeededGallery", "scrollGallery"]
```

也接受对象形式：`{"jsNeededList": true}`。

| flag | 作用 |
| --- | --- |
| `jsNeededAll` | 所有页面交给 WebView 渲染 |
| `jsNeededList` / `jsNeededLatest` / `jsNeededSearch` | 列表 / 最新 / 搜索页渲染 |
| `jsNeededCategory` / `jsNeededCategoryList` | 分类总览 / 分类列表渲染 |
| `jsNeededDetail` | 详情页渲染 |
| `jsNeededGallery` | 阅读页渲染 |
| `scrollList` / `scrollDetail` / `scrollGallery` / `scrollSearch` | 渲染时滚动触发懒加载 |
| `postList` / `postDetail` / `postGallery` / `postSearch` | 强制 POST；URL 的 query 会转成表单 body |
| `gbkCharsetList` / `gbkCharsetDetail` / `gbkCharsetGallery` … | 指定页面编码 GBK（老中文站） |
| `big5CharsetList` / `big5CharsetDetail` / `big5CharsetGallery` … | 指定页面编码 Big5（老繁体站） |
| `gbkUrlEncodingAll` | URL 非 ASCII 部分按 GBK 百分号编码（老站搜索） |
| `userAgentMobile` | 没写 UA 时补移动 UA |

注意：

- `scrollAll` 无效，必须写带页面类型的 `scroll<tag>`；
- `http1Only` 不是 flag，是 `site.http1Only: true`；
- 渲染单页最长约 35 秒，能静态解就不要开 `jsNeededAll`。

---

## 11. `searchPrepare`

搜索前需要先访问一个页面拿令牌时使用：

```json
"searchPrepare": {
  "url": "https://www.example.com/search",
  "headers": { "user-agent": "..." },
  "params": {
    "code": { "selector": "#search-code", "function": "attr", "param": "value" },
    "hash": { "selector": "input[name=hash]", "function": "attr", "param": "value" }
  }
}
```

提取出的变量以 `{code}` / `{hash}` 的形式注入 `searchUrl`。

---

## 12. `ext.chapterApi`

列表 / 详情是静态 HTML，但章节或图片由异步 JSON 接口返回时使用。

| 字段 | 类型 | 说明 |
| --- | --- | --- |
| `idSelector` | string | 从详情页取作品 id 的 CSS 选择器 |
| `idAttr` | string | 取哪个属性，默认 `data-mid` |
| `idRegex` | string | 对属性值再提取一次，例如 `(\d+)` |
| `url` | string | 章节列表接口模板，支持 `{id}` / `{origin}` / `{domain}` / `{slug}` |
| `items` | string | 章节数组的 JSONPath，例如 `$.data.chapters` |
| `title` | string | 章节标题，相对单个章节对象，例如 `$.attributes.title` |
| `chapterId` | string | 章节 id，相对章节对象 |
| `chapterSlug` | string | 章节 slug，相对章节对象 |
| `chapterUrl` | string | 章节完整地址模板，可用 `{origin}` / `{slug}` / `{chapterSlug}` / `{id}` / `{cid}` |
| `desc` | string | 作品简介，相对根节点 |
| `pageApi` | string | 图片接口模板，可用 `{mid}` / `{cid}` / `{origin}`；章节 URL 必须带 `mid` 和 `cid` 查询参数 |
| `pageItems` | string | 图片数组的 JSONPath |
| `pageOrder` | string | 图片页序数组的 JSONPath，指向与 `pageItems` 等长的整数数组；缺省或非法时保持原始顺序 |
| `pageDecoder` | string | 图片数据解码器名（引擎内置，按实际填）；不写表示明文数组 |
| `imageBase` | string | 图片 CDN 前缀；解码结果通常是相对路径 |

`chapterApi.url` 可以替代 `chapterRule.item`；`pageApi` 存在时，章节图片完全由接口决定，
`galleryRule` 可以不写，校验脚本也会跳过静态图片检查。

### `chapterApi` 的 JSONPath 是简化语法

`items` / `title` / `chapterSlug` / `chapterId` / `desc` / `pageItems` / `pageOrder`
由 App 的简化读取器直接取值，**只支持 `$.a.b[0].c` 这种“点号取键 + 非负数字下标”**：

- 不支持 `[*]`、`*` 通配键、`?()` 过滤、`[a:b]` 切片、`..` 递归、`[a,b]` 并集、负数/非数字下标；
- 不支持的写法在 App 里会**静默读不到**（例如章节列表显示「共 0 话」），不会自动遍历或过滤；
- 导入 / 编辑规则时 App 与 `validate_rule.py` 会对这些字段给出 warning，其它用 Jayway JSONPath 的
  `indexRule` / `searchRule` / `galleryRule.selector` 不受此限制，仍可正常使用 `[*]`。

| 写法 | 结果 |
| --- | --- |
| `"items": "$.results.list[*]"` | 错误：读不到数组，章节为 0；应写作 `"items": "$.results.list"`，引擎会逐项遍历 |
| `"items": "$.results.list"` | 正确：字段直接指向数组 |
| `"title": "$.results.list[*].name"` | 错误：不支持在数组上通配；`title` 应相对单个章节对象，例如 `"title": "$.name"` |
| `"desc": "$.a[0].b"` | 正确：点号取键 + 非负数字下标 |
| `"pageItems": "$.data.images[?(@.type=='img')]"` | 错误：不支持过滤；请让字段指向已筛选好的数组或写具体下标 |
| `"pageOrder": "$.data.order"` | 正确：直接指向整数数组 |

---

## 13. 多页覆盖 `site.pages`

少数站点的不同栏目结构差异很大，用 `pages` 按页覆盖：

```json
"pages": [
  { "listRule": { ... } },
  { "listRule": { ... }, "flags": { "jsNeededList": true } }
]
```

- 每一项是一个覆盖对象，合并到 `site` 上；
- `listRule` / `seriesRule` 会写入 `indexRule`；
- `relListRuleIndex` / `relSeriesRuleIndex` 从 `listRules` / `seriesRules` 里选一套；
- `flags` 会与站点 flags 合并；
- 普通用户优先用单套规则，不要为了兼容少数栏目把结构复杂化。

---

## 14. 必填与常见缺失对照

| 缺失字段 | 结果 |
| --- | --- |
| `site.name` | 源没有名字，导入后难识别 |
| `site.indexUrl` | 没有列表，源不可用 |
| `indexRule.item` | 列表 0 条 |
| `detailRule` | 点不进详情 |
| `chapterRule.item` 且无 `chapterApi.url` | 详情没有章节 |
| `galleryRule.image` 且无 `chapterApi.pageApi` | 阅读页没有图片 |
| `site.domain` | 相对地址可能补不全 |
| `searchUrl` 且无 `ext.searchUnavailable` | 搜索能力未说明，聚合搜索界面会提示 |
