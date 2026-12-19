---
name: mangaweave-site-rule-kit
description: Build, debug and validate MangaWeave / Yealico-compatible JSON site rules yourself. Use when the user wants to create a 源 / 站点规则 / 漫画源 for their own app, fix a rule with no items / no chapters / no images, or handle pagination, mirrors, login and anti-bot, WebView-rendered pages and image protection. This kit ships no site rules, no server addresses, no share codes and no feed URLs.
---

# MangaWeave Site Rule Kit

一套**只提供工具、不提供源**的做源技能包：教你把一个网页站点写成 App 能导入的 JSON 规则，
并提供离线校验脚本和一份本地演示站。

> **本工具包不附带任何现成站点规则、服务器地址、分享码或 feed 地址。**
> 使用者自行选择、自行准备站点，并自行确认目标站点的使用条款与内容版权。

---

## 0. 包里有什么

```
mangaweave-rule-kit/
├── SKILL.md                       ← 本文件：完整工作流
├── README.md                      ← 给使用者的简短上手说明
├── scripts/
│   └── validate_rule.py           ← 离线校验脚本（结构 + 样本选择器）
├── reference/
│   ├── schema.md                  ← 规则字段逐项说明
│   ├── selectors.md               ← 选择器、函数、占位符、flags
│   ├── recipes.md                 ← 四段取数、分页、镜像、反爬、WebView
│   └── troubleshooting.md         ← 没条目 / 没章节 / 没图片排查树
└── examples/
    ├── demo.siterule.json         ← 最小可运行示例（只指向本地演示站）
    └── demo-site/                 ← 本地静态演示站（列表/详情/章节/图片）
```

依赖：Python 3.8+。结构校验只用标准库；样本选择器校验建议安装
`pip install beautifulsoup4`（没有也能跑，只是跳过命中检查）。

---

## 1. 先划清能力边界

写规则前先判断站点属于哪一档，不要硬写一个永远空结果的规则。

| 档位 | 典型特征 | 处理方式 |
| --- | --- | --- |
| 规则可解 | 列表 / 详情 / 章节 / 图片地址都在服务端返回的 HTML 里 | 直接写 CSS 选择器 |
| 编码可逆 | 图片地址被 base64、URL 编码、LZString、已知 key 的 AES 包了一层 | 用 `decodeBase64` / `decompressFromBase64` / `removingPercentEncoding` / `decryptAES` |
| 需 WebView 渲染 | HTML 很小、正文是空壳，条目或图片由 JS / XHR 注入；或 WAF 按 TLS 指纹拦客户端 | 对应页面加 `jsNeeded<页面类型>`；图片还要考虑 `scrollGallery` |
| 不支持 | 登录后才给内容且无可用静态 Cookie；滑块 / 图形验证码 / Turnstile；每张图动态签名且页面上下文取不到；强 DRM | 如实说明卡在哪一层，不交付永远空结果的规则 |

判断顺序：先抓一份原始 HTML 看数据在不在；再看是否需要登录 / Cookie；再看是否有 JS 挑战；
最后才考虑接口签名和 DRM。

---

## 2. 五分钟跑通本地示例

### 2.1 启动演示站

在工具包根目录执行（另开一个终端保持运行）：

```bash
python -m http.server 8765 --bind 127.0.0.1 --directory examples/demo-site
```

浏览器打开 `http://127.0.0.1:8765/index-1.html`，应看到 3 部虚构作品、翻页、详情和 3 页章节。

### 2.2 校验示例规则

```bash
python scripts/validate_rule.py examples/demo.siterule.json \
  --page list=examples/demo-site/index-1.html \
  --page detail=examples/demo-site/book/1001.html \
  --page gallery=examples/demo-site/read/1001-1/index.html
```

预期结果：`合计：0 个错误 / 0 个警告`，并打印出 3 个条目、2 个章节、1 张图和总页数 3。

### 2.3 导入 App 看效果

保持演示站运行，把 `examples/demo.siterule.json` 导入 App（见 §9），
应能依次看到：列表 3 部作品 → 详情 2 话 → 阅读器一话 3 页、3 张图不同。

演示站只是**规则格式的活样本**，不包含任何真实站点内容。

---

## 3. 规则文件最小结构

```json
{
  "schemaVersion": 1,
  "site": {
    "name": "站点显示名",
    "domain": "www.example.com",
    "indexUrl": "https://www.example.com/list-{page:1}.html",
    "indexRule": {
      "item":  { "selector": ".card" },
      "title": { "selector": ".title", "function": "text" },
      "cover": { "selector": "img", "function": "attr", "param": "data-src" },
      "url":   { "selector": "a.title", "function": "attr", "param": "href" }
    },
    "detailRule": {
      "title": { "selector": "h1" },
      "author": { "selector": ".author" },
      "chapterRule": {
        "item":  { "selector": "#chapters li" },
        "title": { "selector": "a", "function": "text" },
        "url":   { "selector": "a", "function": "attr", "param": "href" }
      }
    },
    "galleryRule": {
      "item":  { "selector": "#reader img" },
      "image": { "selector": "this", "function": "attr", "param": "data-src" }
    }
  }
}
```

四段缺一不可：

1. `indexRule`：列表页 → 作品条目（标题 / 封面 / 详情链接）。
2. `detailRule`：详情页 → 作品信息 + `chapterRule` 章节列表。
3. `galleryRule`：章节页 → 图片地址；一话多页时再加章内翻页字段。
4. 顶层 `site`：名称、域名、入口地址、headers、可选分类/搜索/镜像。

字段全集见 [schema.md](reference/schema.md)。

---

## 4. 四段怎么取

### 4.1 列表段 `indexRule`

先找列表里**重复出现的那一层容器**作为 `item`，再相对它取字段：

```json
"indexRule": {
  "item":  { "selector": ".comic-card" },
  "title": { "selector": ".title a", "function": "text" },
  "cover": { "selector": "img", "function": "attr", "param": "data-src,src" },
  "url":   { "selector": ".title a", "function": "attr", "param": "href" }
}
```

要点：

- `item` 选中的是**每一部作品**，不是整个列表容器；
- 字段选择器默认相对 `item` 取，不要写整页唯一路径；
- 封面懒加载时真实地址常在 `data-src` / `data-original`，`param` 可写逗号回退；
- 标题和详情的链接可能不在同一个 `<a>`，分别取；
- 列表有分页时，`indexUrl` 写 `{page:1}`（见 §6）。

### 4.2 详情段 `detailRule`

```json
"detailRule": {
  "title":       { "selector": ".book-title" },
  "author":      { "selector": ".book-author" },
  "cover":       { "selector": ".book-cover", "function": "attr", "param": "data-src" },
  "description": { "selector": ".book-desc" },
  "status":      { "selector": ".book-status" },
  "chapterRule": {
    "item":  { "selector": "#chapters li" },
    "title": { "selector": "a", "function": "text" },
    "url":   { "selector": "a", "function": "attr", "param": "href" }
  }
}
```

- 章节列表必须写在**章节实际存在的那个页面**上。若详情页只有一个「查看目录」入口，
  用 `photoAlbumLink` 指向二级目录页，`chapterRule` 会作用于二级页；
- 若章节由异步接口返回、HTML 里没有章节节点，用 `ext.chapterApi`（见 recipes）；
- `ext.chapterApi` 的 `items` / `title` / `chapterSlug` / `chapterId` / `desc` / `pageItems` / `pageOrder`
  只支持简化 JSONPath `$.a.b[0].c`（点号取键 + 非负数字下标），不支持 `[*]`、`*` 通配键、`?()` 过滤、
  `[a:b]` 切片、`..` 递归、`[a,b]` 并集、负数/非数字下标。`items` / `pageItems` 直接指向数组即可
  （如 `$.results.list`），引擎会自动逐项遍历；写成 `$.results.list[*]` 会让章节静默变成「共 0 话」。
  其它用 Jayway JSONPath 的 `indexRule` / `searchRule` / `galleryRule.selector` 不受此限制；
- 章节 `url` 取不到时，阅读器打不开；先用样本页确认章节选择器命中数和 `href`。

### 4.3 章节 / 阅读段 `galleryRule`

单页一图（或一页里直接包含整话图片）：

```json
"galleryRule": {
  "item":  { "selector": "#reader img" },
  "image": { "selector": "this", "function": "attr", "param": "data-src" }
}
```

整页只有一张图时 `item` 可以省略：

```json
"galleryRule": {
  "image": { "selector": "main img.viewer", "function": "attr", "param": "src" }
}
```

一话多页（站点把一话拆成 `-p1/`、`-p2/` …）：

```json
"galleryRule": {
  "item":  { "selector": "#reader img" },
  "image": { "selector": "this", "function": "attr", "param": "src,data-src" },
  "chapterPageUrl": "https://www.example.com/read/{chapterSlug}/p{page:2}.html",
  "totalPages": {
    "selector": ".page-count",
    "function": "text",
    "regex": "/\\s*(\\d+)",
    "replacement": "$1"
  }
}
```

规则：

- **第 1 页永远用章节原始地址**，模板只负责第 2 页起（`{page:2}` 起步）；
- `totalPages` 只声明总页数，**不会自动翻页**；真正翻页靠 `chapterPageUrl` / `chapterPageUrls` / `nextPage`；
- 页面上有「下一页」链接时，`nextPage` 比猜 URL 模板稳；
- 图片在二级页时用 `secondLevelPageUrl`（见 recipes）；
- 一话很多页、URL 无规律时，`chapterPageUrls[].match` 可按章节 URL 正则选择不同模板。

### 4.4 图片防盗链

图片 403 / 403 只在带 Referer 时正常：

```json
"ext": {
  "imageHeaders": {
    "referer": "https://www.example.com/",
    "user-agent": "Mozilla/5.0 ..."
  }
}
```

先分清「源站 404（内容下架）」和「403（防盗链 / 客户端特征）」：
带正确 Referer 仍是 404，别再改规则。

---

## 5. 选择器对象与函数

每个字段都是一个五参数对象：

```json
{ "selector": "CSS 或 $JSONPath", "function": "函数链", "param": "attr 名", "regex": "正则", "replacement": "$1" }
```

- `selector`：CSS；`this` 表示当前条目；`$...` 表示 JSONPath（JSON 接口样页用）。
- `function`：默认 `text`；可用 `.` 串后处理，例如 `text.decodeBase64`；
  可用 `,` 写多方案，取第一个非空。
- `param`：`attr` 的属性名；多个属性用英文逗号，例如 `data-src,src`，
  引擎会跳过 `data:`、空值和 loading 占位图。
- `regex` + `replacement`：对取到的值再做一次正则替换；`{source:}` 表示不匹配时保留原值。

基础函数：`text` / `html` / `attr`。字符串函数：
`pageUrl`、`decodeBase64`、`decompressFromBase64`、`removingPercentEncoding`、
`addingPercentEncoding`、`replace`、`reversed`、`regexReplacement`、`decryptAES`。

完整语义、函数参数、JSONPath 写法和 flags 见 [selectors.md](reference/selectors.md)。

---

## 6. 分页与镜像

### 6.1 列表分页

```json
"indexUrl": "https://www.example.com/list-{page:1}.html"
```

- `{page:1}`：第 1 页替换成 1，第 2 页替换成 2；
- `{page:1:2}`：步长为 2（起始 1，第二页 3，第三页 5）；
- `{offset:0:20}`：按条数偏移（起始 0，步长 20）；
- 只有 1 页的站不要写页占位符，否则 App 会反复请求同一页；
- 翻过最后一页返回 404 / 410 是正常结束；不 404 而是回退重复内容的，App 按条目 URL 去重；
- `latestUrl` 若本身不带 `{page}`，而 `indexUrl` 带，最新更新翻页会回退到 `indexUrl`。

### 6.2 章内分页

```json
"chapterPageUrl": "https://www.example.com/read/{chapterSlug}/p{page:2}.html"
```

可用占位符：`{chapterSlug}`（章节 URL 最后一段）、`{chapterSlugBase}`（去掉最后一个 `.xxx`）、
`{chapterUrl}`（章节原始地址）、`{page:N}` / `{page:N:step}`，以及 `{urlPath:*}` 等。

- 第 1 页用原始章节地址；模板从第 2 页起；
- `totalPages` 读出总页数后，引擎可并发抓 2..N 页；读不到也能靠模板串行翻；
- 单话上限 200 页 / 4000 图；某页为空、重复或 404 视为结束；
- 中途失败会保留已取到的页，并在阅读器提示，不会整话变空。

### 6.3 镜像回退

```json
"mirrors": ["m2.example.com", "m3.example.com"]
```

- 只写**主机名**，不写 `https://`、不写路径；
- 镜像必须与主域**路径结构完全一致**（只换域名）；
- 主域 403 / 429 / 5xx / 连接失败时按顺序换镜像；404 / 410 不换（那是真实结果）；
- 跨路径结构的镜像（`/comic/x` 变 `/manhua/x`）不能放这里，要另写一套规则。

---

## 7. 登录、反爬与防盗链

### 7.1 请求头与 Cookie

- `site.headers` 对所有页面生效；`indexRule.headers` / `detailRule.headers` /
  `galleryRule.headers` / `searchRule.headers` 只覆盖对应页面；
- 需要登录态时，把**静态 Cookie** 放进 headers，例如
  `"cookie": "sessionid=..."`。Cookie 会过期，规则里不要写账号密码；
- 站点按 UA 返回不同 HTML 时，分别给列表页和阅读页写不同 UA；
- 桌面站必须显式写桌面 Chrome UA，避免被 App 默认手机 UA 带到 `m.` 站或下载壳。

### 7.2 反爬分层

| 层 | 现象 | 处理 |
| --- | --- | --- |
| TLS / 协议指纹 | 脚本 / curl 能通，App 的 OkHttp 403 或连接重置 | 对应页面 `jsNeeded<tag>` 走 WebView；图片可试 `site.http1Only: true` |
| UA / 请求头 | 只有移动 UA 或带 Referer 才给正文 | 写 `site.headers` / 页面级 headers |
| Cookie 门禁 | 章节页只回「请用手机浏览器」占位页 | 加一个非空静态 Cookie（如 `"cookie": "night=0"`，以实测为准） |
| JS 挑战 | `Just a moment...`、`cf-challenge`、`Verifying you are human` | 页面 `jsNeeded<tag>`，让 WebView 跑脚本；真人能过 App 通常也能过 |
| 滑块 / 图形码 / Turnstile | 需要人机交互 | 规则不支持，如实说明 |
| 接口签名 | 请求依赖服务端 nonce / 设备指纹，页面上下文也拿不到 | 规则不支持，不要硬编 |
| 图片防盗链 | 图片 403，带 Referer 正常 | `ext.imageHeaders` 补 `referer` / `user-agent` |

### 7.3 判断「内容没了」还是「链路坏了」

- 同一章节图全部 404，且站点自己显示「图片不存在 / 等待修复」→ 内容已下架，换章节或换源；
- 图片 200 但 App 空白 → 才查 Referer、解码、渲染等待；
- 命令行复核单张图：
  `curl -o NUL -w "%{http_code} %{size_download}" -e "https://站点/" -A "桌面UA" "图片URL"`（Windows）
  或 `-o /dev/null`（Linux/macOS）。

---

## 8. WebView 渲染型站点怎么判断

命中任意一条，就要考虑 `jsNeeded<tag>`：

1. 原始 HTML 很小（常见 < 20KB），正文区是空 `<div>`，条目数量为 0；
2. HTML 里有 `var xxx = "{...}"`、`__NUXT__`、`__NEXT_DATA__`、`axios`、`fetch(`，
   但渲染后的 DOM 才有内容；
3. 浏览器「查看网页源代码」没有条目，DevTools 的 Elements 面板有；
4. 图片 `src` 是 `blob:`，或页面用 `crypto-js` 解密后再 `URL.createObjectURL`；
5. 图片节点一开始就在 DOM 里，但 `src` 是占位图，滚动后才换成真实地址。

写法：

```json
"flags": ["jsNeededList", "jsNeededDetail", "jsNeededGallery", "scrollGallery"]
```

- `jsNeededList` / `jsNeededLatest` / `jsNeededCategory` / `jsNeededCategoryList` /
  `jsNeededDetail` / `jsNeededGallery` / `jsNeededSearch` 分别对应页面；
- `jsNeededAll` 全部页面走 WebView（慢，优先按页开）；
- `scrollGallery` / `scrollList` 让 WebView 滚动触发懒加载；`scrollAll` 无效；
- WebView 渲染后的 DOM 才是选择器的输入；静态 HTML 数不到图不代表规则错；
- 页面图片是 `blob:` 时，规则拿不到可下载地址，必须 `jsNeededGallery` + `scrollGallery`，
  并在 App 里逐页确认画面不同。

---

## 9. 把规则导入 App

1. 把规则保存为 UTF-8 的 `.siterule.json`；
2. App 打开「发现 / 源管理」→「添加源」；
3. 选择导入方式：粘贴规则 JSON，或从文件选择规则；若 App 支持分享码 / 二维码，
   由 App 侧生成或识别即可（**本工具包不提供任何分享码或 feed 地址**）；
4. 在预览页确认：站点名、域名、能力项（列表 / 最新 / 章节 / 阅读 / 分类 / 搜索）；
5. 保存并测试：必须看到「列表解析到 N 个条目」；
6. 逐屏验收：列表有标题封面 → 详情有作者分类 → 目录有章节 → 阅读器出图且页码正确。

> 演示规则指向 `127.0.0.1`，导入 App 时手机和电脑必须在同一网络，且把规则里的
> `127.0.0.1` 改成电脑的局域网 IP，或改用 App 所在的同一台设备访问的地址。

---

## 10. 自查：没条目 / 没章节 / 没图片

### 10.1 列表没有条目

按顺序查：

1. **请求本身通不通**：URL 是否 200？是否跳到登录页、验证码页、下载 App 页？
2. **内容在不在 HTML 里**：查看源代码搜作品标题；搜不到 → JS 注入，加 `jsNeededList`；
3. **`item` 选对没有**：用浏览器 Console 执行 `document.querySelectorAll("选择器").length`；
   0 个就是选择器错，从外层容器逐级收窄；
4. **字段是否相对 item**：`title` / `cover` / `url` 不要再写整页唯一路径；
5. **封面 / 链接**：`data-src`、`href` 是否取对；相对地址引擎会自动补全；
6. **分页**：`indexUrl` 是否带 `{page:1}`；第 2 页是否真的不同；
7. **证书 / TLS**：电脑能开、App 不能 → 试 `jsNeededList` 或换请求头。

### 10.2 详情没有章节

按顺序查：

1. **详情页 HTML 里有没有章节节点**：搜章节标题，或数 `querySelectorAll`；
2. **选择器是否写在了错误的页面**：章节在二级目录页 → 用 `photoAlbumLink`；
3. **章节是否由 JS / 接口生成**：HTML 只有空容器 → `jsNeededDetail`，或 `ext.chapterApi`；
4. **章节 `url` 是否为空**：`a` 的 `href` 是否取到；是否用了 `link` 字段；
5. **是否被登录 / 付费墙拦住**：需要账号的内容，静态 Cookie 失效后就取不到。

### 10.3 阅读页没有图片

按顺序查：

1. **`galleryRule.item` 命中数**：0 个先看 HTML 里有没有 `<img>`；
2. **图片地址是不是懒加载**：`src` 是占位图 → 改 `data-src` / `data-original`，或 `param: "src,data-src"`；
3. **是否 JS 注入 / blob**：加 `jsNeededGallery`（必要时 + `scrollGallery`）；
4. **是否一话多页**：一话只出 1 张图 → 查 `1/N`、`下一页`、`-p2/`，加章内翻页；
5. **图片是否在二级页**：用 `secondLevelPageUrl`；
6. **防盗链**：图片 403 → `ext.imageHeaders` 补 `referer`；
7. **内容下架**：带 Referer 仍 404，且站点自己也不显示 → 换章节，不是规则问题。

更完整的排查树见 [troubleshooting.md](reference/troubleshooting.md)。

---

## 11. 校验脚本

```bash
# 只做结构校验
python scripts/validate_rule.py my.siterule.json

# 结构 + 样本选择器命中
python scripts/validate_rule.py my.siterule.json \
  --page list=samples/list.html \
  --page detail=samples/detail.html \
  --page gallery=samples/chapter.html
```

检查内容：

- 顶层 / `site` / `indexRule` / `detailRule` / `chapterRule` / `galleryRule` 是否齐全；
- `searchUrl` 是否含 `{keyword:}`，搜索规则是否完整；
- `category` 静态项与动态规则是否二选一；
- `chapterPageUrl` / `chapterPageUrls` / `totalPages` / `secondLevelPageUrl` 是否自洽；
- 占位符、`attr.param`、正则、函数名是否合法；
- 每条选择器在样本里的命中数，以及取到的前几条值。

退出码：`0` 通过（允许警告）；`1` 有错误；`2` 文件读不了或不是 JSON。
脚本**不联网**；样本页需要自己保存。保存方法：

```bash
curl -L -A "桌面UA" -o samples/list.html "https://www.example.com/list-1.html"
```

或者浏览器「另存为 → 网页，仅 HTML」。

---

## 12. 发布前检查清单

- [ ] 列表第 1 页有标题 / 封面 / 详情链接；
- [ ] 列表第 2 页内容与第 1 页不同；
- [ ] 详情页有标题，章节数与站点一致；
- [ ] 章节链接能打开，且指向阅读页而不是详情页；
- [ ] 阅读页首图 200、字节数正常；
- [ ] 一话多页时，`totalPages` 与 App 显示页数一致；
- [ ] 抽第 1 / 2 / 中段 / 末页，图片内容不同（不是只差 token 的占位图）；
- [ ] 有分类就点开一个分类，确认是真实分类列表；
- [ ] 有搜索就搜一个词，确认结果不为空；
- [ ] 没有搜索时，在 `ext.searchUnavailable` 写明原因；
- [ ] `python scripts/validate_rule.py` 无 error；
- [ ] 规则里没有账号密码、私有 token、个人服务器地址。

---

## 13. 参考文档

| 文档 | 内容 |
| --- | --- |
| [schema.md](reference/schema.md) | 所有字段含义、类型、默认值、示例 |
| [selectors.md](reference/selectors.md) | 选择器、函数、占位符、flags 的精确语义 |
| [recipes.md](reference/recipes.md) | 四段常见写法、分页、镜像、反爬、WebView、分类、搜索、接口 |
| [troubleshooting.md](reference/troubleshooting.md) | 按症状排查：没条目 / 没章节 / 没图片 / 图片空白 / 翻页重复 |

再次说明：**本工具包不附带任何源。** 示例规则只指向包内的本地演示站；
使用者需要自己选择站点、自己写规则、自己承担内容合规责任。
