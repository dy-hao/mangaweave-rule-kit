# 选择器、函数与 URL 模板

本文描述规则里每个 `SelectorDef` 的实际执行语义，以及 URL 占位符、flags 的用法。
字段含义见 [schema.md](schema.md)。

---

## 1. 选择器对象

```json
{
  "selector": ".card .title a",
  "function": "text.decodeBase64",
  "param": "data-src,src",
  "regex": "/(\\d+)",
  "replacement": "$1"
}
```

执行顺序：

1. 按 `selector` 找到节点（或单个节点）；
2. 按 `function` 取值（默认 `text`）；
3. 按 `regex` + `replacement` 再做一次正则处理。

`function`、`param`、`regex`、`replacement` 都可省略。

---

## 2. CSS 选择器

- 标准 CSS 选择器，例如 `.list li`、`#chapters a`、`img[data-src]`；
- `this` 表示当前列表项 / 当前节点，常用于 `image`、`secondLevelPageUrl`；
- 逗号选择器是**备选语义**：按文档顺序取第一个能产出非空值的节点，
  例如 `.cover img, .thumb img`；
- 不建议用 `:contains()` / `:eq()` 这类扩展：静态解析可能支持，但 WebView 渲染时
  作为等待条件会被忽略；
- 选择器写错时，样本校验会显示 0 命中；从外层容器逐级收窄，不要一上来写整页唯一路径。

### 懒加载属性

`attr` 的 `param` 可以写多个属性，英文逗号分隔：

```json
{ "selector": "img", "function": "attr", "param": "data-src,data-original,src" }
```

引擎按顺序取第一个**非空且不是占位图**的值；如果规则只写了 `src`，引擎还会自动尝试
`data-src`、`data-original`、`data-lazy-src`、`data-echo`、`data-url`、`data-srcset`、`srcset`。

会被跳过的占位值：

- `data:`、`about:`、`javascript:`、`#`、空字符串；
- 文件名含 `placeholder`、`loading`、`lazyload`、`spacer`、`blank.`、`noimage`、
  `no-image`、`transparent.`；
- 常见占位文件：`thumbnail.png`、`default.png`、`loading.gif`、`blank.gif` 等。

注意：如果真实图片文件名本身带 `loading` 之类词根，建议显式写 `param`，避免被误判。

### `srcset`

`srcset` 会取第一个候选地址，并去掉空格后的尺寸描述。图片站常用 `data-srcset`，可以写：

```json
{ "selector": "img", "function": "attr", "param": "data-srcset,srcset" }
```

---

## 3. JSONPath 选择器

`selector` 以 `$` 开头时按 JSONPath 解析，而不是 CSS。适用于 `ext.chapterApi`
或直接请求 JSON 接口的场景。

- `$.data.list`：取字段；
- `$.data.list[*].title`：展开数组；
- `$.a + $.b`：多条路径合并（`+` 是顶层分隔符）；
- `$root.data.list`：从响应根节点取，而不是当前条目作用域；
- 结果始终按数组处理；单个对象取第一个。

示例：

```json
"item":  { "selector": "$.data.items" },
"title": { "selector": "$.title" },
"url":   { "selector": "$.url" }
```

JSONPath 里的 `title` / `url` 是相对**单个数组元素**的路径，不用再写 `$.data.items[*]`。

### 多值替换

如果 JSONPath 一次返回多个值，`replacement` 里的 `$1`、`$2` 会按顺序替换：

```json
{ "selector": "$.data.paths", "replacement": "https://cdn.example.com/$1/$2" }
```

普通 HTML 字段一般不会用到这个行为。

---

## 4. `function` 函数链

### 4.1 组合规则

- `.` 串联：前一步的输出作为后一步的输入，例如 `text.decodeBase64`；
- `,` 多方案：从左到右取第一个非空结果，例如 `text,html`；
- 函数名区分大小写；旧的全小写写法由引擎别名兼容，但新规则统一写驼峰；
- 基础函数 `text` / `html` / `attr` 应放在链首；
- 如果链首直接写字符串函数（例如 `decodeBase64`），输入是节点的**outerHTML**，
  不是纯文本；通常应先写 `text`。

### 4.2 基础函数

| 函数 | 作用 |
| --- | --- |
| `text` | 取节点文本，连续空白压成一个空格 |
| `html` | 取节点内部 HTML（不含节点自身标签） |
| `attr` | 取属性；属性名来自 `param`，多个用逗号分隔 |

`attr` 不写 `param` 时取值为空；校验器会给出警告。

### 4.3 字符串函数

| 函数 | 作用 | 示例 |
| --- | --- | --- |
| `pageUrl` | 当前页面 URL（详情页没有自身链接时可当章节地址） | `"function": "pageUrl"` |
| `decodeBase64` | Base64 解码为 UTF-8；忽略换行 | `text.decodeBase64` |
| `decompressFromBase64` | LZString 的 `decompressFromBase64` | `text.decompressFromBase64` |
| `removingPercentEncoding` | URL 百分号解码 | `text.removingPercentEncoding` |
| `addingPercentEncoding` | RFC3986 百分号编码（保留 `-_.~`） | `text.addingPercentEncoding` |
| `replace` | 字符串替换：`replace(旧文本,新文本)`，或 `replace(旧文本,with:新文本)` | `text.replace(9://,https://)` |
| `reversed` | 反转字符串 | `text.reversed` |
| `regexReplacement` | 用选择器对象上的 `regex` / `replacement` 处理 | `text.regexReplacement` |
| `decryptAES` | AES 解密 | `text.decryptAES(KEY,mode:cbc,iv:IV)` |

### 4.4 `regexReplacement` 与 `regex` 的区别

- `regex` + `replacement` 是选择器的通用后处理，不需要写函数；
- `regexReplacement` 作为函数使用时，实际读取的也是同一个选择器对象的
  `regex` / `replacement` 字段；
- 新规则优先直接写 `regex` / `replacement`，不要重复造参数。

### 4.5 `decryptAES` 参数

```json
{
  "selector": ".data",
  "function": "text.decryptAES(0123456789abcdef,mode:cbc,iv:abcdef0123456789)"
}
```

- 第一个位置参数是 key；支持 `hex:` / `base64:` 前缀或直接写字符串；
- `input:base64`（默认）或 `input:hex`；
- `iv:...`；不写 iv 时按 ECB；
- `mode:cbc` / `mode:ecb`；
- 兼容 OpenSSL `Salted__` 格式（会从密文推导 key/iv）；
- 解密结果按 UTF-8 返回，去掉尾部 `\0`。

> 函数参数里的命名参数用**冒号**（`mode:cbc`），不是等号；
> 与 `replace(旧,with:新)` 一致。

只支持 AES；其他算法或每张图动态签名且页面取不到的，不要硬写。

### 4.6 `replace` 写法

```json
{ "function": "text.replace(9://,https://)" }
```

或显式写命名参数：

```json
{ "function": "text.replace(9://,with:https://)" }
```

第一个参数是要替换的文本，第二个是替换值。要替换逗号或右括号时，
用正则类函数更稳。

---

## 5. 正则与替换

```json
{
  "selector": ".page-count",
  "function": "text",
  "regex": "/\\s*(\\d+)",
  "replacement": "$1"
}
```

- 默认替换模板是 `$1`；
- `$0` 表示整个匹配；
- 不匹配时：
  - `replacement` 含 `{source:}` → 保留原值；
  - 不含 → 返回空字符串；
- 如果替换结果只由数字和 `+ - * / ( )` 组成，引擎会按算术表达式求值
  （用于「总页数 = 当前页 + 剩余页」这类站点）。

正则请写双反斜杠（JSON 转义），例如 `\\d+`。

---

## 6. URL 占位符

占位符写在 `indexUrl`、`latestUrl`、`searchUrl`、`detailUrl`、
`category.*`、`chapterPageUrl`、`chapterApi` 模板里。

### 6.1 页码

| 占位符 | 含义 | 第 1 页 | 第 2 页 | 第 3 页 |
| --- | --- | --- | --- | --- |
| `{page:1}` | 从 1 开始，步长 1 | 1 | 2 | 3 |
| `{page:2}` | 从 2 开始，步长 1 | 2 | 3 | 4 |
| `{page:1:2}` | 从 1 开始，步长 2 | 1 | 3 | 5 |
| `{offset:0:20}` | 从 0 开始，步长 20 | 0 | 20 | 40 |
| `{pageFormat:{page:1}}` | 第 1 页整段为空 | 空 | 2 | 3 |

`{pageFormat:...}` 用于「首页地址不带页参数，第二页才开始带」的站点：

```json
"indexUrl": "https://www.example.com/list/{pageFormat:{page:1}}"
```

### 6.2 当前页面信息

| 占位符 | 含义 |
| --- | --- |
| `{urlScheme}` | 当前基准 URL 的 scheme，如 `https` |
| `{urlHost}` | 主机名，如 `www.example.com` |
| `{urlPort}` | 端口；没有则为空 |
| `{urlPath:N}` | 路径第 N 段（从 1 开始） |
| `{urlPath:*}` | 全部路径段，用 `/` 连接 |
| `{urlPath:0}` | 主机名 |
| `{urlPath:-1}` | 最后一个路径段 |
| `{urlQuery:key}` | 查询参数 key 的值 |
| `{urlQuery:key\|默认值}` | 取不到时用默认值 |
| `{domain:}` | 主机名（含端口） |

**基准 URL 取决于模板位置**：

- 站点级模板（`indexUrl` 等）以 `indexUrl` / `latestUrl` 为基准；
- 分类模板以当前分类地址为基准；
- 章内分页模板以章节地址为基准。

### 6.3 其它

| 占位符 | 含义 |
| --- | --- |
| `{idCode:}` | 当前作品的内部 id，URL 编码 |
| `{cidCode:}` | 当前章节的内部 id，URL 编码 |
| `{keyword:}` | 搜索关键词，UTF-8 URL 编码 |
| `{chapterSlug}` | 章节 URL 最后一段 |
| `{chapterSlugBase}` | 章节 URL 最后一段去掉最后一个 `.xxx` |
| `{chapterUrl}` | 章节原始 URL |
| `{post:a=1&b=2}` | 把这段变成 POST 表单 body，并从 URL 里移除 |
| `{json:{"a":1}}` | 把这段变成 JSON body，并从 URL 里移除 |
| `{任意变量}` | `searchPrepare` / `chapterApi` 注入的变量 |

`chapterSlug` 示例：章节地址 `https://www.example.com/read/1001-1.html` →
`chapterSlug` = `1001-1.html`，`chapterSlugBase` = `1001-1`。

> `chapterSlugBase` 只在「已读到总页数、按页并发抓取」的模板展开中生效；
> 串行翻页时用 `chapterSlug` 或 `chapterUrl` 更稳。

### 6.4 相对地址

- 相对 URL 由引擎按最终页面 URL 自动补全；
- `//cdn.example.com/a.jpg` 这类协议相对地址会继承基准 URL 的 scheme；
- 规则里不要手写站点域名来拼相对地址，除非你确实需要固定域名。

---

## 7. flags

写法：

```json
"flags": ["jsNeededGallery", "scrollGallery"]
```

或：

```json
"flags": { "jsNeededGallery": true, "scrollGallery": true }
```

| flag | 作用 |
| --- | --- |
| `jsNeededAll` | 所有页面 WebView 渲染 |
| `jsNeededList` / `jsNeededLatest` / `jsNeededSearch` | 列表页 / 最新页 / 搜索页渲染 |
| `jsNeededCategory` / `jsNeededCategoryList` | 分类总览 / 分类列表渲染 |
| `jsNeededDetail` | 详情页渲染 |
| `jsNeededGallery` | 阅读页渲染 |
| `scrollList` / `scrollDetail` / `scrollGallery` / `scrollSearch` | 渲染时滚动到底，触发懒加载 |
| `postList` / `postDetail` / `postGallery` / `postSearch` | 强制 POST |
| `gbkCharsetList` / `gbkCharsetDetail` / `gbkCharsetGallery` … | 页面按 GBK 解码 |
| `big5CharsetList` / `big5CharsetDetail` / `big5CharsetGallery` … | 页面按 Big5 解码 |
| `gbkUrlEncodingAll` | URL 非 ASCII 部分按 GBK 编码 |
| `userAgentMobile` | 未写 UA 时补移动 UA |

- 渲染单页最长约 35 秒；能静态解就不要开 `jsNeededAll`；
- `scrollAll` 无效；
- `http1Only` 不是 flag，是 `site.http1Only: true`；
- 图片请求的 Referer / UA 用 `ext.imageHeaders`，不要写到 flags 里。

---

## 8. 选择器写法模板

### 列表项

```json
"item": { "selector": "ul.list > li" },
"title": { "selector": "a.title", "function": "text" },
"cover": { "selector": "img", "function": "attr", "param": "data-src,src" },
"url": { "selector": "a.title", "function": "attr", "param": "href" }
```

### 章节项

```json
"item": { "selector": "#chapter-list li" },
"title": { "selector": "a", "function": "text" },
"url": { "selector": "a", "function": "attr", "param": "href" }
```

### 图片项

```json
"item": { "selector": "#reader img" },
"image": { "selector": "this", "function": "attr", "param": "data-src,src" }
```

### 从内联 JSON 取数据

```json
"text": { "selector": "script#__NEXT_DATA__", "function": "text" },
"item": { "selector": "$.props.pageProps.list" }
```

`ListRule.text` 会先把脚本文本取出来，再在该文本上按 JSONPath 解析。

### 从接口取章节

```json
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

字段全集见 [schema.md](schema.md) §12。
