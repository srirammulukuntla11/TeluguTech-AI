# TeluguTech AI — Dataset Evaluation Summary

> **Important Distinction:** Automated checks measure dataset completeness, uniqueness, Unicode script cleanliness, structural completeness, lexical relevance, length distributions, and code formatting. They **do not** verify technical, mathematical, or pedagogical accuracy; manual domain-expert review is required before model training.

## 1. Datasets Evaluated

- **Original:** `C:\SRIRAM\BTECH IARE\PROJECTS\ADAPTIVE DATASET CHALLENGE\TeluguTech-AI\datasets\original\telugu_eng_cs_instructions.jsonl` (1000 valid / 1000 lines)
- **Improved:** `C:\SRIRAM\BTECH IARE\PROJECTS\ADAPTIVE DATASET CHALLENGE\TeluguTech-AI\datasets\improved\telugu_eng_cs_tutorials.jsonl` (1000 valid / 1000 lines)

## 2. Side-by-Side Comparison

| Category | Metric | Original | Improved | Delta (Imp - Orig) | Unit |
|---|---|---:|---:|---:|---|
| Evaluation Score (0-100) | 1. Dataset Completeness | 100.0 | 100.0 | +0 | score |
| Evaluation Score (0-100) | 2. Prompt Uniqueness | 100.0 | 100.0 | +0 | score |
| Evaluation Score (0-100) | 3. Completion Uniqueness | 100.0 | 100.0 | +0 | score |
| Evaluation Score (0-100) | 4. Language Consistency | 93.62 | 91.36 | -2.26 | score |
| Evaluation Score (0-100) | 5. Answer Length Adequacy | 68.92 | 99.6 | +30.68 | score |
| Evaluation Score (0-100) | 6. Topic Coverage | 83.53 | 83.35 | -0.18 | score |
| Evaluation Score (0-100) | 7. Metadata Availability | 0.0 | 100.0 | +100 | score |
| Evaluation Score (0-100) | 8. Overall Automated Quality Indicator | 92.91 | 97.18 | +4.27 | score |
| Dataset Inspection | Total JSONL Lines | 1000 | 1000 | +0 | count |
| Dataset Inspection | Valid JSON Records | 1000 | 1000 | +0 | count |
| Dataset Inspection | Invalid JSON Records | 0 | 0 | +0 | count |
| Dataset Inspection | Missing/Empty Prompts | 0 | 0 | +0 | count |
| Dataset Inspection | Missing/Empty Completions | 0 | 0 | +0 | count |
| Dataset Inspection | Exact Duplicate Prompts | 0 | 0 | +0 | count |
| Dataset Inspection | Duplicate Completion Rate (%) | 0.0 | 0.0 | +0 | % |
| Length Statistics | Avg Prompt Length (chars) | 221.27 | 688.07 | +466.8 | chars |
| Length Statistics | Avg Completion Length (chars) | 5541.67 | 2482.34 | -3059.33 | chars |
| Length Statistics | Min Completion Length (chars) | 1118 | 446 | -672 | chars |
| Length Statistics | Max Completion Length (chars) | 9737 | 5359 | -4378 | chars |
| Language Analysis | Completion Telugu Char Share (%) | 45.04 | 56.81 | +11.77 | % |
| Language Analysis | Completion English/Latin Char Share (%) | 54.96 | 43.19 | -11.77 | % |
| Language Analysis | Bilingual Consistency Rate (%) | 94.5 | 90.6 | -3.9 | % |
| Language Analysis | Unintended Script or U+FFFD Records | 77 | 75 | -2 | count |
| Quality Checks | Incomplete Answer Records | 0 | 0 | +0 | count |
| Quality Checks | Repetitive Content Records | 75 | 20 | -55 | count |
| Quality Checks | Mean Prompt-Completion Lexical Recall | 0.6892 | 0.4075 | -0.2817 | ratio |
| Quality Checks | Relevance Pass Rate (>=0.20 recall, %) | 99.8 | 95.1 | -4.7 | % |
| Quality Checks | Excessively Lengthy (>4500 chars, %) | 73.9 | 1.3 | -72.6 | % |
| Quality Checks | Records With Fenced Code (%) | 92.8 | 79.2 | -13.6 | % |
| Quality Checks | Code Format Clean Rate (among fenced, %) | 98.71 | 99.49 | +0.78 | % |
| Topics & Metadata | Covered CS Taxonomy Topics | 10 | 10 | +0 | count |
| Topics & Metadata | Avg Extra Metadata Fields / Record | 0.0 | 5.0 | +5 | count |

## 3. Scoring Formulas & Limitations

- **dataset_completeness**: `100 * (0.4 * valid_json_rate + 0.3 * non_empty_prompt_rate + 0.3 * non_empty_completion_rate)`  
  *Limitation:* Measures structural presence of non-empty text, not answer usefulness.
- **prompt_uniqueness**: `100 * (1 - normalized_duplicate_prompt_rate)`  
  *Limitation:* Normalized matching collapses case/whitespace; near-duplicates (>=0.80 Jaccard) are tracked separately.
- **completion_uniqueness**: `100 * (1 - normalized_duplicate_completion_rate)`  
  *Limitation:* Measures surface uniqueness across completions, not conceptual diversity.
- **language_consistency**: `100 * (0.6 * bilingual_consistency_rate + 0.4 * clean_script_rate)`  
  *Limitation:* Bilingual consistency checks 5%-85% Telugu script ratio + Latin technical terms and zero U+FFFD; does not check Telugu grammar quality.
- **answer_length_adequacy**: `Mean per-record piecewise score * 100: 1.0 in [800, 4000] chars; linear ramp 0->1 over [200, 800); linear decay 1->0.3 over (4000, 8000]; 0.2 if >8000.`  
  *Limitation:* Length band is heuristic for beginner CS study guides; complex topics may legitimately need >4000 chars.
- **topic_coverage**: `100 * (0.5 * (covered_taxonomy_topics / total_taxonomy_topics) + 0.5 * normalized_shannon_entropy)`  
  *Limitation:* Keyword-based taxonomy applied identically to both datasets; misses concepts phrased solely with out-of-vocabulary terms.
- **metadata_availability**: `100 * (0.7 * records_with_extra_metadata_rate + 0.3 * min(avg_extra_metadata_fields / 3.0, 1.0))`  
  *Limitation:* Reflects dataset schema instrumentation (e.g., persona/checklist fields), NOT answer quality.
- **overall_quality_indicator**: `0.20 * completeness + 0.15 * ((prompt_uniqueness + completion_uniqueness)/2) + 0.20 * language_consistency + 0.15 * answer_length_adequacy + 0.15 * (relevance_pass_rate * 100) + 0.15 * (structural_cleanliness_rate * 100)`  
  *Limitation:* Automated composite indicator excluding metadata availability. Does NOT measure technical/factual correctness or pedagogical effectiveness.

## 4. Issues Flagged for Manual Review

- **Original** unintended script or `U+FFFD` records: `77` (Devanagari/CJK/Cyrillic/etc. leakage or replacement chars); code formatting warnings among fenced blocks: `1.29%`; excessively lengthy (>4500 chars): `739`.
- **Improved** unintended script or `U+FFFD` records: `75`; code formatting warnings among fenced blocks: `0.51%`; excessively lengthy (>4500 chars): `13`.
- See `results/original_report.json` and `results/improved_report.json` for line-level flagged record samples.

![Dataset Comparison Chart](dataset_comparison.png)
