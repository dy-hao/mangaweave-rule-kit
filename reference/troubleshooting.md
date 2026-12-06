# 排查手册

按症状查。每一步都先要**证据**：HTTP 状态、字节数、选择器命中数、最终 URL。
不要靠猜。

---

## 0. 通用三步

1. **页面通不通**：`curl -I` 看状态码、是否跳登录 / 验证 / 下载页；
2. **内容在不在 HTML 里**：查看源代码搜标题 / 章节名 / 图片文件名；
3. **选择器命中没有**：浏览器 Console 执行
   `document.querySelectorAll("你的选择器").length`。

样本命中数也可以用校验脚本查：

```bash
python scripts/validate_rule.py my.siterule.json \
  --page list=samples/list.html \
  --page detail=samples/detail.html \
  --page gallery=samples/chapter.html
```

---

## 1. 列表没有条目

按顺序排查：

### 1.1 请求层

- 状态码是 200 吗？301/302 跳到了哪里？
- 是否跳到登录页、年龄确认页、验证码页、App 下载页？
- 是否返回 403 / 429 / 5xx？→ 先解决请求头 / 镜像 / 频率，不是选择器问题；
- 设备能开、电脑不能，或反过来 → 记录差异，可能是 UA / TLS / 地区。

### 1.2 内容层

查看源代码搜作品标题：

- 搜得到 → 静态 HTML，继续查选择器；
- 搜不到 → 数据由 JS / XHR 注入，加 `jsNeededList`（或 `jsNeededAll`）；
- HTML 很小、正文是空 `<div>` → 同上；
- 有 `__NEXT_DATA__` / `__NUXT__` / `window.__INITIAL_STATE__` → 优先从内联 JSON 取，
  用 `listRule.text` + JSONPath，不必上 WebView。

### 1.3 选择器层

Console 数 `document.querySelectorAll(item选择器).length`：

- 0 个 → 选择器错。从列表外层容器开始逐级收窄；
- 等于页面作品数 → `item` 对了，继续查字段；
- 数量偏多 → `item` 选到了外层容器或把推荐位也算进去了。

字段问题：

- 标题空 → `title` 是否相对 `item`；是否指向了兄弟节点；
- 封面空 → 懒加载属性是 `data-src` 还是 `data-original`；
- 链接空 → 是否指向 `<a>`，`param` 是否是 `href`；
- 链接是 `javascript:` / `#` → 详情链接在别的属性或按钮上。

### 1.4 分页层

- `indexUrl` 有没有 `{page:1}`？
- 第 2 页和第一页内容一样吗？
- 第 2 页是 404 还是重复内容？404/410 是正常结束；
- 只有 1 页的站不要写页占位符。

### 1.5 空结果但 App 仍显示旧内容

App 可能有缓存；换一个关键词 / 重启源，或清缓存后再试。规则本身以校验脚本和
第 1、2 页实测为准。

---

## 2. 详情没有章节

### 2.1 先确认章节到底在哪个页面

- 详情页 HTML 里搜章节标题：搜得到 → 继续查选择器；
- 详情页只有一个「查看目录」入口 → 用 `photoAlbumLink`；
- 详情页章节区是空容器 → `jsNeededDetail` 或 `ext.chapterApi`；
- 章节在独立目录页，但入口是按钮不是 `<a>` → 看按钮的 `data-href` / `onclick`。

### 2.2 选择器层

Console 数 `document.querySelectorAll(chapterRule.item选择器).length`：

- 0 个 → 选择器错，或章节不在当前 DOM；
- 有数量 → 再看第一章的 `url` 是否为空。

### 2.3 章节地址为空

- `url` 选择器是否指向 `<a>`；
- `param` 是否是 `href`；
- 地址是否在 `data-href` / `onclick` 里；
- 是否用了 `link` 而不是 `url`（两者都行，但只写一个）；
- 相对地址引擎会自动补全，不要手写域名。

### 2.4 章节由接口返回

HTML 里始终没有章节节点，但 Network 里有一个 JSON 请求：

- 用 `ext.chapterApi` 复刻这个请求；
- `items` 写章节数组的 JSONPath；
- `chapterUrl` / `chapterSlug` 至少有一个，否则拼不出地址；
- 接口需要 token / 签名 / 登录态时，先判断能不能静态复现；不能就不支持。

### 2.5 登录 / 付费墙

- 未登录时章节区是空的或只有试看；
- 静态 Cookie 过期后就取不到；
- 需要账号密码登录、短信、人机验证的源，不建议做。

---

## 3. 阅读页没有图片

### 3.1 先看 HTML

查看源代码搜图片文件名 / `<img`：

- 有 `<img>` → 静态，继续查选择器；
- 没有 `<img>` 或只有空容器 → JS 注入，`jsNeededGallery`；
- `<img src="blob:...">` → 页面自己解密 / 生成，必须 `jsNeededGallery` + `scrollGallery`；
- `<img src="loading.svg" data-src="...">` → 取 `data-src`。

### 3.2 选择器层

Console 数 `document.querySelectorAll(galleryRule.item选择器).length`：

- 0 个 → 选择器错或需要渲染；
- 有数量但地址空 → `image` 的 `param` 不对；
- 数量把图标 / 头像也算进去 → 收窄选择器，例如 `#reader img` 而不是全局 `img`。

### 3.3 一话只出一张图

站点上这一话是不是多页？

- 页面有 `1/27`、`下一页`、`-p2/`、`?page=2`；
- URL 里的页序号变化；
- 一话图片数为 1，但评论 / 目录显示长话。

处理：

- URL 有规律 → `chapterPageUrl`；
- 有「下一页」链接 → `nextPage`；
- URL 形态不一 → `chapterPageUrls`；
- 只写了 `totalPages` → 不够，必须补模板或 `nextPage`。

### 3.4 页数对但每页是同一张图

- 图片 URL 只差 `uk` / `token` / `t` 这类 query；
- 首图文件名带 `001`，第二页仍取到 `001`；
- 懒加载站把第 1 页地址放在 `data-src`，真实地址在 `src`。

处理：

- 改成 `"param": "src,data-src"`；
- 或直接取随页变化的属性；
- 必须下载第 1 / 2 / 中段 / 末页四张图，算 SHA-256，四个哈希不同才算过。

### 3.5 图片 403

- 先带 Referer 和桌面 UA 用 `curl` 复核；
- 200 → 规则补 `ext.imageHeaders.referer`；
- 仍 404 → 图片不存在 / 已下架；
- 仍 403 → 可能需要 Cookie、签名或特定 UA，按站点实际调整。

### 3.6 图片 200 但 App 空白

- 可能是 AVIF / WebP 解码问题；
- 可能是 Referer 没带上；
- 可能是阅读页需要渲染 / 滚动；
- 可能是图片是分片、乱序、加密的，规则没解对。

先用真实 Chrome 打开同一张图，确认浏览器能显示；再用 App 日志看请求头和错误。

---

## 4. 翻页重复 / 停不下来

- 第 2 页与第 1 页相同：
  - `indexUrl` 没有页占位符，或占位符写成了固定值；
  - 站点要求 POST / 需要 Cookie；
- 一直翻不到底：
  - 站点越界返回第 1 页而不是 404；
  - App 按条目 URL 去重，通常会自动停；
  - 规则里不要把固定地址写成模板；
- 章内翻页死循环：
  - `nextPage` 指向了自己；
  - 模板展开后与当前页相同；
  - 引擎会按 URL 去重并停止，但最好从规则上修正。

---

## 5. 电脑能开、App 不能

按可能性排序：

1. **TLS / 协议指纹**：App 的 OkHttp 被拦，脚本正常 → `jsNeeded<tag>`；
2. **UA**：App 默认手机 UA，站点给移动壳 / 下载页 → 显式写桌面 UA；
3. **Referer**：图片 / 章节页要求来源页 → 页面级 headers + `ext.imageHeaders`；
4. **Cookie**：电脑浏览器有登录态，规则里没有 → 补静态 Cookie；
5. **DNS / 网络**：设备网络不同 → 换网络或镜像；
6. **HTTP/1.1**：图片 CDN 在 HTTP/2 下挂起 → `site.http1Only: true`。

设备侧可以用 `curl` 或 App 日志确认请求头是否带上了规则里的字段。

---

## 6. 页面乱码

- 老中文站 GBK / GB2312 → `gbkCharset<tag>`；
- 老繁体站 Big5 → `big5Charset<tag>`；
- URL 里的中文需要 GBK 编码 → `gbkUrlEncodingAll`；
- 只影响对应页面，不要全站乱加。

---

## 7. 导入 App 后看不到源 / 导入失败

- 规则 JSON 是否合法（用校验脚本跑一遍，看是否 `2` 退出码）；
- 文件编码是否 UTF-8；
- 是否把规则包在 `{"schemaVersion":1,"site":{...}}` 里；
- 预览页是否报字段缺失；
- 演示规则的 `127.0.0.1` 在手机上不可达，要换局域网 IP；
- App 版本是否支持用到的字段（例如 `chapterApi`、`imageSequence`）。

---

## 8. 最后的手段：缩小到最小复现

1. 只保留 `site` + `indexRule`，确认列表能出；
2. 加 `detailRule`，确认详情能开；
3. 加 `chapterRule`，确认章节能出；
4. 加 `galleryRule`，确认首图能出；
5. 再加分页 / 渲染 / 分类 / 搜索。

每加一段跑一次校验脚本。这样出问题时，最近加的那一段就是嫌疑最大的。
