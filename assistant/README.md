# TeluguTech AI — Bilingual Technical Learning Assistant

**TeluguTech AI** is an AI-powered educational web application built for the **Adaption Dataset Challenge**. It helps beginner engineering students (Diploma, B.Tech, and CS beginners) learn programming and core computer science topics in **Telugu (`తెలుగు`)**, **English**, and **Tenglish (Telugu–English mixed)** using Retrieval-Augmented Generation (RAG) over the Adaption-improved dataset.

---

## Features

- **Bilingual CS Tutor:** Understands and explains concepts in Telugu Unicode script, simple English, and natural Tenglish.
- **Supported Subjects:** Python, Java, SQL & Databases, Data Structures & Algorithms (DSA), Artificial Intelligence (AI), and Machine Learning (ML).
- **Lightweight RAG Grounding:** Retrieves the top relevant examples from `../datasets/improved/telugu_eng_cs_tutorials.jsonl` at runtime using BM25-style scoring + bilingual synonym expansion.
- **Honest Out-of-Scope Handling:** When no matching tutorial exists in the improved dataset, Gemini explicitly notes that the dataset does not cover the topic and answers using general CS knowledge rather than fabricating dataset support.
- **Responsive Educational UI:** Clean, minimal student-facing interface with suggested prompt cards, language preference selector, syntax-highlighted code blocks with copy button, an expandable "View sources" note, and clear error/loading states.
- **Server-Side Security:** `GEMINI_API_KEY` is read exclusively on the server inside `/api/chat`.

---

## Technology Stack

- **Framework:** Next.js (App Router, TypeScript)
- **UI:** React + Tailwind CSS + Lucide Icons
- **LLM SDK:** Official `@google/genai` SDK (`gemini-3.5-flash-lite` default, configurable via `GEMINI_MODEL`)
- **Retrieval:** In-memory JSONL parser + BM25/bilingual synonym retriever (no external vector DB or paid infra)
- **Deployment Target:** Vercel

---

## Local Setup

1. Navigate to the `assistant/` directory:

```bash
cd assistant
```

2. Install dependencies:

```bash
npm install
```

3. Configure environment variables:

```bash
cp .env.example .env.local
```

Edit `.env.local` and set your real Google Gemini API key:

```env
GEMINI_API_KEY=your_actual_gemini_api_key
```

*(Never commit `.env.local`; it is ignored by `.gitignore`.)*

4. Start the development server:

```bash
npm run dev
```

Open `http://localhost:3000` in your browser.

---

## Gemini API Configuration

1. Obtain an API key from [Google AI Studio](https://aistudio.google.com/).
2. Set `GEMINI_API_KEY` in `assistant/.env.local` for local runs, or in **Vercel Project Settings → Environment Variables** for production.
3. Optional: set `GEMINI_MODEL` (defaults to `gemini-3.5-flash-lite`).
4. If `GEMINI_API_KEY` is missing or left as `your_api_key_here`, the `/api/chat` route returns HTTP `503` with a clear configuration message without crashing.

---

## Dataset Retrieval Workflow & Adaption Transparency

1. **Source Dataset:** Reads `datasets/improved/telugu_eng_cs_tutorials.jsonl` directly from the repository (never substitutes the original dataset and never exposes it under `public/`).
2. **Safe JSONL Parsing:** Parses line-by-line in UTF-8, handling differing field names (`enhanced_prompt` / `prompt` / `instruction`, `enhanced_completion` / `completion` / `response`) and skipping malformed JSONL lines safely without crashing.
3. **Lightweight Retrieval:** Tokenizes English, Telugu Unicode, and Tenglish terms, expands bilingual CS synonyms (e.g., `లూప్` ↔ `loop`, `జాయిన్` ↔ `join`, `మెషీన్ లెర్నింగ్` ↔ `machine learning`), and ranks records with BM25 weighting over prompt + completion headings/body.
4. **Bounded Grounding:** Passes only the top 3 retrieved examples (bounded excerpts) and the student's question to Gemini on the server.
5. **Adaption Transparency:**
   - Original dataset (`datasets/original/telugu_eng_cs_instructions.jsonl`) was created using **Adaption**.
   - Improved dataset (`datasets/improved/telugu_eng_cs_tutorials.jsonl`) was also produced using **Adaption**.
   - **No custom model was trained or fine-tuned.** Answers are AI-generated educational guidance grounded via retrieval and are not guaranteed 100% error-free.

---

## Before-and-After Evaluation Results (Original vs. Improved)

Evaluated across all `1,000` records per dataset using `evaluation/main.py` (automated structural/linguistic indicators only; see `../results/evaluation_summary.md` for formulas and limitations):

| Metric | Original | Improved | Delta |
|---|---:|---:|---:|
| Dataset Completeness (0–100) | 100.00 | 100.00 | +0.00 |
| Prompt / Completion Uniqueness (0–100) | 100.00 | 100.00 | +0.00 |
| Language Consistency (0–100) | 93.62 | 91.36 | -2.26 |
| Answer Length Adequacy (0–100) | 68.92 | 99.60 | +30.68 |
| Topic Coverage (0–100) | 83.53 | 83.35 | -0.18 |
| Metadata Availability (0–100) | 0.00 | 100.00 | +100.00 |
| **Overall Automated Quality Indicator (0–100)** | **92.91** | **97.18** | **+4.27** |
| Avg Completion Length (chars) | 5,541.67 | 2,482.34 | -3,059.33 |
| Excessively Lengthy (>4,500 chars) | 73.90% | 1.30% | -72.60% |
| Repetitive Content Records | 75 | 20 | -55 |

---

## Verification & Checks

Run from `assistant/`:

```bash
npx tsc --noEmit
npm run lint
npm run build
```

---

## Deploying to Vercel

1. Push this repository (`TeluguTech-AI`) to GitHub/GitLab/Bitbucket.
2. In **Vercel**, click **Add New → Project** and import the repository.
3. Under **Project Settings → General**:
   - Set **Root Directory** to `assistant`.
   - Ensure **"Include source files outside of the Root Directory in the Build Step"** is **enabled** (this lets `next.config.ts`'s `outputFileTracingIncludes` bundle `../datasets/improved/telugu_eng_cs_tutorials.jsonl` into the `/api/chat` serverless function without placing the dataset in `public/`).
4. Under **Environment Variables**, add:
   - `GEMINI_API_KEY` = your Google Gemini API key (for Production / Preview / Development).
5. Click **Deploy**.
6. After deployment, verify `/api/health` returns `{"status":"ok","validRecords":1000,"geminiConfigured":true}` and test a suggested question in the UI.
