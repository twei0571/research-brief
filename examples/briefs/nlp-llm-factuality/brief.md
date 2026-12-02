# Weekly Research Brief | 2026-11-23 to 2026-11-29

_Prepared for Example Reader (fictional) · Coverage Monday 2026-11-23 to Sunday 2026-11-29 (America/Los_Angeles) · 230 items screened_

## A. This week

The item most worth your time is an arXiv preprint that audits a claim-level verify-and-revise pipeline against human judgment [C1]. Only 44.7–50.6% of the claims the verifier flagged were true hallucinations, and 35% of the genuine errors left at the end were introduced by the correction step. Two more preprints bear directly on your evaluation work: relative uncertainty ranks for hallucination detection [C2], and length and position bias in LLM judges [C3]. On the calendar, NAACL 2027 commitment closes 23 December [D1] and Ai2's open-model internship takes applications until 8 January [E1].

- **Counts:** 2 journal papers (plus 2 titles only) · 6 from other journals and preprints · 3 conference reminders · 2 opportunities · 2 policy items

## B. New papers: Key venues and Field journals

### [B1] A Word Association Network Methodology for Evaluating Implicit Biases in LLMs Compared to Humans
- **Source:** Journal of Artificial Intelligence Research · Article type not stated · Published online 2026-11-29 · <https://doi.org/10.1613/jair.1.22120>
- **Summary:** The authors build comparable word association networks from aligned datasets produced by English-speaking humans and by LLMs, then measure bias by simulating semantic priming, with three metrics (stereotypes, valence, emotions). Applied to humans and several widely used LLMs, the method finds both convergences and divergences between LLM and human biases on gender, religion, ethnicity, sexual orientation and political party.
- **Relevance:** Medium — an evaluation design that scores models directly against a human baseline.

### [B2] One trial is not enough: Measuring directional consistency and position effects in LLM bias audits
- **Source:** Information Processing & Management · Article type not stated · Online 2026-11-27 · <https://doi.org/10.1016/j.ipm.2026.105290>
- **Summary:** A repeated-trial audit with AB/BA answer-order counterbalancing, applied to six local open-weight and six commercial models on a 200-item forced-choice benchmark (240,000 planned responses, 100 trials per item). The mean position-bias index was .145 for the local models and .038 for the commercial ones, and counterbalancing lowered directional consistency in the local models by 3% to 18%. The authors conclude that repeated trials, answer-order counterbalancing and explicit reporting of abstention belong in LLM audit design.
- **Relevance:** Medium — measurement practice for open-weight model evaluation; position effects of this size can distort benchmark scores.

**Also noted (title only):**
- [Workload-constrained evidence admission for claim verification](https://doi.org/10.1016/j.ipm.2026.105320) · Information Processing & Management · Online 2026-11-28
- [MIKE: a mechanistic interpretability knowledge editing method for large language models](https://doi.org/10.1016/j.ipm.2026.105292) · Information Processing & Management · Online 2026-11-26

## C. Other journals and preprints

### [C1] Mitigating Hallucinations in Medical Question Answering on ESC Cardiology Guidelines: Evaluation and Retrieval Optimization
- **Source:** Preprint (arXiv) · Posted 2026-11-25 · <https://doi.org/10.48550/arXiv.2611.34427>
- **Summary:** The authors ran a five-stage verify-and-revise pipeline (atomic claims checked against retrieved guideline evidence) on 160 internist-approved questions over four ESC cardiology guidelines, under four retrieval configurations and three runs, and manually audited all 606 first-pass refuted claims. Only 44.7–50.6% of flagged claims were true hallucinations, 35% of genuine final errors were introduced by correction, single-run recall of true hallucinations was 35.6–41.2%, and verifier agreement was moderate (kappa = 0.505); the final genuine-error rate was 1.7% of answers. The conclusion is that verifier reliability, not generation, is the limiting factor and must be measured. Not yet peer reviewed.
- **Relevance:** High — claim-level verification with retrieval, evaluated against human judgment, is the core of your research.

### [C2] LoRU: Uncertainty Is Relative in LLM Hallucination Detection
- **Source:** Preprint (arXiv) · Posted 2026-11-26 · <https://doi.org/10.48550/arXiv.2611.36630>
- **Summary:** In long, multi-step generations, preceding context shifts the uncertainty assigned to the same answer, and uncertainty dependence weakens quickly with token distance. LoRU, a training-free plug-in, aggregates uncertainty as relative ranks within sliding windows; across 65 settings it improved AUROC in 76.9% of cases, with an average relative gain of 5.5%. Not yet peer reviewed.
- **Relevance:** High — hallucination detection that can sit on top of the uncertainty estimators you already run on open-weight models.

### [C3] Disentangling and Mitigating Biases in LLM-as-a-Judge Evaluation of Summaries
- **Source:** Preprint (arXiv) · Posted 2026-11-27 · <https://doi.org/10.48550/arXiv.2611.37292>
- **Summary:** Summaries of 200 Guardian Science articles from four open-weight LLMs were compared by four LLM judges. The longer summary won 74% of decided pairs (57% under a fixed length budget), order-swapped comparisons flipped on up to 53% of pairs, and adding an Equal option with reflection cut order disagreement by 44–65% in all eight settings. The authors note that these diagnostics measure judge self-consistency, not agreement with human preference. Preprint; the arXiv record states that it was accepted at EACL 2027 (Main Conference).
- **Relevance:** High — a concrete protocol (length control plus order-swapped judging) for LLM-judge evaluations.

### [C4] Statistical Analysis of Answer Accuracy, Prompt-Structure Sensitivity, and API Cost-Effectiveness: GPT-6 Astra and Claude Opus 5.5 on HLE-Diamond
- **Source:** Mathematics · Article · Published online 2026-11-27 · <https://doi.org/10.3390/math14234371>
- **Summary:** Two models were run on 50 text-only HLE-Diamond questions under three prompt structures with three repetitions (900 trials), with 441 labels verified manually with identifiers masked and uncertainty estimated by a question-cluster bootstrap. Success was 48.7% for GPT-6 Astra and 42.9% for Claude Opus 5.5 (paired difference 5.8 points; 95% interval −6.9 to 18.2), and string-based scoring reversed the observed accuracy ordering.
- **Relevance:** Medium — an example of how the scoring method alone can flip a factual-accuracy comparison.

### [C5] RheumBench: A Specialist-Validated Rubric-Based Benchmark for Evaluating Large Language Models in Rheumatology
- **Source:** Journal of Medical Systems · Research · Published online 2026-11-25 · <https://doi.org/10.1007/s10916-026-02493-z>
- **Summary:** A benchmark of 100 clinical cases with 1,020 case-specific rubric criteria weighted by two board-certified rheumatologists, used to compare four general-purpose LLMs (one open-weight) and six clinical retrieval-augmented systems. A three-LLM judge panel agreed closely with rheumatologist consensus (Cohen's κ = 0.91); the best overall score was 54.0%, and general-purpose LLMs generally outperformed the clinical RAG systems, including certified products.
- **Relevance:** Medium — rubric-based benchmark construction with expert validation of an LLM judge panel.

### [C6] Hallucination in multimodal large language models: a comprehensive review of causes, detection, and mitigation
- **Source:** Artificial Intelligence Review · Article · Published online 2026-11-23 · <https://doi.org/10.1007/s10462-026-11759-4>
- **Summary:** A review that synthesizes 261 peer-reviewed studies (2018–2026) into a six-category taxonomy of multimodal hallucination, evaluates benchmarks such as CHAIR, POPE, MMHal-Bench, AMBER and HallusionBench, and groups detection methods into five paradigms (uncertainty-based, consistency-based, knowledge-grounded, training-free and model-based). It ends with six priority research directions.
- **Relevance:** Medium — useful map if your factuality benchmarks extend to vision-language models.

## D. Conferences

### [D1] NAACL 2027: commitment deadline for ARR October-cycle papers
- **Event:** NAACL 2027 · 1–5 June 2027 · San Francisco, California, USA
- **What:** Commitment of papers reviewed in the ARR October 2026 cycle; notification 2027-02-10; camera-ready 2027-03-03
- **Key date:** 2026-12-23 (Reminder)
- **Link:** <https://2027.naacl.org/calls/main_conference_papers/>
- **Summary:** If you submitted to ARR's October cycle, commit the reviewed paper to NAACL 2027 by 23 December, 11:59 pm UTC-12.
- **Note:** The ARR dates page (<https://aclrollingreview.org/dates>) lists the same commitment date for COLING 2027; the October cycle's author response ran 24–30 November.

### [D2] NAACL 2027: system demonstration papers due 4 December
- **Event:** NAACL 2027 · 1–5 June 2027 · San Francisco, California, USA
- **What:** System demonstration submission; notification 2027-02-10
- **Key date:** 2026-12-04 (Reminder)
- **Link:** <https://2027.naacl.org/>
- **Summary:** The demo track closes two days after this brief, at 11:59 pm UTC-12; it suits a benchmark or evaluation toolkit that is ready to show.

### [D3] ICML 2027: create an OpenReview profile by 31 December
- **Event:** ICML 2027 · 31 July to 6 August 2027 · location not stated on the dates page
- **What:** Suggested OpenReview account creation deadline; abstracts due 2027-01-14 and full papers 2027-01-22 (anywhere on Earth)
- **Key date:** 2026-12-31 (Reminder)
- **Link:** <https://icml.cc/Conferences/2027/Dates>
- **Summary:** If any co-author lacks an OpenReview profile, ICML suggests creating it by 31 December, ahead of the 14 January abstract deadline.

## E. Opportunities

### [E1] Research Internship, Open Ecosystem
- **Kind:** Internship
- **Who:** Allen Institute for AI (Ai2) · Seattle, WA, on site · 12 weeks, flexible start in 2027
- **Who can apply:** Students pursuing a doctorate in computer science or a similar field (the posting also invites master's and undergraduate students with a strong research background); visa sponsorship is available.
- **Deadline:** 2027-01-08, 11:00 pm Pacific Time (Reminder)
- **Link:** <https://job-boards.greenhouse.io/thealleninstitute/jobs/8319350>
- **Summary:** Work with the team behind the fully open Olmo and Molmo models on training, data curation, post-training and evaluation; the listed PhD pay is $140,000 (annual rate). It matches your experiments on open-weight models.
- **Note:** The posting is on Ai2's applicant board, linked from Ai2's own careers page (<https://allenai.org/careers>).

### [E2] Human-Centered AI Research Intern, Human Language Models
- **Kind:** Internship
- **Who:** Toyota Research Institute · Los Altos, CA, hybrid in office · 12 weeks, Summer 2027
- **Who can apply:** PhD students in AI/ML, computer science, computational social science or a related field; year of study and work authorization not stated.
- **Deadline:** not stated on the posting (rolling)
- **Link:** <https://jobs.lever.co/tri/d4184c04-b963-489a-9a0b-91bc57d6267e>
- **Summary:** A paid internship ($45–65 per hour for California-based roles) on methods for evaluating how well language models capture individual differences and diverse human perspectives; "LLM evaluation and benchmarking" is listed as a relevant area.
- **Note:** The posting is on TRI's applicant board, linked from TRI's internship page (<https://www.tri.global/tri-internship-program>).

## F. Policy and reports

### [F1] Practices for Evaluating SI-Driven Uplift (NIST SP 2400-801, initial public draft)
- **Source:** NIST Center for Advancing Innovation and Standards for Super Intelligence (CAISSI) · Draft Special Publication for public comment · Published 2026-11-24 · <https://www.nist.gov/news-events/news/2026/11/towards-best-practices-evaluating-si-driven-uplift>
- **Summary:** Preliminary best practices for uplift evaluations, which measure how deploying a super intelligence (SI) system affects people and organizations, organized as objectives and hypotheses, study design and execution, and reporting. Comments are open until 2027-02-22; the companion document NIST AI 800-2 covers automated benchmark evaluations.
- **Relevance:** Medium — federal guidance on human-study evaluation design, open for comment.

### [F2] Attack policy selection can make monitor evaluations misleading
- **Source:** UK AI Security Institute · Blog post summarizing a research paper · Published 2026-11-23 · <https://www.aisi.gov.uk/blog/attack-policy-selection-can-make-monitor-evaluations-misleading>
- **Summary:** The same monitor missed 0.2% to 23% of successful attacks depending on the attack policy used to generate the test transcripts. The authors conclude that monitor evaluations on synthetic transcripts cannot on their own provide assurance that monitors will catch harmful activity in deployment.
- **Relevance:** Medium — a measured case of test-set construction changing an evaluation's headline number.

## Run notes

- Window: Mon 2026-11-23 to Sun 2026-11-29 (America/Los_Angeles); compiled 2026-12-02.
- Screened: 43 journal items from 12 journals (TACL had none this week), 58 items from 144 OpenAlex search results (32 journal papers and 26 arXiv preprints), 43 topic-feed papers, 6 conference sites, 86 Grants.gov records, 3 funder pages, 3 opportunity pages plus 2 web searches, 5 policy sources.
- Verification: standard; 2 of 8 papers reported from records.
- Not reachable: ScienceDirect (HTTP 403) for the two Information Processing & Management titles listed as title only; a Google Careers internship posting did not render and was left out.
- Checked, nothing new: Funding (no Grants.gov record new in the window or suited to a student within 45 days; NSF Future CoRe next target date 2027-02-04 recorded; NAIRR Pilot allocations open with monthly review; Schmidt Sciences has no open call) · ACL 2027 (ARR submission deadline 2027-01-04 recorded; it enters the 30-day reminder window next week) · EMNLP 2027 and COLM 2027 (no call yet) · Google PhD Fellowship and NVIDIA Graduate Fellowship (cycles closed) · OECD, European Commission AI Office, Stanford HAI.
- Skipped as previously reported: 0 (first brief).
- Left out by caps: 5 more relevant arXiv preprints.
- Coverage: each OpenAlex topic search reads its first 50 results, which this week was 144 of about 3,959 matching works, so most new arXiv papers on your topics were not screened. ACL, EMNLP and NAACL proceedings have no ISSN and are not tracked as journals.
- Suggestions: raise papers.preprints.cap to 6; raise conferences.remind_within_days to 45 so paper deadlines appear earlier; add the keyword "sycophancy" (it would have matched an Information Processing & Management title this week).
