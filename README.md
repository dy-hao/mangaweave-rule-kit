# MangaWeave 做源工具包

把网页站点写成 MangaWeave / Yealico 兼容的 JSON 规则，并用离线脚本自查。

> **本工具包不附带任何源。**
> 仓库里没有现成站点规则、源清单、feed 地址、分享码或任何自有服务器地址。
> 示例规则只指向包内的虚构本地演示站；真实站点请自行准备，并自行确认站点条款与内容版权。

配套阅读器（纯净壳，不含任何源）：<https://github.com/dy-hao/mangaweave-clean-shell>

---

## 1. 项目定位

这是一个**做源工具包**，不是源仓库，也不是内容分发项目。它解决三件事：

1. 用文档说明 MangaWeave / Yealico 规则文件的结构与语义；
2. 提供一个离线校验脚本，在导入 App 前检查字段、占位符、正则和选择器命中；
3. 提供一个完全虚构的本地演示站，作为规则格式的活样本和端到端验收环境。

工具包不抓取、不托管、不推荐任何真实站点，也不提供规则订阅、分享码生成或 feed 服务。

## 2. 功能说明

- **规则格式参考**：顶层字段、四大取数段、选择器对象、函数链、URL 占位符、分类、搜索、`ext.chapterApi`、多页覆盖。
- **场景配方**：标准列表、内联 JSON、二级目录、章节接口、章内多页、下一页链接、图集编号、懒加载、镜像、Cookie、Cloudflare、TLS 指纹、WebView 渲染。
- **离线校验**：结构检查只用 Python 标准库；安装 `beautifulsoup4` 后可在本地 HTML 样本上检查选择器命中数、条目预览和总页数。
- **本地演示站**：3 部虚构作品、列表 2 页、每部 2 话、每话 3 页，图片为程序生成的纯色 PNG。
- **排查手册**：没条目、没章节、没图片、翻页重复、图片 403、页面乱码、导入失败等。

## 3. 环境要求

- Python 3.8 或更高版本；
- 可选：`beautifulsoup4`，用于样本选择器命中检查。

```bash
python -m pip install beautifulsoup4
```

不安装也能运行，脚本会提示跳过命中检查。校验过程**不联网**，样本 HTML 需要你自行保存。

## 4. 目录结构

```text
mangaweave-rule-kit/
├── README.md                     本文件：定位、环境、使用、格式、FAQ
├── SKILL.md                      面向 agent / 深度用户的完整工作流
├── LICENSE                       GPL-3.0 全文
├── NOTICE                        来源与“不含源”说明
├── .gitignore
├── scripts/
│   └── validate_rule.py          离线校验脚本（结构 + 样本选择器）
├── reference/
│   ├── schema.md                 规则字段逐项说明
│   ├── selectors.md              选择器、函数、占位符、flags
│   ├── recipes.md                四段取数、分页、镜像、反爬、WebView
│   └── troubleshooting.md        没条目 / 没章节 / 没图片排查树
└── examples/
    ├── demo.siterule.json        最小可运行示例（只指向本地演示站）
    └── demo-site/                虚构静态演示站（列表 / 详情 / 章节 / 图片）
```

发布包（Release 附件）由仓库内容打包生成，不包含 `__pycache__`、本地样本或个人路径。

## 5. 快速开始

### 5.1 启动演示站

在工具包根目录执行，保持终端运行：

```bash
python -m http.server 8765 --bind 127.0.0.1 --directory examples/demo-site
```

浏览器打开 <http://127.0.0.1:8765/index-1.html>，应看到 3 部虚构作品和翻页入口。

### 5.2 校验示例规则

另开终端，在工具包根目录执行：

```bash
python scripts/validate_rule.py examples/demo.siterule.json \
  --page list=examples/demo-site/index-1.html \
  --page detail=examples/demo-site/book/1001.html \
  --page gallery=examples/demo-site/read/1001-1/index.html
```

预期结果：`合计：0 个错误 / 0 个警告`，并打印条目、章节、图片和总页数预览。

### 5.3 导入 App

保持演示站运行，把 `examples/demo.siterule.json` 导入 MangaWeave 纯净壳：

1. 打开「发现」或「设置 → 源管理」；
2. 点击「导入源规则」；
3. 选择本地 JSON 文件、粘贴规则 JSON、粘贴规则 URL，或使用分享码 / 二维码；
4. 在预览页确认站点名、域名与能力项；
5. 点击「保存并测试」，看到「列表解析到 N 个条目」；
6. 依次验收列表 → 详情 → 章节 → 阅读。

> 手机导入时，演示规则里的 `127.0.0.1` 要改成电脑的局域网 IP，并确保手机与电脑在同一网络、系统防火墙允许 8765 端口。也可以直接在电脑上的模拟器里验证。

## 6. 写自己的源

推荐流程：

1. **确定站点类型**：先抓一份原始 HTML，判断列表 / 详情 / 章节 / 图片是否都在服务端 HTML 中。若正文是空壳、由 JS 注入，或图片是 `blob:`，先按第 10 节评估 WebView。
2. **保存样本**：用浏览器「另存为」或 `curl` 保存列表页、详情页、章节页各一份到本地 `samples/`（该目录已被 `.gitignore` 忽略）。
3. **复制示例**：以 `examples/demo.siterule.json` 为骨架，改 `site.name`、`domain`、`indexUrl`。
4. **写四段选择器**：见第 7 节。先用浏览器 Console 执行 `document.querySelectorAll("选择器").length` 验证命中数。
5. **离线校验**：运行 `validate_rule.py`，修到没有 `[错误]`；警告按需处理。
6. **导入 App 实测**：必须实际看到列表、详情、章节、图片四段都出数据，不能只看校验脚本。
7. **记录边界**：登录、验证码、接口签名、DRM 等做不到的部分要如实说明，不要交付永远空结果的规则。

## 7. 规则格式说明

### 7.1 顶层结构

```json
{
  "schemaVersion": 1,
  "site": {
    "name": "站点显示名",
    "domain": "www.example.com",
    "indexUrl": "https://www.example.com/list-{page:1}.html",
    "indexRule": {},
    "detailRule": {},
    "galleryRule": {}
  }
}
```

最小可用规则需要：`site.name`、`site.indexUrl`、`indexRule`、`detailRule`，以及能取到图片的 `galleryRule`（或 `ext.chapterApi`）。`domain` 建议填写，用于补全相对地址与镜像判断。

主要字段：

| 字段 | 作用 |
| --- | --- |
| `name` / `domain` | 源名称与站点域名 |
| `indexUrl` | 列表入口，可分页 |
| `latestUrl` | 「最新更新」入口，缺省回退 `indexUrl` |
| `searchUrl` | 站内搜索入口，通常含 `{keyword:}` |
| `headers` | 页面请求头：UA、Referer、静态 Cookie |
| `mirrors` | 同路径镜像主机名 |
| `indexRule` | 列表项解析 |
| `searchRule` | 搜索结果解析，缺省回退 `indexRule` |
| `category` | 源内分类 |
| `detailRule` | 详情字段与章节 |
| `galleryRule` | 章节图片与章内分页 |
| `ext` | 图片请求头、限速、搜索不可用说明、章节/图片接口 |
| `flags` | WebView 渲染与滚动开关 |
| `pages` | 按页面覆盖部分配置，普通单页规则通常不需要 |

字段全集、默认值与类型见 [reference/schema.md](reference/schema.md)。

### 7.2 选择器对象

每个字段都是五参数对象：

```json
{
  "selector": "CSS 选择器或 $JSONPath",
  "function": "函数链",
  "param": "attr 名",
  "regex": "正则",
  "replacement": "$1"
}
```

- `selector`：CSS 选择器；`this` 表示当前条目；以 `$` 开头按 JSONPath 解析。
- `function`：默认 `text`；可用 `.` 串联，如 `text.decodeBase64`；可用 `,` 写多方案，取第一个非空结果。
- `param`：`attr` 的属性名；多个属性用英文逗号，如 `data-src,src`，引擎会跳过 `data:`、空值和 loading 占位图。
- `regex` + `replacement`：对结果再做一次正则提取；`$1` 表示捕获组，`{source:}` 表示不匹配时保留原文。

基础函数：`text` / `html` / `attr`。字符串函数：
`pageUrl`、`decodeBase64`、`decompressFromBase64`、`removingPercentEncoding`、`addingPercentEncoding`、`replace`、`reversed`、`regexReplacement`、`decryptAES`。

完整语义见 [reference/selectors.md](reference/selectors.md)。

### 7.3 URL 占位符

| 占位符 | 含义 |
| --- | --- |
| `{page}` / `{page:1}` / `{page:1:2}` | 页码，可指定起始值与步长 |
| `{pageFormat:{page:1}}` | 第 1 页替换为空串，后续页才输出分页片段 |
| `{keyword:}` | URL 编码后的搜索词 |
| `{idCode:}` / `{cidCode:}` | 条目 / 章节 ID，URL 编码 |
| `{domain:}` | 规则中的域名 |
| `{urlScheme}` / `{urlHost}` / `{urlPort}` | 当前页 URL 的协议、主机、端口 |
| `{urlPath:n}` | 当前路径第 n 段；`0` 为主机，负数倒数，`*` 为完整路径 |
| `{urlQuery:name}` / `{urlQuery:name|fallback}` | 查询参数或回退值 |
| `{json:{...}}` / `{post:{...}}` | 从模板中提取 JSON / 表单请求体 |

`searchPrepare.params` 提取的变量也可用 `{变量名}` 注入搜索 URL。

## 8. 四段取数

### 8.1 列表段 `indexRule`

先找**每部作品重复出现的那一层容器**作为 `item`，再相对它取字段：

```json
"indexRule": {
  "item":  { "selector": ".comic-card" },
  "title": { "selector": ".title a", "function": "text" },
  "cover": { "selector": "img", "function": "attr", "param": "data-src,src" },
  "url":   { "selector": ".title a", "function": "attr", "param": "href" }
}
```

要点：

- `item` 选中的是单个作品，不是整个列表容器；
- 字段选择器默认相对 `item`，不要写整页唯一路径；
- 懒加载封面优先 `data-src` / `data-original`，可用逗号回退；
- 标题和详情链接可能不在同一个 `<a>`，分别取；
- 列表分页见第 9 节。

### 8.2 详情段 `detailRule`

```json
"detailRule": {
  "title":       { "selector": ".book-title", "function": "text" },
  "author":      { "selector": ".book-author", "function": "text" },
  "cover":       { "selector": ".book-cover", "function": "attr", "param": "data-src" },
  "description": { "selector": ".book-desc", "function": "text" },
  "chapterRule": {
    "item":  { "selector": "#chapters li" },
    "title": { "selector": "a", "function": "text" },
    "url":   { "selector": "a", "function": "attr", "param": "href" }
  }
}
```

- 章节必须写在**章节实际存在的页面**上；
- 详情页只有「查看目录」入口时，用 `photoAlbumLink` 指向二级目录页；
- 章节由异步接口返回时，用 `ext.chapterApi`，不要硬编页面里不存在的节点；
- 章节 `url` 取不到时阅读器打不开，先用样本确认 `href`。

### 8.3 阅读段 `galleryRule`

一页多图：

```json
"galleryRule": {
  "item":  { "selector": "#reader img" },
  "image": { "selector": "this", "function": "attr", "param": "data-src,src" }
}
```

整页只有一张图时可省略 `item`：

```json
"galleryRule": {
  "image": { "selector": "main img.viewer", "function": "attr", "param": "src" }
}
```

一话多页、URL 有规律：

```json
"galleryRule": {
  "item": { "selector": "#reader img" },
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

- 第 1 页始终使用章节原始地址，模板只负责第 2 页起；
- `totalPages` 只声明总页数，**不会自动翻页**；翻页靠 `chapterPageUrl` / `chapterPageUrls` / `nextPage`；
- 页面有「下一页」链接时，`nextPage` 比猜 URL 更稳；
- 图片在二级页时用 `secondLevelPageUrl`；
- 一话多页且 URL 形态不统一时，用 `chapterPageUrls[].match` 按正则选择模板；
- 图集类站点可从首图推导整组地址，用 `imageSequence`，但总张数明显异常时不要使用。

### 8.4 顶层 `site`

除了名称、域名、入口和 `headers`，还可以配置：

- `category`：分类总览 + 分类内列表 + 静态分类；
- `searchRule` / `searchPrepare`：搜索结果与搜索前令牌；
- `ext.chapterApi`：章节/图片由异步接口返回的站点；
- `ext.imageHeaders`：图片防盗链的 Referer / UA；
- `ext.searchUnavailable`：明确声明站点没有站内搜索；
- `pages`：同一站点多套页面结构的覆盖配置。

## 9. 分页与镜像

### 9.1 列表分页

```json
"indexUrl": "https://www.example.com/list-{page:1}.html"
```

- `{page:1}`：第 1 页为 1，第 2 页为 2；
- `{page:1:2}`：起始 1、步长 2，即 1、3、5……；
- 只有一页的站点不要写页占位符，否则会反复请求同一页；
- 翻过最后一页返回 404 / 410 属于正常结束；
- 若站点回退重复内容而不是 404，App 会按条目 URL 去重；
- `latestUrl` 不带分页而 `indexUrl` 带分页时，「最新更新」翻页会回退到 `indexUrl`。

### 9.2 章内分页

```json
"chapterPageUrl": "https://www.example.com/read/{chapterSlug}/p{page:2}.html"
```

可用占位符：`{chapterSlug}`、`{chapterSlugBase}`、`{chapterUrl}`、`{page:N}`、`{page:N:step}`、`{urlPath:*}` 等。

- 第 1 页用原始章节地址，模板从第 2 页起；
- 读到 `totalPages` 后可并发抓后续页；读不到也能按模板串行翻；
- 单话上限 200 页 / 4000 图；空页、重复页或 404 视为结束；
- 中途失败会保留已取到的页，并在阅读器提示，不会整话变空。

### 9.3 镜像

```json
"mirrors": ["m2.example.com", "m3.example.com"]
```

- 只写主机名，不写协议与路径；
- 路径结构必须与主域完全一致；
- 主域 403 / 429 / 5xx / 连接失败时按顺序回退；404 / 410 不回退；
- 跨路径结构的镜像（如 `/comic/x` ↔ `/manhua/x`）不能放进 `mirrors`，要另写规则。

## 10. 反爬与 WebView 处理建议

### 10.1 先分层判断

| 层 | 现象 | 建议 |
| --- | --- | --- |
| TLS / 协议指纹 | 脚本或 curl 能通，App 返回 403 或连接重置 | 对应页面加 `jsNeeded<tag>`；图片可试 `http1Only: true` |
| UA / 请求头 | 只有特定 UA 或带 Referer 才给正文 | 写 `site.headers` 或页面级 headers |
| Cookie 门禁 | 章节页只回「请用手机浏览器」占位页 | 加静态 Cookie（会过期，不要写账号密码） |
| JS 挑战 | `Just a moment...`、`cf-challenge`、`Verifying you are human` | 页面加 `jsNeeded<tag>`，让 WebView 跑脚本 |
| 滑块 / 图形码 / Turnstile | 需要人机交互 | 规则不支持，如实说明 |
| 接口签名 | 依赖服务端 nonce / 设备指纹且页面上下文取不到 | 规则不支持，不要硬编 |
| 图片防盗链 | 图片 403，带 Referer 正常 | `ext.imageHeaders` 补 `referer` / `user-agent` |

### 10.2 请求头与 Cookie

- `site.headers` 对所有页面生效；`indexRule.headers` / `detailRule.headers` / `galleryRule.headers` / `searchRule.headers` 只覆盖对应页面；
- 站点按 UA 返回不同 HTML 时，分别给列表页和阅读页写不同 UA；
- 桌面站要显式写桌面 Chrome UA，避免被默认手机 UA 带到 `m.` 站或下载页；
- 只放静态 Cookie，不要写账号密码；Cookie 过期后需要自行更新。

### 10.3 WebView 渲染型

出现以下任一信号时考虑 `jsNeeded<tag>`：

1. 原始 HTML 很小，正文是空 `<div>`，条目数为 0；
2. 有 `__NUXT__`、`__NEXT_DATA__`、`axios`、`fetch(`，但渲染后的 DOM 才有内容；
3. 「查看网页源代码」没有条目，DevTools Elements 面板有；
4. 图片 `src` 是 `blob:`，或页面先用 JS 解密再 `URL.createObjectURL`；
5. 图片节点一开始就在 DOM 里，但 `src` 是占位图，滚动后才换成真实地址。

写法：

```json
"flags": ["jsNeededList", "jsNeededDetail", "jsNeededGallery", "scrollGallery"]
```

- 页面级开关：`jsNeededList` / `jsNeededLatest` / `jsNeededCategory` / `jsNeededCategoryList` / `jsNeededDetail` / `jsNeededGallery` / `jsNeededSearch`；
- `jsNeededAll` 会让全部页面走 WebView，慢，优先按页开启；
- `scrollGallery` / `scrollList` 触发懒加载；`scrollAll` 无效；
- 单页渲染最长约 35 秒，能静态解就不要开渲染；
- 阅读页不要用 `item` 选择器作为「渲染完成」条件（图片节点一开始就在 DOM 里），图片站通常要配合 `scrollGallery` 并实机验收；
- `blob:` 图必须渲染 + 滚动，规则拿不到可下载地址。

### 10.4 判断「内容没了」还是「链路坏了」

- 同一章节图全部 404，且站点自己显示「图片不存在 / 等待修复」→ 内容已下架；
- 图片 200 但 App 空白 → 再查 Referer、解码和渲染等待；
- 命令行复核单张图：

```bash
curl -o /dev/null -w "%{http_code} %{size_download}\n" -e "https://站点/" -A "桌面UA" "图片URL"
```

Windows PowerShell 可用 `-o NUL` 替代 `/dev/null`。

## 11. 校验脚本用法

```bash
# 只做结构校验
python scripts/validate_rule.py path/to/rule.json

# 结构 + 样本选择器命中检查（--page 可重复）
python scripts/validate_rule.py path/to/rule.json \
  --page list=samples/list.html \
  --page detail=samples/detail.html \
  --page gallery=samples/read.html
```

`--page` 支持的 `ROLE`：

| ROLE | 对应样本 |
| --- | --- |
| `list` | 列表 / 首页 |
| `latest` | 最新更新页 |
| `search` | 搜索结果页 |
| `detail` | 详情页 |
| `gallery` | 章节阅读页 |
| `category` | 分类总览页 |

脚本会做：

- JSON 合法性、`site` 结构与必填字段；
- URL 占位符、正则、函数名、flags 的拼写；
- 选择器在样本 HTML 中的命中数与条目预览；
- 章节数、图片数、`totalPages` 等关键字段；
- 未安装 `beautifulsoup4` 时跳过命中检查并给出提示。

退出码：

- `0`：通过，无错误；
- `1`：存在错误；
- `2`：规则文件 / JSON / `--page` 参数有问题。

脚本不联网，不抓站点，也不上传规则。请只把公开、脱敏的样本 HTML 放进 issue 或 PR。

## 12. 常见问题

**列表 0 条怎么办？**
先确认 URL 返回 200 且不是登录/验证码/下载页；再在「查看源代码」里搜索作品标题，搜不到说明是 JS 注入，考虑 `jsNeededList`；最后用 Console 验证 `item` 选择器命中数。

**详情有信息但没有章节？**
确认章节是否在二级目录页（用 `photoAlbumLink`）、是否由接口返回（用 `ext.chapterApi`）、章节 `href` 是否为空、是否被登录/付费墙拦住。

**阅读页只有 1 张图或没有图？**
先看 `galleryRule.item` 命中数；再查懒加载属性；再判断是否一话多页；再查图片是否在二级页；最后查防盗链 Referer 和内容是否下架。

**图片 403 但浏览器能看？**
在 `ext.imageHeaders` 补 `referer` 和 `user-agent`。补了仍是 404，通常是内容不存在，不要继续改规则。

**电脑能打开、手机/模拟器打不开？**
常见原因是网络环境、证书、UA、TLS 指纹或代理。先试页面级 `jsNeeded<tag>`，再检查是否被重定向到下载页。

**导入 App 后看不到源或导入失败？**
确认文件是 UTF-8 JSON、顶层有 `site`、JSON 没有注释和尾逗号；先跑校验脚本。分享码/二维码由 App 侧生成，本工具包不提供任何分享码。

**演示站为什么在手机上打不开？**
演示规则用 `127.0.0.1:8765`，只在本机有效。手机访问要改成电脑局域网 IP，并放行防火墙。

**能不能把做好的真实站点规则提交到仓库？**
不能。本仓库只接受格式、脚本、文档和虚构示例；真实规则、内容、Cookie、token、服务器地址请留在本地。

## 13. 贡献方式

欢迎提交以下类型的贡献：

- 文档纠错、字段说明补充、示例配方；
- 校验脚本的 bug 修复与可读性改进；
- 新的**虚构**演示站点结构或最小复现样本；
- 排查手册中的通用问题。

提交前请：

1. 确认改动不包含任何真实站点规则、内容、账号 Cookie、token、分享码、feed 地址或私有服务器地址；
2. 样本 HTML 需脱敏，去掉个人信息、登录态和内网地址；
3. 运行 `python scripts/validate_rule.py examples/demo.siterule.json ...`，确保示例仍通过；
4. 使用约定式提交信息，例如 `docs: clarify chapterPageUrl`、`fix: handle missing totalPages`；
5. 说明改动动机、验证方式和影响范围。

提交即表示你同意按本仓库的 GPL-3.0 许可授权你的贡献。

## 14. 许可

本仓库以 **GNU General Public License v3.0 only（GPL-3.0-only）** 发布，全文见 [LICENSE](LICENSE)。

选择 GPLv3 的原因：

- 本工具包与 MangaWeave 纯净壳配套使用，纯净壳整体采用 GPL-3.0；
- 规则格式与 Yealico SiteRule 存在协议层兼容，但本仓库未复制 Yealico 实现代码；Yealico 为 Apache-2.0，若未来直接并入其代码，需要同时保留其版权与许可声明；
- 统一使用 GPLv3 可以避免把可能衍生的代码以更宽松协议再授权。

本仓库不包含 Kotatsu、Mihon/Tachiyomi 或 Yealico 的源代码。来源说明见 [NOTICE](NOTICE)。

## 15. 免责声明

本工具包只提供规则格式说明、离线校验脚本和虚构演示站，不组织、不收录、不推荐、不提供任何漫画或其他内容，也不提供规则订阅、分享码或代爬服务。

使用者自行选择目标站点、自行编写和导入规则，并自行确保其行为符合所在地法律法规、目标站点服务条款和版权要求。开发者不对使用者导入的规则、访问的第三方站点、获取的内容或由此产生的任何损失、侵权或滥用承担责任。

本工具包按「现状」提供，不保证规则适用于任何特定网站，也不保证第三方站点长期可用。请勿在公开 issue、PR 或分享内容中提交真实站点内容、账号 Cookie、token、个人服务器地址或其他敏感信息。
