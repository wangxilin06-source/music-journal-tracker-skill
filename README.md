# music-journal-tracker

一个面向音乐理论与音乐分析研究者的 **AI Agent Skill**（同时内置可独立运行的 Python 命令行取数脚本），用于自动追踪国际核心音乐理论与分析期刊的**最新一期**，并整理输出包含**标题中文译名、作者、页码、DOI 与英文原版摘要**的 Markdown 文献追踪记录。

## 核心特点

- **零第三方依赖**：内置取数脚本仅使用 Python 3 标准库，无需 `pip install`，开箱即用。
- **不爬官网，稳定可靠**：直接查询 **CrossRef**（主元数据源）与 **OpenAlex**（摘要回退补全）官方 API，完全绕开各出版社官网的 Cloudflare 人机验证。
- **精准识别「最新一期」**：自动过滤尚未编期的 online-first 文章与整期汇总记录，并在 online-first 较多的期刊中自动翻页防漏抓，最终按起始页码（无页码网刊按 DOI 序号）排序。
- **干净可读的输出**：自动清洗 JATS XML 标签并还原 OpenAlex 倒排索引摘要；保留英文原版摘要不压缩、不改写，仅提供文章标题直译以方便快速浏览。
- **诚实与容错**：单刊抓取失败不会中断整轮任务，遇到限流或临时错误自动指数退避重试；未取到最新一期时如实写明原因，绝不以旧期充数或编造条目。

---

## 收录期刊

本 skill 默认追踪以下 **10 本**国际音乐理论与分析核心期刊（顺序即输出顺序，三大顶刊 *MTS* / *JMT* / *Music Analysis* 恒居前三）：

| # | 期刊名 | 出版社 | ISSN | 备注 |
|---|--------|--------|------|------|
| 1 | Music Theory Spectrum | Oxford University Press | `0195-6167` | 三大顶刊 |
| 2 | Journal of Music Theory | Duke University Press | `0022-2909` | 三大顶刊 |
| 3 | Music Analysis | Wiley | `0262-5245` | 三大顶刊 |
| 4 | Journal of the American Musicological Society | University of California Press | `0003-0139` | |
| 5 | Music Theory and Analysis | Leuven University Press | `2295-5917` | |
| 6 | Perspectives of New Music | Project MUSE | `2325-7180` / `0031-6016` | 双 ISSN 自动取最新一期；出版周期不规律 |
| 7 | Twentieth-Century Music | Cambridge University Press | `1478-5722` | |
| 8 | Contemporary Music Review | Taylor & Francis | `0749-4467` | |
| 9 | Tempo | Cambridge University Press | `0040-2982` | |
| 10 | Music Theory Online | Society for Music Theory | `1067-3040` | 开放获取网刊，无页码，按 DOI 排序 |

> **说明**：本 skill 仅覆盖国际期刊，不涉及国内刊物。*Intégral* 与 *Theory and Practice* 因无 DOI 且未被 CrossRef / OpenAlex 收录，暂未纳入清单。如需增删期刊，可参考下文「自定义期刊清单」。

---

## 使用指南

### 第一步：安装

#### 方式一：傻瓜式安装（直接交给 Agent）

如果你正在使用支持 Skills 机制的 AI Agent（如 Claude Code、Antigravity、Cursor、Codex 等），直接发一句话让它帮你装好即可：

```text
帮我安装 music-journal-tracker 这个 skill，仓库地址是：https://github.com/wangxilin06-source/music-journal-tracker-skill
```

如果你已经把项目下载到了本地，也可以直接告诉它本地路径：

```text
帮我把本地目录 /path/to/music-journal-tracker 安装到你的 skills 文件夹里
```

Agent 会自动完成拉取或复制，无需手动寻找目录。

> **可选配置提示（致用户与 Agent）**：本 skill **不填写邮箱即可正常运行**；但如果希望获得更稳定的抓取速率与更低的限流风险，可以作为可选项提供个人邮箱，让 Agent（或自行）将其写入环境变量 `CROSSREF_MAILTO`（如 `~/.zshrc` / `~/.bashrc`），以接入 CrossRef 与 OpenAlex 的 **Polite Pool**。Agent 在安装时可主动询问用户是否愿意配置该邮箱；若用户暂不提供，直接跳过即可，不影响使用。

#### 方式二：手动配置安装

如果你想自己管理目录，只需将本仓库整个文件夹放进对应工具的 `skills/` 目录即可：

1. **克隆或下载本仓库**：

   ```bash
   git clone https://github.com/wangxilin06-source/music-journal-tracker-skill.git music-journal-tracker
   ```

2. **放入对应的 `skills/` 文件夹**（按你使用的工具二选一，全局或项目级均可）：

   - **Claude Code**：`~/.claude/skills/music-journal-tracker/`（或项目内 `.claude/skills/music-journal-tracker/`）
   - **Antigravity**：`~/.gemini/config/skills/music-journal-tracker/`
   - **其他兼容 Agent Skills 规范的工具**：`<项目根目录>/.agents/skills/music-journal-tracker/`

   确保放入后目录内至少包含 `SKILL.md`、`journals.yaml` 与 `scripts/fetch_journals.py`。

3. **（可选，推荐）配置 Polite Pool 联系邮箱**：

   **不配置邮箱也能正常运行**（默认走公开通道）。但 CrossRef 和 OpenAlex 为附带联系邮箱的请求提供更稳定的 **Polite Pool** 通道，建议在 shell 配置（如 `~/.zshrc` / `~/.bashrc`）中设置自己的邮箱以获得更好的抓取体验：

   ```bash
   export CROSSREF_MAILTO="you@example.com"
   ```

---

### 第二步：使用

#### 方式一：直接对话让 Agent 运行（推荐）

安装完成后，直接在对话中触发即可，例如：

- **常规全量追踪**：
  > 帮我做一次文献追踪
  > 查一下音乐理论期刊的最新一期
- **指定写入路径**：
  > 跑一遍 `music-journal-tracker`，把结果写到 `~/Documents/文献追踪.md`
- **只查单本期刊**：
  > 帮我查一下 *Journal of Music Theory* 的最新一期

**执行效果**：
- Agent 会自动调用 `scripts/fetch_journals.py` 拉取最新一期元数据；
- 按 `SKILL.md` 规范整理出 Markdown 文档：一级标题为 `# 文献追踪（YYYY-MM-DD）`，每本刊按清单顺序编号（`## 1. 刊名`），每篇文章按「刊号.篇号」编号（`### 1.1 原文标题`），附标题中文译名、作者、页码、DOI 以及英文原版摘要；
- 在有文件系统的环境中，默认将本次记录**插入到 `文献追踪.md` 最顶部**（或你指定的路径）；在纯聊天环境中则直接输出 Markdown。

**Markdown 输出效果示例**：

```markdown
# 文献追踪（2026-10-10）

## 1. Music Theory Spectrum

- **卷期**：Vol. 48, Issue 2
- **出版日期**：2026-09-18

### 1.1 Re-imagining Bach in Hans van Manen’s Choreographies
- **中文译名**：在汉斯·范·马南的编舞中重塑巴赫
- **作者**：Tai, Amy Ming Wai
- **页码**：217-245
- **DOI**：https://doi.org/10.1093/mts/mtaf019
- **Abstract**：Neoclassical ballets often do not focus on portraying stories in a conventional sense. Rather, choreographers seek to inflect our interpretation of the music...
```

#### 方式二：单独运行内置脚本（不依赖 Agent）

如果你只想在终端里抓取结构化的 JSON 数据（例如接入自己的笔记流、定时任务或二次分析脚本），可以直接运行 `scripts/fetch_journals.py`。

1. **抓取全部 10 本期刊**

   ```bash
   python3 scripts/fetch_journals.py
   ```

   - **效果**：按 `journals.yaml` 顺序依次查询全部 10 本期刊的最新一期（含 OpenAlex 摘要回退，全量运行约 3 分钟），终端实时打印每本刊的卷期、出版日期与篇数，最终把完整结果写入 `out/latest.json`。

2. **只抓取单本期刊（按 ISSN 过滤）**

   ```bash
   python3 scripts/fetch_journals.py --journal 0022-2909
   ```

   - **效果**：仅抓取 `journals.yaml` 中匹配该 ISSN 的单本期刊（例如 `0022-2909` 为 *Journal of Music Theory*），通常几秒至十几秒完成，适合快速验证或单刊更新。

3. **指定输出文件路径**

   ```bash
   python3 scripts/fetch_journals.py --out /tmp/latest.json
   ```

   - **效果**：将抓取结果写入指定路径，不会覆盖仓库内默认的 `out/latest.json`。

4. **使用自定义的期刊清单**

   ```bash
   python3 scripts/fetch_journals.py --journals /path/to/my-journals.yaml --out /tmp/custom.json
   ```

   - **效果**：按你提供的 YAML 清单进行抓取，可与 `--journal`、`--out` 任意组合使用。

5. **临时指定联系邮箱运行**

   ```bash
   CROSSREF_MAILTO=you@example.com python3 scripts/fetch_journals.py
   ```

   - **效果**：使用你的邮箱作为 `User-Agent` / `mailto` 参数请求 CrossRef 与 OpenAlex 的 Polite Pool。

**终端输出示例**：

```text
开始抓取 10 本刊……
   - Music Theory Spectrum: v48 i2（2026-09-18）10 篇 | CrossRef 返回刊名 = Music Theory Spectrum
   - Journal of Music Theory: v70 i1（2026-04-01）6 篇 | CrossRef 返回刊名 = Journal of Music Theory
   ...
完成：ok 10 / not_found 0 / error 0，共 111 篇文章
摘要来源：CrossRef 48，OpenAlex 回退 20，无摘要 43
已写入 /path/to/music-journal-tracker/out/latest.json
```

**`out/latest.json` 结构示例**：

```json
{
  "fetched_at": "2026-10-10",
  "journals": [
    {
      "name_en": "Music Theory Spectrum",
      "publisher": "Oxford University Press",
      "issn": "0195-6167",
      "status": "ok",
      "volume": "48",
      "issue": "2",
      "pub_date": "2026-09-18",
      "container_title": "Music Theory Spectrum",
      "articles": [
        {
          "title": "Re-imagining Bach in Hans van Manen’s Choreographies",
          "authors": ["Tai, Amy Ming Wai"],
          "pages": "217-245",
          "doi": "10.1093/mts/mtaf019",
          "type": "journal-article",
          "abstract": "Neoclassical ballets often do not focus on portraying stories..."
        }
      ]
    }
  ]
}
```

> 说明：空字段会被自动省略以保持 JSON 紧凑；若某本刊未查到或请求失败，`status` 会标记为 `not_found` 或 `error` 并附带 `message`。

---

## 环境要求

- **Python 3.8+**（仅依赖标准库，无需安装任何第三方包）
- 能够正常访问 `https://api.crossref.org` 与 `https://api.openalex.org` 的网络环境

---

## 项目结构

```text
music-journal-tracker/
├── README.md                  # 项目公开使用说明
├── SKILL.md                   # AI Agent Skill 规则定义（取数约定、格式与诚实条款）
├── journals.yaml              # 期刊清单（10 本，顺序即输出顺序）
├── scripts/
│   └── fetch_journals.py      # 独立取数与摘要清洗脚本（纯 Python 3 标准库）
└── out/
    └── latest.json            # 默认的最近一次抓取输出
```

---

## 自定义期刊清单

编辑 `journals.yaml` 即可增删期刊或调整展示顺序。条目格式如下：

```yaml
journals:
  - name_en: Music Theory Spectrum
    publisher: Oxford University Press
    issn: 0195-6167

  # 支持多 ISSN（自动取其中最新一期）
  - name_en: Perspectives of New Music
    publisher: Project MUSE
    issn:
      - 2325-7180
      - 0031-6016
```

修改时请注意两点：

1. **务必先核实 ISSN**：ISSN 错一位不会报错，但会静默抓到另一本刊。新增前建议先访问 `https://api.crossref.org/journals?query=<刊名>` 核对，并用 `--journal <ISSN>` 单跑测试，确认终端输出的 `CrossRef 返回刊名` 与目标一致。
2. **保持现有缩进写法**：为避免引入 PyYAML 依赖，脚本内置了轻量级解析器，仅支持当前 `journals.yaml` 使用的受限 YAML 子集（顶层 `journals:`、两格缩进列表项、标量或字符串列表值）。

---

## 工作原理简述

1. **最新一期判定**：向 CrossRef 按出版时间倒序拉取作品，只保留同时具备 `volume` 和 `issue` 的条目（剔除未编期 online-first 与整期汇总 `journal-issue`），取其中出版日期最新者的 `(volume, issue)` 作为当期，并在需要时自动翻页（最多 6 页）确保该期文章收集完整。
2. **摘要补全与清洗**：优先提取 CrossRef 的 JATS XML 摘要并剥离标签；若缺失，则按 DOI 向 OpenAlex 请求 `abstract_inverted_index` 并还原语序与丢失的句间空格；两边均无则省略该字段。
3. **独立容错**：无本地状态文件，每次运行都如实报告当前最新一期；每本刊独立异常捕获，遇到 HTTP `429` / `5xx` 或超时时指数退避重试最多 3 次。

---

## 常见问题（FAQ）

**Q：为什么某本期刊抓到的最新一期比出版社官网晚几天甚至几周？**  
A：CrossRef 的元数据入库相对出版社官网通常存在数天至数周滞后。因此输出中都会明确标注该期的 `出版日期`，方便判断新鲜度。

**Q：为什么有些文章没有摘要？**  
A：书评（Book Review）、编者按、目录前后页，以及部分未向 CrossRef/OpenAlex 提交摘要的期刊条目本身不含摘要。遇到这种情况脚本会省略 `abstract` 字段，Agent 也不会凭空补写。

**Q：为什么 *Perspectives of New Music* 显示的出版日期比较久？**  
A：该刊出版周期本身极不规律，常年间隔较久才出新刊。脚本会如实报告其已编期的最新一期，并非抓取故障。

**Q：运行过程中个别期刊超时或返回 429 怎么办？**  
A：脚本内置了重试机制，且单刊失败不会影响其余期刊。建议配置 `CROSSREF_MAILTO` 环境变量，之后可用 `--journal <ISSN>` 单独重跑失败的那一本。

---

## 反馈与贡献

欢迎通过 Issue 或 Pull Request 补充新的音乐理论/音乐学国际期刊、反馈 ISSN 变动或改进脚本。
