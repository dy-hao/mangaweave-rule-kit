# 演示站

`demo-site/` 是随包附带的**虚构静态站点**，用于验证规则格式，不连接任何真实站点。

- 3 部虚构作品，列表 2 页（2 + 1 条）；
- 每部 2 话，每话 3 页，每页 1 张图；
- 图片是程序生成的纯色 PNG，不是任何真实漫画内容；
- 演示规则里使用 `127.0.0.1:8765`，属于本地占位地址。

## 运行

在工具包根目录：

```bash
python -m http.server 8765 --bind 127.0.0.1 --directory examples/demo-site
```

浏览器打开 <http://127.0.0.1:8765/index-1.html>。

## 校验

另开一个终端：

```bash
python scripts/validate_rule.py examples/demo.siterule.json \
  --page list=examples/demo-site/index-1.html \
  --page detail=examples/demo-site/book/1001.html \
  --page gallery=examples/demo-site/read/1001-1/index.html
```

预期输出（节选）：

```
[通过] list.item: 命中 2 个条目（.comic-card）
[通过] detail.chapterRule.item: 命中 2 章
[通过] gallery.item: 命中 1 张图
[通过] gallery.totalPages: 从样本读到总页数 3
合计：0 个错误 / 0 个警告
```

## 端到端核对

演示规则的章节是「一话 3 页」，由 `chapterPageUrl` + `totalPages` 驱动：

- 第 1 页：`/read/1001-1/`；
- 第 2 页：`/read/1001-1/p2.html`；
- 第 3 页：`/read/1001-1/p3.html`；
- 三张图片文件名不同，内容哈希也不同。

导入 App 后应看到阅读器进度 `1 / 3`，翻到第 3 页仍能出图。
演示站只用于证明规则结构可用，真实站点请按 `SKILL.md` 自己抓样本、自己写选择器。
