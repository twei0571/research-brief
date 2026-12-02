# Research Brief（科研简报）

[![tests](https://github.com/twei0571/research-brief/actions/workflows/tests.yml/badge.svg)](https://github.com/twei0571/research-brief/actions/workflows/tests.yml)
[![License: MIT](https://img.shields.io/badge/License-MIT-blue.svg)](LICENSE)
[![Python 3.9+](https://img.shields.io/badge/Python-3.9%2B-blue.svg)](#环境要求)

[English](README.md) · [五个学科的样例简报](#五个学科的样例简报) · [适用的 AI 工具](#适用的-ai-工具) · [配置说明](skills/research-brief/references/profile-schema.md)

**一个 AI 代理 skill：按你设定的频率（默认每周）替你通读你关注的期刊，给你发一封简短、经过核实的简报。**
内容包括与你研究相关的新论文、谁引用了你的论文、会议截止日期、你能申请的经费和机会，以及领域内的政策报告。

它面向主要在期刊上发表成果的领域（生态、能源、环境、地学、工程、公共卫生、社会科学等），而不只是 arXiv。
设置时贴上你的 Google Scholar、ORCID 或个人主页链接即可。

它在 Claude Code 中开发并完整实测。它只是一个包含 `SKILL.md` 和 Python 脚本的文件夹，遵循开放的
[Agent Skills](https://agentskills.io/specification) 标准，所以同一份文件也能装进 OpenAI Codex、Gemini CLI、
GitHub Copilot、Cursor 等支持 skill 的 AI 工具（见[适用的 AI 工具](#适用的-ai-工具)）。

<p align="center">
  <img src="examples/briefs/oil-gas-methane/screenshot.png" width="640" alt="样例简报的邮件效果：本周要点和第一篇经过核实的论文摘要">
</p>

<details>
<summary><b>展开完整样例简报</b>（论文、预印本、会议、机会与运行说明）</summary>
<p align="center">
  <img src="examples/briefs/oil-gas-methane/screenshot-full.png" width="640" alt="完整样例简报的邮件效果，从本周要点到运行说明">
</p>
</details>

<sub>2026-12-01 真实生成的样例，读者是示例配置里一位虚构的博士生，研究油气生产的甲烷排放，配置由五句话的研究描述自动生成。全文：
[Markdown](examples/briefs/oil-gas-methane/brief.md) · [HTML](examples/briefs/oil-gas-methane/brief.html) ·
[纯文本](examples/briefs/oil-gas-methane/brief.txt) · [生成说明](examples/briefs/oil-gas-methane/README.md)。
另外四个学科的简报和一份中英双语简报见[下文](#五个学科的样例简报)。</sub>

## 五个学科的样例简报

下面都是 2026 年 11 月 23–29 日这一周真实生成的简报，读者都是虚构的，各自只用五句话描述研究方向后自动完成设置。
挑离你最近的领域看：栏目结构相同，内容是各领域当周真实发表和公布的信息。每个样例文件夹里还有
这次运行的记录和完整的筛选清单，可以看到检查了什么、舍掉了什么。

| 领域 | 读者（虚构） | 当周的一条内容 | 查看 |
|---|---|---|---|
| **能源与环境** | 用卫星和航测研究油气甲烷排放的博士生 | 航测数据显示 64 座天然气压气站的年排放比自下而上清单高 84% | [简报](examples/briefs/oil-gas-methane/brief.md) · [配置](examples/profiles/oil-gas-methane.yaml) |
| **生态学** | 研究农田野生蜂和其他传粉昆虫的博士生 | 一篇综述：三叶草、野豌豆等蝶形花豆科植物如何为大型野生蜂提供食物，农田又能怎样种植它们 | [简报](examples/briefs/pollinator-ecology/brief.md) · [配置](examples/profiles/pollinator-ecology.yaml) |
| **医学** | 临床流行病学博士后，用真实世界数据研究 GLP-1 受体激动剂和 SGLT2 抑制剂 | All of Us 数据中，符合条件的 2 型糖尿病合并心肾疾病成人一年内只有 6.85% 开始使用 SGLT2 抑制剂 | [简报](examples/briefs/clinical-epidemiology-glp1/brief.md) · [配置](examples/profiles/clinical-epidemiology-glp1.yaml) |
| **社会学** | 研究驱逐、住房不稳定和社区不平等的博士生 | 补贴住房中每月平均 21% 的住户拖欠房租，额外补贴能帮他们恢复缴租并留下 | [简报](examples/briefs/housing-eviction-sociology/brief.md) · [配置](examples/profiles/housing-eviction-sociology.yaml) |
| **计算机** | 研究大语言模型事实准确性与幻觉的自然语言处理博士生 | 核查器标记的论断只有约一半真是幻觉，最终剩下的错误里 35% 是修正这一步引入的 | [简报](examples/briefs/nlp-llm-factuality/brief.md) · [配置](examples/profiles/nlp-llm-factuality.yaml) |
| **中英双语** | 能源与环境那份简报的双语版 | 栏目标题、导语和每条摘要都有中英两种语言；日期、链接和数字只写一次 | [简报](examples/briefs/oil-gas-methane-zh-en/brief.md) · [说明](examples/briefs/oil-gas-methane-zh-en/README.md) |

每个文件夹里都写明了这份简报是怎么生成和核实的。预览：

<details>
<summary><b>生态学</b></summary>
<p align="center">
  <img src="examples/briefs/pollinator-ecology/screenshot.png" width="640" alt="生态学">
</p>
</details>
<details>
<summary><b>医学</b></summary>
<p align="center">
  <img src="examples/briefs/clinical-epidemiology-glp1/screenshot.png" width="640" alt="医学">
</p>
</details>
<details>
<summary><b>社会学</b></summary>
<p align="center">
  <img src="examples/briefs/housing-eviction-sociology/screenshot.png" width="640" alt="社会学">
</p>
</details>
<details>
<summary><b>计算机</b></summary>
<p align="center">
  <img src="examples/briefs/nlp-llm-factuality/screenshot.png" width="640" alt="计算机">
</p>
</details>
<details>
<summary><b>中英双语</b></summary>
<p align="center">
  <img src="examples/briefs/oil-gas-methane-zh-en/screenshot.png" width="640" alt="中英双语">
</p>
</details>


## 用起来是什么样

```text
设置  你：     帮我设置科研简报：https://scholar.google.com/citations?user=...
      代理：   识别出三个方向（油气甲烷排放、卫星与航测羽流探测、与排放清单对照的反演）
               和你常投的九本期刊。下面是配置草稿，请确认。
运行  你：     运行我的科研简报。
      代理：   完成：10 篇论文、1 个会议截止日期、1 个 fellowship 机会。已发邮件，并保存在
               ~/.research-brief/runs/2026-11-23_2026-11-29/。
调整  你：     多来点 B1 这类，少来点 D2 这类。
      代理：   B1 命中了 "methane emissions" 和 "emissions inventory"；D2 只命中 "Sentinel-5P"，
               而且讲的是 CO2。建议把 "Sentinel-5P" 移到相邻方向，只出现卫星名称的论文就不会
               再被排到前面。要应用吗？
```

## 和常见的论文提醒有什么不同

| | 常见的期刊提醒和 AI 摘要工具 | Research Brief |
|---|---|---|
| 数据来源 | 一刊一个提醒，或只看 arXiv | 你选的期刊的完整目录（Crossref），外加预印本和清单外的相关论文（OpenAlex） |
| 覆盖范围 | 只有论文 | 论文、引用你的新论文、关注学者的新作、会议、经费、机会、政策报告 |
| 频率 | 每天一大堆 | 按你设定的频率一封（默认每周，也可每天、每两周或每月），每节有上限，不重复推送 |
| 可信度 | 摘要可能是编的 | 每一条都来自本次运行中实际打开过的页面或数据库记录；查不到的信息写 "not stated" |
| 设置 | 自己写关键词 | 贴上 Scholar / ORCID / 主页链接，AI 代理起草研究方向、关键词和期刊，你确认即可 |
| 团队 | 只有一个读者 | 团队模式会标出每条内容和哪位成员相关 |

一个容易被忽略的细节：Elsevier 和 Cell Press 的期刊在 Crossref 里只登记纸质期号日期（常常是几个月以后），
按「本周出版」去查会漏掉这些期刊的全部新论文。本工具按论文实际上线的日期筛选。

## 快速上手

### 环境要求

- 一个支持 Agent Skills、能运行 Python 并能联网搜索的 AI 代理（见下表）。
- Python 3.9 及以上，安装 PyYAML（`python -m pip install pyyaml`）。
- 在沙盒环境中，需要允许访问 `api.crossref.org`、`api.openalex.org`、`api.grants.gov`、
  `pub.orcid.org`、`api.zotero.org` 和 `doi.org`。

### 适用的 AI 工具

| AI 工具 | 安装 | 定时运行 |
|---|---|---|
| **[Claude Code](https://code.claude.com/docs/en/skills)**（命令行、桌面版、编辑器插件）：已完整实测 | `/plugin marketplace add twei0571/research-brief`，再 `/plugin install research-brief@research-brief`；或 `install.py` | Claude 桌面 App 的定时任务，或用 cron / 任务计划程序调用 `claude -p` |
| [OpenAI Codex](https://learn.chatgpt.com/docs/build-skills)（命令行、编辑器、ChatGPT App） | `install.py`，或 `npx skills add … -a codex` | ChatGPT 桌面 App 的定时任务（App 需开着），或用 cron 调用 `codex exec` |
| [Gemini CLI](https://geminicli.com/docs/cli/skills/) | `gemini skills install https://github.com/twei0571/research-brief --path skills/research-brief --scope user` | 用 cron / 任务计划程序调用 `gemini -p` |
| [GitHub Copilot](https://docs.github.com/en/copilot/concepts/agents/about-agent-skills)（命令行、VS Code、云端 agent） | `gh skill install twei0571/research-brief research-brief --scope user` | 用 cron / 任务计划程序调用 `copilot -p` |
| [Cursor](https://cursor.com/docs/context/skills) | `install.py`，或 `npx skills add … -a cursor` | 在编辑器里运行（Cursor Automations 跑在云端，读不到本机文件） |
| 其他支持 Agent Skills 的工具（[OpenCode](https://opencode.ai/docs/skills/)、[Amp](https://ampcode.com/docs/customize/skills)、Windsurf、Goose） | `install.py`，或 `npx skills add` | 用 cron / 任务计划程序调用该工具自己的非交互模式 |
| ChatGPT（Business、Enterprise、Edu） | 上传 zip：Skills → Add → Upload from your computer | ChatGPT 定时任务 |

本 skill 在 Claude Code 中开发并完整实测。其他工具通过 Agent Skills 标准加载同一个文件夹，安装和定时命令取自各家官方文档。
如果你在其中某个工具里用过，欢迎在 [issue](https://github.com/twei0571/research-brief/issues) 里说说哪些可行、哪些不行，方便后来的人。

除 Claude Code 外，上述工具都会读取 `~/.agents/skills/`；`python tools/install.py` 会把 skill 同时装到这里和 `~/.claude/skills/`。

用 cron 或 Windows 任务计划程序定时运行时的无交互命令（需允许工具不经询问就运行 Python 并访问网络）：

```bash
PROMPT="Use the research-brief skill to compile and deliver my research brief. This is an unattended run: do not ask questions."
claude -p "$PROMPT" --allowedTools "Bash(python *scripts/*.py*),WebSearch,WebFetch,Read,Write"
codex exec --sandbox workspace-write -c sandbox_workspace_write.network_access=true -c web_search=live "$PROMPT"
gemini -p "$PROMPT"    # with a policy file that allows python and the web tools
copilot -p "$PROMPT" -s --allow-tool='shell(python:*)' --allow-url=<host> --no-ask-user
```

Copilot 需要为「环境要求」里的每个域名各加一个 `--allow-url`。Gemini CLI 的 policy 文件见
[scheduling.md](skills/research-brief/references/scheduling.md)；不要用 `--approval-mode=yolo`，它会放行所有工具调用，而运行时读取的网页是陌生人写的。本 skill 遵循
[Agent Skills 规范](https://agentskills.io/specification)，各家官方文档见表中链接。

### 安装

适用于所有 AI 工具：

```bash
git clone https://github.com/twei0571/research-brief
python research-brief/tools/install.py
```

它会把 skill 文件夹复制到 `~/.agents/skills/research-brief` 和 `~/.claude/skills/research-brief`，并打印每个路径。
可选参数：`--target`（`agents`、`claude`、`copilot`、`gemini`、`cursor` 或 `all`）、`--link`（建符号链接，`git pull` 后自动更新）、
`--dry-run`、`--force`（覆盖前把原文件夹按日期备份到 skills 文件夹旁边的 `skill-backups/`）。

<details>
<summary>各工具的一行安装命令，以及上传 zip</summary>

Claude Code（命令行、桌面版或编辑器插件）：

```text
/plugin marketplace add twei0571/research-brief
/plugin install research-brief@research-brief
```

Gemini CLI：

```bash
gemini skills install https://github.com/twei0571/research-brief --path skills/research-brief --scope user
```

GitHub Copilot（GitHub CLI 2.90 及以上；`gh skill` 尚在预览阶段）：

```bash
gh skill install twei0571/research-brief research-brief --scope user
```

[skills CLI](https://www.npmjs.com/package/skills) 支持的任意工具（需 Node 22.20 及以上）；agent id 包括
`claude-code`、`codex`、`gemini-cli`、`github-copilot`、`cursor`、`opencode`、`amp`：

```bash
npx skills add twei0571/research-brief --skill research-brief -a <agent> -g
```

上传 zip：从 [Releases](https://github.com/twei0571/research-brief/releases) 页面下载 `research-brief.zip`。

- claude.ai：Customize → Skills → "+" → Upload a skill，并打开代码执行功能。
- ChatGPT（Business、Enterprise、Edu）：Skills → Add → Upload from your computer。

这些网页沙盒里的脚本可能无法访问文献数据库接口，这时会改用网页搜索，并在简报中注明覆盖不完整。
在你自己电脑上运行的 AI 代理效果最完整。
</details>

### 设置（约 5 分钟）

对你的 AI 代理说「帮我设置科研简报」，并给出 Google Scholar、ORCID、个人主页、简历，或者几句话描述你的研究。
它会识别你的研究方向、常投期刊和合作者，起草一份配置请你确认，再问你关注哪些会议、经费和机会、发给谁、什么时间发。
收件地址默认是你所用 AI 账号的邮箱（代理知道时），否则会问你；无论哪种情况都经你确认后才写入。
频率可选每天、每周、每两周或每月，并约定具体时间。配置保存在 `~/.research-brief/profile.yaml`。

### 运行

说「运行我的科研简报」。AI 代理会收集、筛选、核实新内容，写成简报并发送，同时在
`~/.research-brief/runs/<周>/` 保存 `brief.md`、`brief.html` 和 `brief.txt`。

### 定时运行

说「每周一早上 7:30 自动运行」。有内置定时功能的 App（Claude 桌面 App、ChatGPT/Codex 桌面 App 的定时任务）直接用它；
否则用 cron 或 Windows 任务计划程序调用 AI 代理的无交互模式（命令见上文）。云端定时任务看不到装在你电脑上的 skill。详见
[scheduling.md](skills/research-brief/references/scheduling.md)。

建议把运行时间定在非工作时间（夜间或清晨）。一次运行要 15–30 分钟，和其他任务一样计入你所用 AI 服务的用量额度；
放在非工作时间运行，白天的额度就留给你自己的工作。到点时电脑需要开着；Windows 任务计划程序可以唤醒睡眠中的电脑来运行
（任务属性「条件」选项卡里的「唤醒计算机运行此任务」）。

## 简报包含什么

没有内容的栏目会直接省略，并用一行说明检查过什么。

| 栏目 | 数据来源 | 说明 |
|---|---|---|
| 本周要点 | 以下各节 | 为你写的简短导语，最重要的一条放最前面 |
| 新论文（每个期刊组一节） | Crossref、OpenAlex | 每组有上限；高产期刊可只保留关键词命中的条目 |
| 其他期刊和预印本 | OpenAlex 发现 | 你的期刊清单之外的相关论文 |
| 另见（仅标题） | Crossref | 标题明显相关、但查不到摘要且页面被拦截的论文，不写摘要 |
| 跟踪页面 | 任意网页 | 例如某刊所有 Analysis 类文章，不论主题 |
| 你的论文和关注的学者 | OpenAlex | 本周引用你论文的新文章（注明引用的是哪篇）；关注学者的新论文 |
| 会议 | 会议官网 | 征稿、截止日期、延期、学生旅费资助；截止前提醒 |
| 经费 | Grants.gov 及你指定的资助方 | 按你的身份判断能否申请 |
| 机会 | 官方网站、网页搜索 | 面向学生和早期研究者的奖学金、实习、职位、奖项、暑期学校 |
| 政策与报告 | 官方网站 | 有重要内容时才出现 |
| 运行说明 | 本次运行 | 筛选了多少、哪些来源失败、建议补充的关键词 |

## 工作原理

```mermaid
flowchart LR
    P[profile.yaml] --> C[collect.py<br/>依次运行下列步骤]
    C --> F1[fetch_papers.py<br/>Crossref + OpenAlex]
    C --> F2[fetch_people.py<br/>引用、关注学者]
    C --> F3[fetch_funding.py<br/>Grants.gov]
    L[(台账：<br/>已报条目、<br/>截止日期、反馈)] --> S
    F1 --> S[AI 代理筛选<br/>并核实]
    F2 --> S
    F3 --> S
    W[网页：跟踪页面、<br/>会议、资助方、<br/>机会、政策] --> S
    S --> B[brief.md] --> R[render_brief.py<br/>HTML + 文本] --> D[Gmail / SMTP /<br/>webhook / 文件]
    B --> L
```

脚本负责确定性的工作：调用接口、判断发表日期、去重、渲染、发送。AI 代理负责判断：
与你研究的相关度、阅读来源、撰写摘要、决定哪些内容最重要。

`collect.py` 一条命令完成校验、日期窗口和各个抓取步骤，24 小时内的输出会复用，并把每一步的状态写入 `collect.json`。

核实有两种模式（`brief.verification`）。**strict**（默认）会打开每篇报道论文的页面。
**standard** 在数据库记录里有标题、DOI、期刊、上线日期和摘要时，直接依据记录写；
头条、跟踪页面、没有摘要或日期存疑的条目仍会打开页面。速度更快，也更省用量。
会议、经费、机会（奖学金、实习、职位）和政策一律在官方页面核实。规则见
[verification.md](skills/research-brief/references/verification.md)。

## 配置

所有设置都在一个 YAML 文件里。节选：

```yaml
topics:
  core:
    - name: "Wildfire smoke and health"
      keywords: ["wildfire smoke", "smoke exposure", "wildfire PM2.5"]
papers:
  groups:
    - name: "Key journals"
      cap: 6
      journals:
        - {name: "Environmental Health Perspectives", issn: ["0091-6765", "1552-9924"]}
        - {name: "Nature Communications", issn: ["2041-1723"], scored_only: true}
opportunities:
  enabled: true
  kinds: [fellowships, internships, summer_schools]
  search_terms: ["air quality postdoc"]
brief: {verification: standard}
delivery: {method: auto, to: ["me@example.edu"], body: glance}
schedule:
  cadence: weekly    # daily | weekly | biweekly | monthly
  day: monday
  time: "07:30"
```

完整说明：[profile-schema.md](skills/research-brief/references/profile-schema.md)。
示例：[油气甲烷排放（博士生）](examples/profiles/oil-gas-methane.yaml)、
[传粉昆虫生态（博士生）](examples/profiles/pollinator-ecology.yaml)、
[临床流行病学（博士后）](examples/profiles/clinical-epidemiology-glp1.yaml)、
[住房与驱逐（社会学博士生）](examples/profiles/housing-eviction-sociology.yaml)、
[大语言模型事实性（计算机博士生）](examples/profiles/nlp-llm-factuality.yaml)、
[空气质量与健康（教师）](examples/profiles/air-quality-health.yaml)、
[水文课题组（团队简报）](examples/profiles/hydrology-lab-team.yaml)。

## 发送方式

`delivery.method: auto` 按下面的顺序尝试，最后退回到文件。

- **邮件连接器**：通过接入 AI 代理的邮件工具，用你自己的账号发送，例如 Claude 的 Gmail 连接器、ChatGPT/Codex App 的 Gmail 插件。
  命令行类的 AI 代理通常没有邮件连接器，改用 SMTP 或 webhook。
- **SMTP**：任意邮箱。Gmail 用应用专用密码；QQ、163 等用授权码。
- **Webhook**：Slack、Discord、Teams、飞书、企业微信，或通用接口。
- **文件**：在运行目录里保存 Markdown、HTML 和纯文本。

`body: glance` 只发一个简短正文（开头的要点），并把完整的 `brief.html` 作为附件，用邮件连接器时能省用量。
`attach_references: true` 会附上 `references.ris` 和 `references.bib`，可导入 Zotero、EndNote、Mendeley。
无人值守运行建议用 SMTP 或 webhook，因为它们直接读文件。详见
[delivery.md](skills/research-brief/references/delivery.md)。

## 在国内使用

- Gmail 连接器或插件不可用时，用 SMTP（QQ 邮箱、163 邮箱的授权码）或飞书 / 企业微信 webhook 发送。
- Crossref、OpenAlex、ORCID 一般可以访问（请自行确认）。
- Grants.gov 只覆盖美国联邦经费。非美国读者请把 `grants_gov` 关掉，在经费部分填写自己的资助方网址。
- OpenAlex 的 key 可以免费申请，见下文「隐私与数据来源」。
- 简报正文语言由 `reader.language` 决定（如 `zh-CN`），论文标题保持原文。

## 根据反馈调整

回复简报时写上条目编号，例如「多来点 C2，少来点 D5」。AI 代理会把反馈记入台账，查看产生这些条目的关键词、主题和期刊，
提出配置修改建议（加一个短语、把关键词移到相邻主题、加排除词、调整上限），你同意后再应用。
见 [tune.md](skills/research-brief/references/tune.md)。

## 隐私与数据来源

- 配置、密钥和历史记录都保存在你电脑上的 `~/.research-brief/`。
- 发往外部服务的只有检索词、ISSN、DOI、作者 ID 和网址，涉及 Crossref、OpenAlex、Grants.gov、ORCID、
  Zotero（仅在你导入文献库时，用你自己的 key）、用于导出参考文献的 `doi.org`，以及 AI 代理为核实内容而打开的网页。
- OpenAlex 不带 key 时，同一 IP 下所有人共用每天 0.10 美元的额度，约 100 次搜索。
  到 https://openalex.org/settings/api 免费申请 key 后每天 1 美元，写进
  `~/.research-brief/secrets.yaml`（`openalex_api_key: …`）。
- 不抓取 Google Scholar。设置时 AI 代理可能读一次你的 Scholar 页面，被拦截就改用 OpenAlex，按姓名和单位查找。
- 邮件只发给配置里写明的地址。

## 常见问题

**适用于哪些 AI 工具？** 在 Claude Code 中开发并完整实测；也能装进任何支持 Agent Skills（`SKILL.md`）、能运行 Python
并能联网搜索的 AI 代理：OpenAI Codex、Gemini CLI、GitHub Copilot、Cursor、OpenCode、Amp 等。见[适用的 AI 工具](#适用的-ai-工具)。

**简报能用其他语言，或者做成双语吗？** 默认是英文。如果你用其他语言和 AI 代理交流，设置时会问你要英文、只用你的语言
（`reader.language`），还是双语：先英文、后你的语言（`brief.second_language`，例如 `zh-CN`）。双语简报里，栏目标题、
导语和每条摘要都有两种语言，日期、链接和数字只写一次。见[中英双语样例](examples/briefs/oil-gas-methane-zh-en/)。

**一定要用 Claude 吗？** 不需要。skill 里的指令写的是所需能力（命令行、网页搜索、网页抓取、有的话再加邮件工具），
不绑定某家的工具名，所以任何支持 Agent Skills、能运行 Python 和网页搜索的 AI 代理都能照着执行。

**为什么有的周「Key journals」是空的？** 那些期刊本周没有与你主题相关的论文。简报不会凑数。

**为什么有些日期写 "Online" 而不是 "Published online"？** Elsevier、Cell Press 和 RSC 不登记上线日期，
这时显示的是 DOI 登记日期，并如实标注。

**为什么出现了上个月的论文？** 属于「新收录」：有些出版社批量登记 DOI（例如 One Earth），论文可能在上线几周后才出现。

**为什么摘要里写 "from the indexed abstract"？** 出版社拦截了程序访问（遇到过 ScienceDirect、Nature、IOP、ACS、AGU、IEA、LBNL），
摘要依据 Crossref 或 OpenAlex 收录的摘要写成。

**OpenAlex 报 429 或额度用完怎么办？** 同一 IP 的每日共享额度用完了。申请免费 key（见隐私一节），或明天再运行。

**会读 Google Scholar 吗？** 从不抓取 Scholar；设置时 AI 代理可能打开一次你的 Scholar 个人页面，其余时候使用 ORCID/OpenAlex。也可以给个人主页或直接描述你的研究。

**一次运行要多久？** 通常 15–30 分钟、50–100 次工具调用。standard 核实模式两者都会减少。放在非工作时间定时运行，就不会和你白天自己用 AI 抢额度（见[定时运行](#定时运行)）。

**Nature Communications 或 PNAS 把筛选清单刷屏了？** 给这些期刊设 `scored_only: true`，只列出关键词命中的标题。

**为什么「发现」里有些奇怪的条目？** 发现功能在整个 OpenAlex 上按关键词搜索。收紧 `exclude_keywords`，并保持默认的发现过滤。

**我是新人，OpenAlex 里没有我的作者记录。** 在 `reader.identity.works` 里列出你论文的 DOI，引用追踪就改用它们。

**邮件连接器太耗用量。** 用 `body: glance` 并附上完整简报，或改用 SMTP（直接读文件，不经过模型）。

## 故障排查

| 现象 | 可能原因 | 处理 |
|---|---|---|
| `No module named yaml` | 没装 PyYAML | `python -m pip install pyyaml` |
| 装了 PyYAML 仍报 `No module named yaml` | 用 `python -I` 运行了脚本（隔离模式看不到用户级的包） | 直接用 `python` 运行 |
| 退出码 2 | 配置有误（配置文件、SMTP 或 webhook 设置） | 看报错信息，运行 `validate_profile.py --profile ...` |
| 打开出版社页面返回 403 | 出版社拦截程序访问 | 属正常；该条改用收录的摘要，或放入「仅标题」 |
| Grants.gov 详情页在抓取工具里失败 | 该站需要浏览器 | 使用 `funding.json` 里已有的详情，脚本已经取到 |
| Claude Code 云端定时任务找不到 skill | 云端任务看不到 `~/.claude/skills` | 改用桌面 App 定时任务，或把 skill 放进仓库的 `.claude/skills/`（或在 claude.ai 账号里启用） |
| OpenAlex 429 或额度错误 | 共享的每日额度用完 | 申请免费 key，或明天再跑 |
| Zotero 导入返回 403 | API key 或库 ID 不对 | 检查 key 的库访问权限，以及数字形式的用户或群组 ID |
| Codex 访问不了数据接口 | 沙盒默认不开网络和网页搜索 | 在沙盒里打开网络访问（`-c sandbox_workspace_write.network_access=true`）和网页搜索（`-c web_search=live`） |
| Copilot CLI 拦截了某个网址 | 该域名不在允许列表里 | 加上 `--allow-url=<host>` |

## 局限

- 很多出版社网站不允许程序访问，这时简报依据数据库收录的摘要写，并会注明。
- 会议、机会和非联邦经费的覆盖程度，取决于你配置的来源和网页搜索的结果。Grants.gov 只覆盖美国联邦经费。
- Crossref 覆盖不好的期刊暂时无法跟踪（见路线图）。
- 每次运行是一个较长的任务，和其他任务一样计入你所用 AI 服务的用量。
- 目前在 Claude Code 中完整实测；欢迎反馈在[其他工具](#适用的-ai-工具)里的使用情况。
- 在以会议和 arXiv 为主的领域（如计算机），没有 ISSN 的会议论文集（ACL、NeurIPS）无法按期刊跟踪；每次主题检索只读前
  50 条结果，所以新论文很多的那一周，简报只能抽样看到其中一部分预印本（见[计算机样例](examples/briefs/nlp-llm-factuality/)）。
- 简报告诉你该读什么，不能代替阅读本身。

## 路线图

本版已完成：webhook 发送、Zotero 文献库导入、RIS/BibTeX 导出、反馈调整、主题订阅、机会栏目、standard 核实模式、一条命令 `collect.py`、
通过 `tools/install.py` 支持所有 Agent Skills 工具。

之后：为以 arXiv 为主的领域提供 arXiv 分类订阅和更深的预印本检索；在 Codex、Gemini CLI、Copilot 和 Cursor 中完整实测；把选中的论文写回 Zotero；为 Crossref 覆盖不好的期刊提供 RSS；更多聊天平台；按领域共享的会议和经费日历。

## 相关项目

- [zotero-arxiv-daily](https://github.com/TideDra/zotero-arxiv-daily)：按 Zotero 文献库推荐每日 arXiv 论文，通过 GitHub Actions 发邮件。
- [claude-scholar daily-paper-generator](https://github.com/Galaxy-Dawn/claude-scholar)：每日 arXiv/bioRxiv 精选，双语摘要。
- [dailypaper-skills](https://github.com/huangkiki/dailypaper-skills)：每日 arXiv 与 Hugging Face 论文写入 Obsidian 笔记。
- [research-article-weekly](https://github.com/aipoch/medical-research-skills)：按关键词生成每周 PubMed 报告。
- [ConferenceWatch](https://github.com/Zsun79/ConferenceWatch) 和 [ai-deadlines](https://github.com/mlciv/ai-deadlines)：AI/ML 会议截止日期。

本项目面向以期刊为主的领域，把论文、同行、会议、经费和政策汇成一封经过核实、按你设定频率发送的邮件。

## 参与贡献

欢迎提 issue 和 PR，尤其欢迎补充新领域的示例配置，以及修正某些出版社元数据出错的问题。
见 [CONTRIBUTING.md](CONTRIBUTING.md) 和 [docs/DESIGN.md](docs/DESIGN.md)；在本仓库里干活的 AI 编程代理请读 [AGENTS.md](AGENTS.md)。

有两个目录只与 Claude Code 有关：`evals/` 采用 Claude Code 的 plugin eval 格式，`.claude-plugin/` 是 Claude Code 插件市场的入口。其他 AI 工具会忽略它们。

## 引用

见 [CITATION.cff](CITATION.cff)，或使用 GitHub 侧栏的 "Cite this repository"。

## 许可证

[MIT](LICENSE)

作者是一名博士生，写这个工具是为了取代自己手工维护的每周提醒提示词；欢迎提 issue，也欢迎其他领域的人贡献配置。
