# Sample brief: bilingual (English and Chinese) · 双语示例（英文与中文）

The [energy and environment sample](../oil-gas-methane/) written as a bilingual brief, the way
the skill writes one when the profile has `brief.second_language: zh-CN`
([profile](../../profiles/oil-gas-methane.yaml) plus that one line).

Same week, same twelve items and the same English text as the one-language brief. Section
headings show both languages; the opening paragraph and every summary and relevance line are
repeated in Chinese, and each paper gets a translated title. Dates, links, amounts and IDs appear
once, so the two versions cannot disagree. The Run notes stay in English.

How it was made: the verified English brief was rewritten by the skill following the
"Bilingual briefs" rules in `references/sections.md`; no item was added, dropped or changed.
Every number in the Chinese text was compared with the English text. One line was added by
hand afterwards: the Chinese version of the [E1] note, which the rules now require.

本示例与[能源与环境示例](../oil-gas-methane/)是同一周、同样的 12 条内容和同样的英文正文，只是按
`brief.second_language: zh-CN` 写成中英双语：栏目标题中英并列，导语和每条的摘要、相关性说明都附有中文，
论文另附中文标题；日期、链接、金额和编号只写一次，两种语言不会互相矛盾；运行说明保留英文。

After the run, the title line was set to the skill's default title, "Research Brief", and the
HTML and text files were rendered again; nothing else in the brief was changed.

- [brief.md](brief.md) · [brief.html](brief.html) · [brief.txt](brief.txt) ·
  [brief_glance.html](brief_glance.html) / [brief_glance.txt](brief_glance.txt)
- [screenshot.png](screenshot.png): the top of the HTML as an email client shows it
- [../oil-gas-methane/run/](../oil-gas-methane/run/): the log and screening list of the English
  run this brief was written from
