# LoeLM Modern English Data Sources & License Audit

All datasets used in LoeLM's modern English pipeline (`loelm/prepare_modern_corpus.py`, `loelm/prepare_dialogue_data.py`, `loelm/create_division_curriculum.py`) are trained **100% from scratch** with no pretrained third-party weights and no external AI API outputs.

Every source below was checked directly against its repository `LICENSE` / `LICENSE.md` / copyright notice (never inferred from public downloadability).

## Included Commercially Reusable Sources (Pinned Commit SHAs)

| Source Slug | GitHub Repository | Branch | Pinned Commit SHA | Verified License | Commercial Reuse | Content Role |
|---|---|---|---|---|---|---|
| `the-turing-way` | `the-turing-way/the-turing-way` | `main` | `abfcc286b9b66694695a81002b88ae1a7b574f39` | CC BY 4.0 | Yes (attribution) | Modern science, research, ethics & collaboration prose |
| `gsa-plainlanguage` | `GSA/plainlanguage.gov` | `main` | `fd7694740f19c0ed20ed71c2dd1dc92699e920fa` | US Public Domain / CC0 1.0 | Yes | Clear modern English writing guides |
| `18f-content-guide` | `18F/content-guide` | `18f-pages` | `1b1723d3d5b8f91d92c16487c88b56265dc0ec3a` | US Public Domain / CC0 1.0 | Yes | Everyday plain-English tone & clarity |
| `18f-methods` | `18F/methods` | `main` | `6628c6f090ff20ad32ae81e25f2743d33e82292d` | US Public Domain / CC0 1.0 | Yes | Research & design explanations |
| `18f-ux-guide` | `18F/ux-guide` | `main` | `e6698db059b46f84bc97e600935e334a945b2cc5` | US Public Domain / CC0 1.0 | Yes | User experience explanations |
| `18f-accessibility` | `18F/accessibility` | `18f-pages` | `481ba7ff8101e2b48b4de8b31345212215aa1589` | US Public Domain / CC0 1.0 | Yes | Accessibility explanations |
| `carpentries-instructor` | `carpentries/instructor-training` | `main` | `de88d17a318fe936be9ddadd5d070b496c110f30` | CC BY 4.0 | Yes (attribution) | Teaching, learning & pedagogy |
| `swcarpentry-shell-novice` | `swcarpentry/shell-novice` | `main` | `d9a25b64b8e71ea4ddfb962eebb60659d2719625` | CC BY 4.0 | Yes (attribution) | Step-by-step computing lessons |
| `swcarpentry-git-novice` | `swcarpentry/git-novice` | `main` | `13568b4aa711cc24ee1373075d0b8a00abf0b453` | CC BY 4.0 | Yes (attribution) | Version control explanations |
| `swcarpentry-python-inflammation` | `swcarpentry/python-novice-inflammation` | `main` | `c3708dae3c6db02d0a6b59c8edd8548737413aa2` | CC BY 4.0 | Yes (attribution) | Python & data analysis lessons |
| `swcarpentry-python-gapminder` | `swcarpentry/python-novice-gapminder` | `main` | `f0a25e447b0eb90672fc63f56ccc06b6f718dee8` | CC BY 4.0 | Yes (attribution) | Plotting & data lessons |
| `datacarpentry-python-ecology` | `datacarpentry/python-ecology-lesson` | `main` | `535175e8d5e9dc94a2b75bc3f95fcd0e1aeae313` | CC BY 4.0 | Yes (attribution) | Ecology & tabular data lessons |
| `datacarpentry-sql-ecology` | `datacarpentry/sql-ecology-lesson` | `main` | `f04d588e3f2c2bb2169b1b1b3473cd6daaadb317` | CC BY 4.0 | Yes (attribution) | SQL & database lessons |
| `datacarpentry-r-socialsci` | `datacarpentry/r-socialsci` | `main` | `6631734216e6d6d80daf55dcf37de57a7a3c40f5` | CC BY 4.0 | Yes (attribution) | Social-science data lessons |
| `librarycarpentry-overview` | `librarycarpentry/lc-overview` | `main` | `2d0ac2f105e8d41f8569d3b0cdb76e8ed560c2b4` | CC BY 4.0 | Yes (attribution) | Research/library data literacy |
| `google-styleguide` | `google/styleguide` | `gh-pages` | `c0dac57f2c52b7ddd228d5ffdf4040436f4d8880` | CC BY 3.0 | Yes (attribution) | Technical writing (`docguide/`) |
| `google-taskmaster` (TM-1, TM-2, TM-4) | `google-research-datasets/Taskmaster` | `master` | `d92cb6af3005f1dc09c39e75e7daf4a04905e00b` | CC BY 4.0 | Yes (attribution) | Human everyday multi-turn dialogues (`User:`/`Assistant:`). TM-3 omitted to preserve domain balance. |
| `tideswellgroup/multilingual-classics-markdown` | `tideswellgroup/multilingual-classics-markdown` | `main` | `9b46e42725b2a7409d057eed93498682a3801099` | CC0 1.0 | Yes | Small training slice (~10%); *Anne of Green Gables* (`classics/test.txt`) remains strictly held out |
| First-party LoeLM assistant & curriculum data | This repository | — | — | Repo first-party | Yes | Original general Q&A, teaching, honesty, safety, multi-turn follow-ups, `division-v1` curriculum |

## Excluded / Rejected Non-Commercial Sources

| Repository | Verified License | Reason Excluded |
|---|---|---|
| `openstax/osbooks-psychology`, `osbooks-astronomy`, `osbooks-american-government`, `osbooks-biology-bundle` | CC BY-NC-SA 4.0 | Non-commercial restriction |
| `progit/progit2` | CC BY-NC-SA 3.0 | Non-commercial restriction |
| `facebookresearch/LIMA` | CC BY-NC-SA 4.0 | Non-commercial restriction |
| `tatsu-lab/stanford_alpaca` | CC BY-NC 4.0 | Non-commercial restriction |

## Optional External CI Sources (Not Reachable From Sandbox)

The sandbox only allows outbound access to GitHub, npm, and PyPI. In GitHub Actions, the following commercially permissive Hugging Face datasets can be optionally audited and added in a future phase:
- `databricks/databricks-dolly-15k` (**CC BY-SA 3.0**, human-written instructions & responses; note share-alike obligation if redistributing derivative dataset)
- `OpenAssistant/oasst1` (**Apache 2.0**, multilingual human assistant conversations — filter to `lang == "en"` and high review rank)

## Leakage Prevention & Deduplication Rules

1. **Whole-document / whole-conversation splitting:** Markdown prose is split deterministically by SHA-256 of document ID (`85% train / 7.5% val / 7.5% test`). Taskmaster conversations are split by SHA-256 of `conversation_id` **before** building either pretraining or dialogue SFT data — guaranteeing zero turn leakage.
2. **Exact & paragraph-level deduplication:** Duplicate documents and repeated site boilerplate paragraphs (footers, notices, callouts) are removed globally across sources.
3. **Repository boilerplate filtering:** `.github/`, PR/issue templates, contributor lists, bibliographies, glossaries, licenses, changelogs, YAML frontmatter, Liquid tags, HTML comments, tables, URLs, and fenced code blocks are stripped before tokenization.
4. **Separate frozen benchmarks:** `loelm/data/classics/test.txt` (*Anne of Green Gables*), `loelm/data/instructions-v3/test.jsonl` (40 chat + 3,427 arithmetic facts), `loelm/data/dialogue-v1/knowledge_eval.jsonl` (50 unseen prompts), and `loelm/data/division-v1/test.jsonl` (261 disjoint division problems) are never seen during training.
5. **Attribution:** Any published redistribution of a model or derived dataset built with CC BY 4.0 / CC BY 3.0 sources must include attribution to The Turing Way Community, The Carpentries / Software / Data / Library Carpentry, Google LLC (Taskmaster-1/2/4 and Google Style Guides), and link to the applicable Creative Commons licenses.
