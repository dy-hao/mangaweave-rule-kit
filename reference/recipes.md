# 常见写法与场景

本文是「照着改」的配方集。字段语义见 [schema.md](schema.md)，
函数和占位符见 [selectors.md](selectors.md)。

---

## 1. 标准工作流

1. 浏览器打开目标列表页、详情页、章节页；
2. 各保存一份 HTML 到本地 `samples/`（`Ctrl+S` 或 `curl`）；
3. 复制 `examples/demo.siterule.json` 作为骨架；
4. 改 `site.name` / `site.domain` / `site.indexUrl`；
5. 依次填 `indexRule` → `detailRule` → `chapterRule` → `galleryRule`；
6. 每填一段就跑一次校验：

```bash
python scripts/validate_rule.py my.siterule.json \
  --page list=samples/list.html \
  --page detail=samples/detail.html \
  --page gallery=samples/chapter.html
```

7. 无 error 后导入 App，逐屏看真实效果。

保存样本时最好同时保存第 2 页列表和一张二级页，方便验证分页与二级页规则。

---

## 2. 列表段

### 2.1 标准网格 / 列表

```json
"indexRule": {
  "item":  { "selector": ".comic-card" },
  "title": { "selector": ".title a", "function": "text" },
  "cover": { "selector": "img", "function": "attr", "param": "data-src,src" },
  "url":   { "selector": ".title a", "function": "attr", "param": "href" }
}
```

判断 `item` 的简单方法：在浏览器 Console 里执行

```js
document.querySelectorAll(".comic-card").length
```

数量等于页面上作品数，就是对的。

### 2.2 列表项是 `<li>`，标题和封面在不同子节点

```json
"item":  { "selector": "ul.list > li" },
"title": { "selector": "h3 a", "function": "text" },
"cover": { "selector": "div.thumb img", "function": "attr", "param": "data-original" },
"url":   { "selector": "h3 a", "function": "attr", "param": "href" }
```

### 2.3 列表数据在内联 JSON 里

页面把数据塞进 `<script id="__NEXT_DATA__">` 或 `window.__INITIAL_STATE__`：

```json
"indexRule": {
  "text":  { "selector": "script#__NEXT_DATA__", "function": "text" },
  "item":  { "selector": "$.props.pageProps.comics" },
  "title": { "selector": "$.title" },
  "cover": { "selector": "$.cover" },
  "url":   { "selector": "$.url" }
}
```

`text` 会先把脚本文本取出来，再在文本上按 JSONPath 解析。

### 2.4 列表分页

```json
"indexUrl": "https://www.example.com/list-{page:1}.html"
```

- 第 1 页 `list-1.html`，第 2 页 `list-2.html`；
- 有些站是 `/page/2/`，写 `"https://www.example.com/page/{page:1}/"`；
- 有些站首页不带页码，第二页才开始带：`"https://www.example.com/list/{pageFormat:{page:1}}"`；
- 只有 1 页的站不要写页占位符。

### 2.5 最新更新与列表不同结构

如果 `latestUrl` 和 `indexUrl` 共用 `indexRule` 但结构不同，优先把 `latestUrl` 指向
结构最稳定、可分页的那个入口；确实需要两套规则时，用 `searchRule` 之外的
`listRules` / `pages` 兼容，但普通源不建议复杂化。

---

## 3. 详情段

### 3.1 标准详情页

```json
"detailRule": {
  "title":       { "selector": "h1.title" },
  "author":      { "selector": ".author" },
  "cover":       { "selector": ".cover img", "function": "attr", "param": "data-src" },
  "description": { "selector": ".description" },
  "chapterRule": {
    "item":  { "selector": "#chapters li" },
    "title": { "selector": "a", "function": "text" },
    "url":   { "selector": "a", "function": "attr", "param": "href" }
  }
}
```

校验脚本会打印前 3 章的标题和地址；地址为空说明选择器没指向 `<a>` 或 `param` 不对。

### 3.2 章节在二级目录页

详情页只有一个「查看目录」按钮：

```json
"detailRule": {
  "title": { "selector": "h1" },
  "photoAlbumLink": { "selector": "a.catalog-link", "function": "attr", "param": "href" },
  "chapterRule": {
    "item":  { "selector": ".catalog-list li" },
    "title": { "selector": "a", "function": "text" },
    "url":   { "selector": "a", "function": "attr", "param": "href" }
  }
}
```

引擎会先抓详情页，再抓 `photoAlbumLink` 指向的页面，并在二级页上应用 `chapterRule`。

### 3.3 章节由接口返回

详情页 HTML 里没有章节节点，或章节列表是异步接口：

```json
"detailRule": {
  "title": { "selector": "h1" }
},
"ext": {
  "chapterApi": {
    "idSelector": "#book", "idAttr": "data-id", "idRegex": "(\\d+)",
    "url": "https://www.example.com/api/book/{id}",
    "items": "$.data.chapters",
    "title": "$.title",
    "chapterUrl": "https://www.example.com/read/{id}/{cid}"
  }
}
```

`chapterApi.url` 存在时，`chapterRule.item` 可以不写。校验脚本会提示「章节由接口获取，
静态样本里没有章节 DOM」，这是正常的。

`chapterApi` 的 `items` / `title` / `chapterSlug` / `chapterId` / `desc` / `pageItems` /
`pageOrder` 用的是 App 的简化 JSONPath，**只支持 `$.a.b[0].c`（点号取键 + 非负数字下标）**，
不支持 `[*]`、`*` 通配键、`?()` 过滤、`[a:b]` 切片、`..` 递归、`[a,b]` 并集、负数/非数字下标。
这些字段读不到时 App 会静默失败（典型表现是详情页「共 0 话」），导入时也看不到提示；
`validate_rule.py` 和 App 导入 / 编辑会给出 warning。注意：`indexRule` / `searchRule` /
`galleryRule.selector` 走 Jayway JSONPath，仍可正常使用 `[*]`。

错误示例（字段应直接指向数组，引擎会自动逐项遍历）：

```json
"items": "$.results.list[*]"
```

正确示例：

```json
"items": "$.results.list",
"title": "$.attributes.title",
"pageItems": "$.data.info.images.images",
"pageOrder": "$.data.info.images.order"
```

### 3.4 章节标题只有「第 N 话」

```json
"title": { "selector": "a", "function": "text" }
```

如果标题为空，引擎会兜底成「第 N 话」；但更建议把标题选择器写对。

---

## 4. 阅读段

### 4.1 一页一张图，一话一页

```json
"galleryRule": {
  "item":  { "selector": "#reader img" },
  "image": { "selector": "this", "function": "attr", "param": "src,data-src" }
}
```

### 4.2 一页多张图

```json
"galleryRule": {
  "item":  { "selector": ".page img" },
  "image": { "selector": "this", "function": "attr", "param": "data-src" }
}
```

`item` 命中几张图，阅读器就按顺序显示几张。

### 4.3 整页只有一张大图

```json
"galleryRule": {
  "image": { "selector": "main img.viewer", "function": "attr", "param": "src" }
}
```

不写 `item` 时，`image` 直接作用于页面根节点。

### 4.4 一话多页：URL 有规律

```json
"galleryRule": {
  "item":  { "selector": "#reader img" },
  "image": { "selector": "this", "function": "attr", "param": "src" },
  "chapterPageUrl": "https://www.example.com/read/{chapterSlug}/p{page:2}.html",
  "totalPages": {
    "selector": ".page-count",
    "function": "text",
    "regex": "/\\s*(\\d+)",
    "replacement": "$1"
  }
}
```

- 第 1 页用章节原始地址；
- 模板从第 2 页开始展开；
- `totalPages` 读到后可以并发抓后续页；读不到也能按模板串行翻；
- **只写 `totalPages` 不写模板 = 仍然只有第 1 页**。

### 4.5 一话多页：URL 形态不统一

同一源下番外、不同目录的章节 URL 形态不同：

```json
"chapterPageUrls": [
  { "match": "/special/", "url": "https://www.example.com/special/{chapterSlug}/{page:2}" },
  { "match": "",           "url": "https://www.example.com/read/{chapterSlug}/p{page:2}.html" }
]
```

- `match` 是章节 URL 的正则；
- 先匹配有 `match` 的项，再退到 `match` 为空的兜底项；
- 都没命中时才用 `chapterPageUrl`。

### 4.6 一话多页：页面上有「下一页」

```json
"galleryRule": {
  "item":  { "selector": "#reader img" },
  "image": { "selector": "this", "function": "attr", "param": "src" },
  "nextPage": { "selector": "a.next-page", "function": "attr", "param": "href" }
}
```

第 1 页解析当前页，之后每页都按 `nextPage` 找下一页。没有「下一页」链接时停止。

### 4.7 图片在二级页

章节页只列缩略条目，大图在每个条目的二级页：

```json
"galleryRule": {
  "item":  { "selector": ".thumb-list a" },
  "secondLevelPageUrl": { "selector": "this", "function": "attr", "param": "href" },
  "image": { "selector": "#viewer img", "function": "attr", "param": "src" }
}
```

引擎会先对每个 `item` 取二级页地址，抓取后在二级页应用 `image`。

### 4.8 图集：从首图推导整组地址

图片是 `1.webp`、`2.webp` … 这种连续编号：

```json
"galleryRule": {
  "image": { "selector": "main img", "function": "attr", "param": "src" },
  "imageSequence": {
    "totalCount": 24,
    "regex": "/1\\.webp$",
    "replacement": "/{page:1}.webp",
    "start": 1
  }
}
```

也可以把 `totalCount` 换成 `total` 选择器，从页面上读总张数。
总张数明显超过阅读页合理范围时，不要用这个规则。

### 4.9 图片是 JS 动态生成 / blob

判定信号：

- HTML 里只有章节骨架，另有 `<script>var params='<密文>'`；
- 页面加载 `crypto-js`，用 `XMLHttpRequest` 下载后 `URL.createObjectURL`；
- 渲染后 `<img src="blob:https://...">`。

规则写法：

```json
"flags": ["jsNeededGallery", "scrollGallery"],
"galleryRule": {
  "item":  { "selector": "div.chapter-images img" },
  "image": { "selector": "this", "function": "attr", "param": "src" }
}
```

不要自己写解密函数，交给页面 JS；规则只取渲染后的 `src`。

### 4.10 懒加载：取 `src` 还是 `data-src`

经验：

1. DOM 里 `src` 与 `data-src` 不同，且 `src` 随页变化 → 优先 `src`；
2. `src` 是 `loading.svg` / 空白占位 → 取 `data-src`；
3. 多个属性写 `"param": "src,data-src"`，引擎会跳过占位值；
4. 取到的 URL 只差 `uk` / `token` / `t` 这类 query → 很可能是占位图，
   必须下载图片比内容哈希，不能只数页数。

---

## 5. 镜像

```json
"mirrors": ["m2.example.com", "m3.example.com"]
```

- 只写主机名；
- 路径结构必须一致；
- 主域 403 / 429 / 5xx / 连接失败才回退；404 / 410 不回退；
- 自检时逐个访问镜像，确认同一路径能打开；
- 跨路径结构（`/comic/x` ↔ `/manhua/x`）不能放 `mirrors`。

---

## 6. 登录、Cookie 与反爬

### 6.1 静态 Cookie

```json
"headers": {
  "user-agent": "Mozilla/5.0 ...",
  "cookie": "sessionid=...; night=0"
}
```

- 只放**静态** Cookie，不要写账号密码；
- Cookie 过期后规则会失效，需要用户自己更新；
- 站点只认手机端时，加 `"user-agent": "<移动 UA>"` 或 `flags: ["userAgentMobile"]`。

### 6.2 页面级不同请求头

```json
"indexRule":  { "headers": { "user-agent": "<桌面 UA>" }, "...": "..." },
"galleryRule": { "headers": { "user-agent": "<移动 UA>", "referer": "https://www.example.com/" }, "...": "..." }
```

规则级 headers 覆盖 `site.headers`，只作用于对应页面。

### 6.3 图片防盗链

```json
"ext": {
  "imageHeaders": {
    "referer": "https://www.example.com/",
    "user-agent": "Mozilla/5.0 ..."
  }
}
```

图片 403 先补 Referer；补了仍 404 就是内容不存在。

### 6.4 Cloudflare / JS 挑战

- 出现 `Just a moment...`、`cf-challenge`、`Verifying you are human`；
- 先试 `jsNeeded<tag>`，让 WebView 跑完脚本；
- 真人能过、App 也能过；滑块 / 图形码 / Turnstile 需要交互时，规则不支持；
- 返回 200 也可能是挑战页，不要只看状态码。

### 6.5 TLS 指纹

- 脚本或 curl 能通、App 返回 403 / 连接重置；
- 这不是选择器问题，改 UA 也没用；
- 对应页面加 `jsNeeded<tag>` 走 WebView；
- 图片可试 `"http1Only": true`（只影响图片请求）。

---

## 7. WebView 渲染型

```json
"flags": ["jsNeededList", "jsNeededDetail", "jsNeededGallery", "scrollGallery"]
```

- 能静态解就不要开渲染；单页渲染最长约 35 秒；
- 列表 / 详情渲染只看 DOM，图片渲染还要等 `src` 从占位符变成真实地址；
- 阅读页不要用 `item` 选择器作为「渲染完成」条件（图片节点一开始就在 DOM 里），
  所以图片站通常要配合 `scrollGallery` 和 App 实机验收；
- `blob:` 图必须渲染 + 滚动。

---

## 8. 分类

### 8.1 动态分类总览

```json
"category": {
  "url": "https://www.example.com/categories",
  "rule": {
    "item":  { "selector": ".category-list a" },
    "title": { "selector": "this", "function": "text" },
    "url":   { "selector": "this", "function": "attr", "param": "href" }
  },
  "listUrl": "https://www.example.com/category/{urlPath:3}/page/{page:1}"
}
```

- `category.url` 是分类总览；带 `{page:1}` 时分类索引自身可翻页；
- `category.rule` 解析分类项；
- `category.listUrl` 是进入分类后作品列表的第 2 页起模板，必须含 `{page:1}`；
- 第 1 页直接请求分类项自己的地址。

### 8.2 静态分类

站点导航由 JS 生成、选择器抓不到时：

```json
"category": {
  "items": [
    { "title": "奇幻", "url": "https://www.example.com/tag/fantasy/page/{page:1}" },
    { "title": "恋爱", "url": "https://www.example.com/tag/romance/page/{page:1}" }
  ]
}
```

- 每项 `url` 自带 `{page:1}` 才能无限下滑；
- 不请求分类总览，第 1 页直接请求每项地址；
- 分类要尽量全量，不要只挑一两个。

### 8.3 没有分类

规则不写 `category`，App 不显示筛选入口，只保留最新更新。
交付说明里写清「站点确实没有可翻页的分类」，不要硬造。

---

## 9. 搜索

```json
"searchUrl": "https://www.example.com/search?q={keyword:}&page={page:1}",
"searchRule": {
  "item":  { "selector": ".search-result" },
  "title": { "selector": ".title", "function": "text" },
  "cover": { "selector": "img", "function": "attr", "param": "data-src" },
  "url":   { "selector": "a", "function": "attr", "param": "href" }
}
```

- `searchUrl` 必须含 `{keyword:}`；
- 有分页时带 `{page:1}`；
- 结果页结构与列表页不同时单独写 `searchRule`，不要回退 `indexRule`；
- 需要不同 UA 时写 `searchRule.headers`；
- 站点没有搜索 / 需要验证码 / POST + 验证码时，不要写永远空结果的 `searchUrl`，
  改在 `ext.searchUnavailable` 写原因。

需要先取令牌的站点：

```json
"searchPrepare": {
  "url": "https://www.example.com/search",
  "params": {
    "code": { "selector": "#code", "function": "attr", "param": "value" }
  }
},
"searchUrl": "https://www.example.com/search?code={code}&q={keyword:}"
```

---

## 10. 编码

老站常见 GBK / Big5：

```json
"flags": ["gbkCharsetList", "gbkCharsetDetail", "gbkCharsetGallery"]
```

或：

```json
"flags": ["big5CharsetList", "big5CharsetDetail"]
```

搜索 URL 需要 GBK 编码时加 `gbkUrlEncodingAll`。

---

## 11. 结构同构的站点

有些站点使用同一套 CMS / 主题，DOM 结构高度相似，例如：

- 列表项统一是 `.item-detail`；
- 详情标题统一是 `.post-title h1`；
- 章节项统一是 `li.chapter-item`；
- 阅读图统一是 `img.reader-image`。

遇到这类站点，可以先用一套通用选择器试，但**必须逐项核对**：

1. 详情页 HTML 里是否真的有章节 `li`；有些站的章节是异步接口拉的，
   静态规则拿不到，只能放弃或走接口；
2. 阅读图的 `src` 是否是占位图，真实地址是否在 `data-src`；
3. 分页路径是否统一，第 2 页是否真的不同；
4. 封面是否是站点通用占位图（占位图不影响标题/链接可用）。

不要因为「结构像」就直接交付，必须以样本命中数为准。

---

## 12. 调试技巧

- 保存样本：
  `curl -L -A "Mozilla/5.0 ..." -o samples/list.html "https://www.example.com/list-1.html"`
- 浏览器 Console 数节点：`document.querySelectorAll("选择器").length`
- 查看源代码搜索标题：搜不到 → JS 注入；
- 检查图片属性：`document.querySelector("#reader img").outerHTML`
- 对比第 1 页和第 2 页图片：下载后算 SHA-256，四个哈希必须不同；
- 设备能打开、App 打不开：先怀疑 TLS 指纹 / UA / Referer，不要先改选择器。

---

## 13. 一个完整的最小示例

```json
{
  "schemaVersion": 1,
  "site": {
    "name": "Example Manga",
    "domain": "www.example.com",
    "indexUrl": "https://www.example.com/list-{page:1}.html",
    "indexRule": {
      "item":  { "selector": ".card" },
      "title": { "selector": ".title a", "function": "text" },
      "cover": { "selector": "img", "function": "attr", "param": "data-src,src" },
      "url":   { "selector": ".title a", "function": "attr", "param": "href" }
    },
    "detailRule": {
      "title":  { "selector": "h1" },
      "author": { "selector": ".author" },
      "chapterRule": {
        "item":  { "selector": "#chapters li" },
        "title": { "selector": "a", "function": "text" },
        "url":   { "selector": "a", "function": "attr", "param": "href" }
      }
    },
    "galleryRule": {
      "item":  { "selector": "#reader img" },
      "image": { "selector": "this", "function": "attr", "param": "src,data-src" }
    },
    "ext": {
      "searchUnavailable": "站点没有站内搜索，请从列表浏览。"
    }
  }
}
```
