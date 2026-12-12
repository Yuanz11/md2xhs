# md2xhs · Markdown 一键生成小红书图文

用 Markdown 写笔记，一条命令生成一整套小红书图片：1 张封面 + 自动分页的内容页，1080×1440（3:4），可以直接发布。

*Turn a Markdown note into a ready-to-post set of Xiaohongshu (RED) images: one cover plus auto-paginated content pages.*

![效果预览](docs/preview.png)

## 特点

- **只写 Markdown**：标题、段落、列表、加粗高亮、高亮框、引用、代码、图片，写法都是常见的 Markdown
- **字号固定、自动分页**：内容排满一页自动换下一页，`---` 强制换页；小标题不落单，图片和框不会被切开
- **极简笔记风**：思源宋体、白底、顶部色带、马克笔高亮，每页页脚带头像、昵称和页码
- **一份配置换成你的品牌**：昵称、署名、头像、版块名和配色都在 `brand.json` 里
- **也是一个 AI 技能（Skill）**：带 `SKILL.md`，可以直接交给 Claude 等能运行代码的 AI 助手使用

## 快速开始

```bash
git clone https://github.com/Yuanz11/md2xhs.git
cd md2xhs
pip install -r requirements.txt
playwright install chromium      # 已装 Chrome 也可以用 --chrome 指定

python scripts/render.py examples/示例笔记.md --out out
```

生成的图片在 `out/`：`00_封面.png`、`01.png`、`02.png`……

**字体**：建议先安装 [思源宋体](https://github.com/notofonts/noto-cjk)（Noto Serif CJK SC）和思源黑体（Noto Sans CJK SC）。没装的话会尝试在线加载 Google Fonts，需要联网。

## 换成你自己的

编辑 `brand.json`：

```json
{
  "nickname": "你的昵称",
  "signature": "你的昵称 · 一句话介绍",
  "avatar": "assets/avatar-placeholder.png",
  "cover_prefix": "",
  "sections": {
    "测评": { "color": "blue" },
    "技巧": { "color": "yellow" },
    "拆解": { "color": "purple" },
    "随笔": { "color": "gray" }
  }
}
```

- `avatar`：换成你的头像文件（正方形最好）
- `cover_prefix`：封面右上角编号前的字，比如填 `"探索"` 会显示「探索 No.01」
- `sections`：你的内容分类，可选配色 `blue` `yellow` `purple` `green` `pink` `gray`

## Markdown 写法

~~~~markdown
版块：技巧
编号：No.01

# 封面标题，**加粗的部分会高亮**

## 小标题

普通段落，**加粗 = 马克笔高亮**。

1. 有序列表
- 无序列表

:::Prompt
高亮框，::: 后面的文字是标签，可以自定，也可以不写
:::

> 引用框

```python
print("代码框")
```

![图片说明](图片.png)

---
（强制换页）
~~~~

不支持三级标题、嵌套列表、链接和表格；表格可以截图当图片插入。

## 已知限制

- 最后一页只剩一两行时不会自动平衡，可以在前文加 `---` 手动调整
- 分页依赖浏览器实际排版，换了字体后每页能放的字数会略有不同

## 许可

代码使用 [MIT License](LICENSE)。思源字体（Noto CJK）以 SIL Open Font License 发布，本项目不附带字体文件。
