---
name: music-journal-tracker
description: 追踪音乐理论与分析类国际期刊的最新一期，输出含摘要与标题中译的 Markdown 文献追踪记录。当用户要求"文献追踪""查期刊更新""最新一期"时使用。
---

# music-journal-tracker

## 范围与顺序

只抓 `journals.yaml` 中的期刊，顺序即该文件顺序，三大顶刊（Music Theory Spectrum / Journal of Music Theory / Music Analysis）恒居前三。不自行增减刊物。本 skill 只覆盖国际期刊，不涉及国内刊物。

## 取数方式（硬性）

一律使用结构化元数据源。优先运行本 skill 自带的脚本：

```
python3 <skill 目录>/scripts/fetch_journals.py
```

它会把结果写到 `<skill 目录>/out/latest.json`（可用 `--out` 改路径，`--journal <ISSN>` 只跑一本）。脚本不可用时直接查 CrossRef / OpenAlex API。

不要尝试用浏览器访问各期刊官网——这些站点均有 Cloudflare 人机验证，反复换方式只会浪费时间。

## 输出去向

- 有文件系统的环境：写入长期维护的 Markdown 文档（默认 `文献追踪.md`，用户另行指定则从之），新内容插入文件**最顶部**。
- 纯聊天环境：直接以 Markdown 输出。

## 文档结构（唯一的硬性格式约束）

- 每次执行只产生一个一级标题，格式 `# 文献追踪（YYYY-MM-DD）`
- 每本刊一个二级标题，**刊名前加序号**（序号即 `journals.yaml` 中的顺序），如 `## 1. Music Theory Spectrum`
- **每篇文章前也加序号**，采用「刊号.篇号」形式，如 `### 1.3 How Sign Language Analyzes Musical Form`
- 其余如何组织自行决定，以清晰易读为准

## 内容要求

- 每本刊：卷期、出版日期，以及少量真正有用的链接，不堆砌冗余字段
- 每篇文章：原文标题 + 中文译名（直译即可，仅为便于浏览，不必考究）、作者、页码、DOI
- 元数据中有摘要就一并输出，摘要保持英文原文，不翻译、不压缩；没有就不写该项
- 标题以外的内容一律保持原文

## 诚实条款（最重要）

某刊未取到最新一期时，必须如实写明"未获取到 / 元数据源暂无更新"并简述原因。绝不以旧期充数，绝不凭印象编造任何条目。

CrossRef 相对出版社官网有数天至数周滞后，因此务必标出该期出版日期，便于判断新鲜度。
