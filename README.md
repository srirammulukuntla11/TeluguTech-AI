# TeluguTech AI — Bilingual Technical Learning Assistant

**TeluguTech AI** is a bilingual Telugu–English technical learning assistant for beginner engineering students, powered by the Adaption-improved CS tutorials dataset and a Gemini-based Retrieval-Augmented Generation (RAG) system.

## Live Demo

- **Live Application:** https://telugu-tech-ai.vercel.app/
- **GitHub Repository:** https://github.com/srirammulukuntla11/TeluguTech-AI

---

## 1. Project Overview

TeluguTech AI helps beginners understand core programming and computer science concepts in **Telugu (`తెలుగు`)**, **English**, and **Tenglish (Telugu–English mixed)** across Python, Java, SQL & Databases, Data Structures & Algorithms (DSA), Artificial Intelligence (AI), and Machine Learning (ML).

Rather than fine-tuning or training a custom model, the project focuses on **dataset quality engineering, reproducible bilingual dataset evaluation, manual quality auditing, and grounded retrieval-augmented generation (RAG)**.

---

## 2. Problem Statement

Beginner undergraduate and diploma engineering students from Telugu-speaking backgrounds often struggle with:
- Technical learning resources written solely in dense English jargon.
- General-purpose LLM answers that mix unintended foreign scripts, use unnatural machine-translated Telugu, or omit beginner-friendly examples and runnable code.
- Overly verbose explanations (often 5,000–9,000+ characters) that overwhelm first-time learners.

---

## 3. Solution

TeluguTech AI addresses this with a two-part engineering approach:
1. **Dataset Improvement & Transparent Evaluation (`datasets/`, `evaluation/`, `results/`):** Compared an Adaption-created original instruction dataset (`1,000` records) against an Adaption-improved tutorial dataset (`1,000` records) using identical automated inspection, Unicode/script checks, duplicate detection, quality heuristics, and a manual audit + cleaning plan.
2. **Dataset-Driven Bilingual Web Assistant (`assistant/`):** A responsive Next.js + TypeScript + Tailwind CSS application that retrieves the top relevant tutorials from `datasets/improved/telugu_eng_cs_tutorials.jsonl` using language-aware BM25 scoring and grounds Gemini responses on the server.

---

## 4. Key Features

- **Multilingual Student Input & Output:** Supports Telugu Unicode script (`తెలుగు`), simple English, and natural Tenglish, with an in-app language preference selector (`Auto`, `Bilingual`, `Telugu Script Focus`, `Tenglish Mixed`, `Simple English`).
- **Core CS Subject Coverage:** Python, Java, SQL & Databases, Data Structures & Algorithms, AI, and Machine Learning.
- **Language-Aware Bilingual RAG:** Prioritizes matching programming languages (Java, Python, SQL), expands bilingual CS synonyms (e.g., `లూప్` ↔ `loop`, `జాయిన్` ↔ `join`, `ఇన్‌హెరిటెన్స్` ↔ `inheritance`), and penalizes cross-language mismatches.
- **Honest Out-of-Scope Handling:** When no close tutorial match exists in the improved dataset, the assistant explicitly states that the topic is not covered by the retrieved learning materials and answers using general CS knowledge.
- **Clean Student-Facing UI:** Minimal header, welcome guide, 5 suggested starter questions, formatted code blocks with copy button, expandable `"View sources"` note, and mobile/desktop responsiveness.
- **Reproducible Evaluation & Audit Suite:** Modular Python pipeline generating JSON/CSV/Markdown reports, multi-panel visualization charts, a flagged-record register, and a non-double-counted cleaning plan.

---

## 5. Technology Stack

- **Frontend & Web App:** Next.js (App Router), React, TypeScript, Tailwind CSS, Lucide Icons
- **AI Generation:** Google Gemini API via `@google/genai` (`gemini-3.5-flash-lite` default, server-side only)
- **Retrieval Engine:** Custom in-memory UTF-8 JSONL parser + BM25 & bilingual synonym scorer (no external vector DB or paid infrastructure)
- **Dataset Evaluation & Audit:** Python 3, `pandas`, `matplotlib`, `numpy`
- **Deployment Target:** Vercel (Serverless Node.js runtime)

---

## 6. How TeluguTech AI Works

1. A student asks a question in Telugu, English, or Tenglish (or clicks a suggested question card).
2. The frontend sends the request to the server-side `POST /api/chat` route.
3. The retriever searches the cached `1,000` records from `datasets/improved/telugu_eng_cs_tutorials.jsonl` and selects up to `3` relevant tutorials.
4. Bounded excerpts from the retrieved tutorials (or an explicit no-match notice) and the student's question are passed to Gemini on the server using `GEMINI_API_KEY`.
5. Gemini produces a beginner-friendly bilingual explanation formatted with definitions, step-by-step examples, and fenced code blocks where relevant.

---

## 7. Adaption Dataset Creation & Improvement Workflow

Both dataset versions contain **`1,000` records per version** and are intended as **Telugu–English bilingual** computer science learning datasets:

- **[Original Dataset](datasets/original/telugu_eng_cs_instructions.jsonl) (`1,000` records):** Created using **Adaption Invent** (`enhanced_prompt`, `enhanced_completion`).
- **[Improved Dataset](datasets/improved/telugu_eng_cs_tutorials.jsonl) (`1,000` records):** Processed from the original dataset using **Adaption Adapt**, incorporating **persona injection** (`persona_injection`) and **agentic checklist evaluation** (`checklist_markdown`, `checklist_reasoning`, `checklist_total_score`, `checklist_max_score`). Compared with Original (`avg 5,541.67` chars), Improved completions are more concise (`avg 2,482.34` chars).
- **Language Scope Note:** While the datasets are intended to be **Telugu–English bilingual**, individual records do not all contain exclusively Telugu and English (for example, Original `#521` / Improved `#347` are English-only and embed multilingual examples from a third-party dataset card, and heuristic script checks flagged unintended-script or `U+FFFD` leakage in `77` Original and `75` Improved records).
- **Manual Audit & Cleaning Plan (`results/manual_audit.md`, `results/flagged_records.csv`, `results/dataset_cleaning_plan.md`):** Both datasets were audited without modification, flagging `792` records (`544` Original, `248` Improved) for review and documenting a phased Type A/B/C cleaning plan while keeping source JSONL files strictly untouched.

---

## 8. Dataset-Driven Retrieval (RAG) Architecture

```
Student Query (Telugu / English / Tenglish)
        │
        ▼
  POST /api/chat  (Next.js Server Route)
        │
        ├──► dataset.ts: Cached UTF-8 JSONL Loader
        │      └─► datasets/improved/telugu_eng_cs_tutorials.jsonl (1,000 records)
        │
        ├──► retrieval.ts: Language-Aware BM25 + Bilingual Synonym Retriever
        │      ├─► Tokenizes English, Telugu Unicode, Tenglish & removes boilerplate
        │      ├─► Applies Java / Python / SQL match bonuses & cross-language penalties
        │      └─► Selects top 3 bounded excerpts + hasRelevantSupport flag
        │
        └──► gemini.ts: @google/genai (Server-Only, GEMINI_API_KEY)
               ├─► Grounded in retrieved examples when hasRelevantSupport = true
               └─► Explicitly notes general CS knowledge when hasRelevantSupport = false
```

---

## 9. Before-and-After Evaluation Results

Two **separate, independent evaluation systems** were used to inspect the `1,000`-record Original and `1,000`-record Improved datasets. Their scores measure different criteria and are reported separately below. **No model training or fine-tuning was performed.**

### 9.1 Adaption Platform Dashboard Evaluation

The Adaption workspace dashboard evaluates original versus adapted text quality and assigns its own grade and percentile ranking:

| Adaption Dashboard Metric | Original | Improved (Adaptive) | Change |
|---|---:|---:|---:|
| Text Quality Score | `9.0` | `8.7` | `-3.3%` |
| Grade | `B` | `B` | Unchanged |
| Percentile | `31.5` | `33.0` | `+1.5` |

### 9.2 Independent Repository Evaluation (`evaluation/main.py`)

Both datasets (`1,000` records each) were evaluated identically using [evaluation/main.py](evaluation/main.py) across completeness, exact/near-duplicate rates, Telugu Unicode & unintended-script heuristics, prompt–completion lexical recall, length adequacy, topic coverage, and code block formatting (see [Evaluation Summary](results/evaluation_summary.md)).

> **Important Note:** The `92.91 → 97.18` score below comes from our **independent Python evaluation pipeline**, not from the Adaption dashboard. It is an **overall automated quality indicator** combining structural completeness, uniqueness, script heuristics, target answer-length band, lexical overlap, and metadata/formatting checks—**not** model accuracy, human-verified language quality, or verified technical correctness.

| Category | Metric | Original | Improved | Delta (Imp - Orig) |
|---|---|---:|---:|---:|
| Score (0–100) | 1. Dataset Completeness | 100.00 | 100.00 | +0.00 |
| Score (0–100) | 2. Prompt Uniqueness | 100.00 | 100.00 | +0.00 |
| Score (0–100) | 3. Completion Uniqueness | 100.00 | 100.00 | +0.00 |
| Score (0–100) | 4. Language Consistency *(heuristic)* | 93.62 | 91.36 | -2.26 |
| Score (0–100) | 5. Answer Length Adequacy | 68.92 | 99.60 | +30.68 |
| Score (0–100) | 6. Topic Coverage | 83.53 | 83.35 | -0.18 |
| Score (0–100) | 7. Metadata Availability *(schema only)* | 0.00 | 100.00 | +100.00 |
| Score (0–100) | **8. Overall Automated Quality Indicator** | **92.91** | **97.18** | **+4.27** |
| Inspection | Avg Completion Length (chars) | 5,541.67 | 2,482.34 | -3,059.33 |
| Inspection | Excessively Lengthy (`> 4,500` chars) | 73.90% | 1.30% | -72.60% |
| Language | Bilingual Consistency Rate *(heuristic)* | 94.50% | 90.60% | -3.90% |
| Language | Unintended Script or `U+FFFD` Records | 77 | 75 | -2 |
| Quality | Repetitive Content Records | 75 | 20 | -55 |
| Quality | Prompt–Completion Lexical Recall (`>= 0.20`) | 99.80% | 95.10% | -4.70% |
| Code | Records With Fenced Code | 92.80% | 79.20% | -13.60% |
| Code | Code Format Clean Rate (among fenced) | 98.71% | 99.49% | +0.78% |

![Dataset Comparison Chart](results/dataset_comparison.png)

---

## 10. Evaluation Limitations

1. **Divergence Between Adaption Dashboard and Independent Heuristic Scores:** Adaption's dashboard reported a `-3.3%` change in text quality (`9.0 → 8.7`, Grade `B → B`, Percentile `31.5 → 33.0`), whereas our independent repository indicator rose from `92.91` to `97.18` primarily because the `800–4,000` character adequacy band (`68.92 → 99.60`) and `Metadata Availability` (`0.00 → 100.00`) heavily reward concise length and schema metadata. Neither system alone establishes human-verified educational quality.
2. **No Automated Technical Accuracy Verification:** Structural checks, delimiter balance, and `checklist_total_score` metadata do not verify whether code compiles or whether CS concepts are explained accurately (`65` Improved records scored `100%` on `checklist_total_score` despite containing `U+FFFD` or foreign-script leakage).
3. **Heuristic Language Checks & Leakage:** Automated Telugu/English script heuristics do not measure translation naturalness or grammatical correctness, and they confirm that not all records stay strictly within Telugu and English (`U+FFFD` replacement characters appear in `5` Original and `10` Improved records, unintended scripts appear in `72` Original and `65` Improved records, and some records such as Original `#521` / Improved `#347` are English-only with multilingual examples; see [results/manual_audit.md](results/manual_audit.md)).
4. **Persona & Domain Metadata Artifacts:** In the Improved dataset, `975/1,000` `persona_injection` fields inject fabricated age/experience or location details, and `11` specify non-CS domains (`medical`, `art`, `market-analysis`, `career-workplace`, `language`); these metadata fields are ignored by the assistant's runtime retriever.
5. **Lexical Relevance Dilution:** Word-overlap recall underestimates relevance on long boilerplate-wrapped prompts or cross-script English-to-Telugu explanations (`39` of `49` Improved low-recall flags were verified as semantically on-topic).
6. **Heuristic Length & Code Checks:** The `800–4,000` character adequacy band is a heuristic for beginner study guides, and `136` fewer Improved records include fenced code blocks (`27` of `250` topic-matched pairs omitted fenced code present in Original).

---

## 11. Application Screenshots

Static UI screenshot files are not stored in this repository. You can test the live interface at https://telugu-tech-ai.vercel.app/ or watch the recorded walkthrough in [submission_materials/TeluguTech_AI_Demo.mp4](submission_materials/TeluguTech_AI_Demo.mp4).

---

## 12. Local Installation and Setup

### A. Run the Web Assistant (`assistant/`)

```bash
cd assistant
npm install
cp .env.example .env.local
```

Add your Gemini API key to `assistant/.env.local`, then start the dev server:

```bash
npm run dev
```

Open `http://localhost:3000` in your browser.

### B. Run Dataset Evaluation & Manual Audit (`evaluation/`)

From the repository root:

```bash
pip install -r requirements.txt
python evaluation/main.py
python evaluation/manual_audit.py
```

---

## 13. Gemini API Configuration

1. Create a Gemini API key in [Google AI Studio](https://aistudio.google.com/).
2. Copy `assistant/.env.example` to `assistant/.env.local` and set:
   ```env
   GEMINI_API_KEY=your_actual_gemini_api_key
   ```
3. Optional: override the model via `GEMINI_MODEL` (defaults to `gemini-3.5-flash-lite`, with fallback to `gemini-3.5-flash` and `gemini-3.8-flash` on `404`/`503`).
4. `GEMINI_API_KEY` is read exclusively on the server (`assistant/src/lib/gemini.ts`) and is excluded from Git via `.gitignore`.

---

## 14. Vercel Deployment Instructions

1. Import `https://github.com/srirammulukuntla11/TeluguTech-AI` in **Vercel → Add New Project**.
2. Under **Project Settings → General**:
   - Set **Root Directory** to `assistant`.
   - Enable **"Include source files outside of the Root Directory in the Build Step"** so `assistant/next.config.ts` (`outputFileTracingIncludes`) bundles `../datasets/improved/telugu_eng_cs_tutorials.jsonl` for `/api/chat` and `/api/health` without exposing it under `public/`.
3. Under **Project Settings → Environment Variables**, add `GEMINI_API_KEY`.
4. Click **Deploy**, then verify `/api/health` returns `{"status":"ok","validRecords":1000,"geminiConfigured":true}`.

---

## 15. Project Folder Structure

```text
TeluguTech-AI/
├── assistant/                              # Next.js App Router web application
│   ├── public/                             # Static SVG assets (dataset is NOT in public/)
│   ├── src/
│   │   ├── app/
│   │   │   ├── api/
│   │   │   │   ├── chat/route.ts           # Server-side RAG + Gemini chat endpoint
│   │   │   │   └── health/route.ts         # Dataset & config status check
│   │   │   ├── globals.css
│   │   │   ├── layout.tsx
│   │   │   └── page.tsx
│   │   ├── components/
│   │   │   ├── MarkdownRenderer.tsx        # Markdown + fenced code block renderer
│   │   │   └── TeluguTechApp.tsx           # Student-facing bilingual chat UI
│   │   └── lib/
│   │       ├── dataset.ts                  # Safe UTF-8 JSONL parser & cache
│   │       ├── gemini.ts                   # Server-only @google/genai client
│   │       └── retrieval.ts                # Language-aware BM25 + bilingual retriever
│   ├── tests/
│   │   └── verify-rag.ts                   # Parser & retrieval regression test suite
│   ├── .env.example
│   ├── next.config.ts
│   ├── package.json
│   └── README.md
├── datasets/
│   ├── original/
│   │   └── telugu_eng_cs_instructions.jsonl
│   └── improved/
│       └── telugu_eng_cs_tutorials.jsonl
├── evaluation/                             # Python dataset evaluation & audit scripts
│   ├── comparison.py
│   ├── dataset_loader.py
│   ├── dataset_statistics.py
│   ├── duplicate_analysis.py
│   ├── language_analysis.py
│   ├── main.py
│   ├── manual_audit.py
│   └── quality_checks.py
├── results/                                # Verified evaluation & audit outputs
│   ├── dataset_cleaning_plan.md
│   ├── dataset_comparison.csv
│   ├── dataset_comparison.json
│   ├── dataset_comparison.png
│   ├── evaluation_summary.md
│   ├── flagged_records.csv
│   ├── improved_report.json
│   ├── manual_audit.md
│   └── original_report.json
├── .gitignore
├── LICENSE
├── README.md
└── requirements.txt
```

---

## 16. Team Members

- **Sriram Mulukuntla** (`@srirammulukuntla11`) — Solo Developer (Dataset evaluation, manual audit, RAG retrieval engine, full-stack Next.js & Gemini integration)

---

## 17. Credits & Dataset Source / Licence Information

- **Original Dataset Source:** [`datasets/original/telugu_eng_cs_instructions.jsonl`](datasets/original/telugu_eng_cs_instructions.jsonl) (`1,000` records) was created using **Adaption Invent** for the Adaption Dataset Challenge.
- **Improved Dataset Source:** [`datasets/improved/telugu_eng_cs_tutorials.jsonl`](datasets/improved/telugu_eng_cs_tutorials.jsonl) (`1,000` records) was improved using **Adaption Adapt** (with persona injection and agentic checklist evaluation) for the Adaption Dataset Challenge.
- **Code Licence:** Original project source code in this repository is licensed under the **MIT License** (see [`LICENSE`](LICENSE)). The MIT License applies to the project's original source code only. It does not apply to the datasets or third-party materials, which remain subject to their respective source and licence terms.
- **Dataset Licence Status:** No blanket licence is currently assigned to the complete datasets (there is no `datasets/LICENSE` file). A blanket permissive licence such as `CC BY 4.0` has not been applied across the full datasets because underlying seed-source origins/terms remain unverified outside the exported files and third-party restricted content is present. Unverified underlying seed-source terms are not presented as verified.
- **Third-Party Content & Restrictions:** **Original record `#521`** (`datasets/original/telugu_eng_cs_instructions.jsonl`) and **Improved record `#347`** (`datasets/improved/telugu_eng_cs_tutorials.jsonl`) contain or summarize the third-party **Bactrian-X** dataset card (`https://github.com/mbzuai-nlp/Bactrian-X`), which carries a **Creative Commons NonCommercial (`CC BY-NC 4.0`)** restriction. The identified Bactrian-X-derived material is subject to the upstream CC BY-NC 4.0 licence. Other applicable third-party and source-platform terms must also be respected.
- **LLM & Web Frameworks:** Powered at inference time by the Google Gemini API (`@google/genai`), Next.js, React, and Tailwind CSS.

---

## 18. Submission Materials

1. [Before-and-After Evaluation Report](submission_materials/TeluguTech_AI_Before_After_Evaluation.pdf)
2. [Demo Video](submission_materials/TeluguTech_AI_Demo.mp4)
