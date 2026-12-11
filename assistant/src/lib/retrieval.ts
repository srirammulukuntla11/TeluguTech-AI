import { loadImprovedDataset, type LoadedDataset, type TutorialRecord } from "./dataset";

export interface RetrievedExample {
  recordNumber: number;
  title: string;
  domain: string;
  hasCode: boolean;
  score: number;
  matchedTerms: string[];
  promptExcerpt: string;
  completionExcerpt: string;
}

export interface RetrievalResult {
  examples: RetrievedExample[];
  hasRelevantSupport: boolean;
  datasetRecordCount: number;
  topScore: number;
}

type ProgrammingLanguage = "java" | "python" | "sql";

const STOPWORDS = new Set([
  "a",
  "an",
  "the",
  "is",
  "are",
  "was",
  "were",
  "be",
  "been",
  "being",
  "in",
  "on",
  "at",
  "to",
  "for",
  "of",
  "with",
  "by",
  "from",
  "and",
  "or",
  "as",
  "it",
  "its",
  "this",
  "that",
  "these",
  "those",
  "what",
  "which",
  "who",
  "when",
  "where",
  "why",
  "how",
  "can",
  "could",
  "would",
  "should",
  "do",
  "does",
  "did",
  "will",
  "have",
  "has",
  "had",
  "you",
  "your",
  "we",
  "our",
  "me",
  "my",
  "i",
  "am",
  "about",
  "into",
  "please",
  "explain",
  "describe",
  "tell",
  "define",
  "simple",
  "words",
  "example",
  "examples",
  "beginner",
  "student",
  "students",
  "engineering",
  "undergraduate",
  "role",
  "task",
  "context",
  "objective",
  "constraints",
  "guidelines",
  "requirements",
  "instructions",
  "english",
  "telugu",
  "natural",
  "bilingual",
  "concept",
  "concepts",
  "using",
  "use",
  "make",
  "sure",
  "provide",
  "answer",
  "response",
  // Common Telugu & Tenglish question/boilerplate tokens
  "ఏమిటి",
  "అంటే",
  "ఎలా",
  "ఎందుకు",
  "మరియు",
  "తెలుగు",
  "తెలుగులో",
  "ఇంగ్లీష్",
  "ఇంగ్లీష్‌లో",
  "వివరించండి",
  "వివరణ",
  "ఉదాహరణ",
  "ఉదాహరణలతో",
  "సరళంగా",
  "సరళమైన",
  "భాషలో",
  "గురించి",
  "ఒక",
  "ఈ",
  "నాకు",
  "ante",
  "emiti",
  "ela",
  "enduku",
  "mariyu",
  "telugu",
  "english",
  "lo",
  "ni",
  "ki",
  "gurinchi",
  "cheppandi",
  "vivarinchandi",
  "oka",
  "ee",
  "naku",
]);

// Focused bilingual synonym clusters so related terms match across Telugu,
// Tenglish, and English without conflating distinct concepts.
const BILINGUAL_SYNONYMS: readonly string[][] = [
  ["python", "పైథాన్", "పైథాన్‌", "పైథాన్‌లో", "పైథాన"],
  ["java", "జావా", "జావాలో", "జావాకు", "జావాని"],
  ["sql", "ఎస్‌క్యూఎల్"],
  ["database", "డేటాబేస్", "డేటాబేస్‌లలో", "dbms"],
  ["join", "joins", "జాయిన్", "జాయిన్స్", "జాయిన్లు"],
  ["loop", "loops", "లూప్", "లూప్స్", "లూప్‌లు"],
  ["oop", "object-oriented", "ఆబ్జెక్ట్"],
  ["inheritance", "ఇన్‌హెరిటెన్స్", "ఇన్హెరిటెన్స్", "ఇనహెరిటెన్స్", "వారసత్వం"],
  ["polymorphism", "పాలిమార్ఫిజం", "బహురూపత"],
  ["encapsulation", "ఎన్‌క్యాప్సులేషన్"],
  ["abstraction", "abstract", "అబ్‌స్ట్రాక్షన్", "అబ్‌స్ట్రాక్ట్"],
  ["class", "classes", "క్లాస్", "క్లాసెస్"],
  ["object", "objects", "ఆబ్జెక్ట్"],
  ["stack", "stacks", "స్టాక్", "lifo"],
  ["queue", "queues", "క్యూ", "fifo"],
  ["recursion", "recursive", "రికర్షన్"],
  ["sorting", "sort", "సార్టింగ్"],
  ["array", "arrays", "list", "lists", "లిస్ట్", "అర్రే"],
  ["dictionary", "dictionaries", "డిక్షనరీ", "డిక్షనరీలు"],
  ["machine", "మెషీన్", "మెషిన్"],
  ["learning", "లెర్నింగ్"],
  ["neural", "న్యూరల్"],
  ["network", "networks", "నెట్‌వర్క్", "నెట్‌వర్క్‌లు"],
  ["overfitting", "ఓవర్‌ఫిట్టింగ్"],
  ["normalization", "నార్మలైజేషన్"],
  ["algorithm", "algorithms", "అల్గారిథమ్"],
  ["function", "functions", "ఫంక్షన్", "ఫంక్షన్స్"],
  ["exception", "exceptions", "ఎక్సెప్షన్"],
];

const OOP_PILLAR_TERMS = [
  "oop",
  "object-oriented",
  "inheritance",
  "encapsulation",
  "abstraction",
  "polymorphism",
  "ఇన్‌హెరిటెన్స్",
  "ఇన్హెరిటెన్స్",
  "ఎన్‌క్యాప్సులేషన్",
  "పాలిమార్ఫిజం",
  "అబ్‌స్ట్రాక్షన్",
] as const;

const LANGUAGE_PATTERNS: Record<ProgrammingLanguage, RegExp> = {
  java: /(?:^|[^a-zA-Z])java(?:[^a-zA-Z]|$)|జావా/i,
  python: /(?:^|[^a-zA-Z])python(?:[^a-zA-Z]|$)|పైథాన|పైథాన్/i,
  sql: /(?:^|[^a-zA-Z])sql(?:[^a-zA-Z]|$)|ఎస్‌క్యూఎల్/i,
};

const SYNONYM_LOOKUP = new Map<string, string[]>();
for (const group of BILINGUAL_SYNONYMS) {
  for (const term of group) {
    SYNONYM_LOOKUP.set(term, group);
  }
}

const TOKEN_RE = /c\+\+|c#|object-oriented|[a-zA-Z0-9_]{2,}|[\u0C00-\u0C7F]{2,}/g;

export function tokenizeText(text: string): string[] {
  const raw = text.toLowerCase().match(TOKEN_RE) ?? [];
  return raw.filter((tok) => !STOPWORDS.has(tok) && !/^\d+$/.test(tok));
}

function detectProgrammingLanguages(text: string): Set<ProgrammingLanguage> {
  const found = new Set<ProgrammingLanguage>();
  for (const [lang, pattern] of Object.entries(LANGUAGE_PATTERNS) as Array<
    [ProgrammingLanguage, RegExp]
  >) {
    if (pattern.test(text)) {
      found.add(lang);
    }
  }
  return found;
}

function expandQueryTokens(tokens: string[]): string[] {
  const expanded = new Set<string>(tokens);
  for (const tok of tokens) {
    const group = SYNONYM_LOOKUP.get(tok);
    if (group) {
      for (const syn of group) {
        if (!STOPWORDS.has(syn)) {
          expanded.add(syn);
        }
      }
    }
  }
  return Array.from(expanded);
}

interface IndexedRecord {
  record: TutorialRecord;
  promptTermFreq: Map<string, number>;
  headTermFreq: Map<string, number>;
  bodyTermFreq: Map<string, number>;
  promptLen: number;
  bodyLen: number;
  normalizedSearchText: string;
  primaryLanguages: Set<ProgrammingLanguage>;
  bodyLanguages: Set<ProgrammingLanguage>;
}

interface RetrievalIndex {
  dataset: LoadedDataset;
  docs: IndexedRecord[];
  idf: Map<string, number>;
  avgPromptLen: number;
  avgBodyLen: number;
}

function countFreq(tokens: string[]): Map<string, number> {
  const freq = new Map<string, number>();
  for (const tok of tokens) {
    freq.set(tok, (freq.get(tok) ?? 0) + 1);
  }
  return freq;
}

function buildIndex(dataset: LoadedDataset): RetrievalIndex {
  const df = new Map<string, number>();
  const docs: IndexedRecord[] = [];
  let totalPromptLen = 0;
  let totalBodyLen = 0;

  for (const record of dataset.records) {
    const promptTokens = tokenizeText(record.prompt);
    const headTokens = tokenizeText(record.completion.slice(0, 450));
    const bodyTokens = tokenizeText(record.completion);

    totalPromptLen += promptTokens.length;
    totalBodyLen += bodyTokens.length;

    const uniqueTerms = new Set([...promptTokens, ...bodyTokens]);
    for (const term of uniqueTerms) {
      df.set(term, (df.get(term) ?? 0) + 1);
    }

    const headAndPrompt = `${record.title}\n${record.prompt}`;
    docs.push({
      record,
      promptTermFreq: countFreq(promptTokens),
      headTermFreq: countFreq(headTokens),
      bodyTermFreq: countFreq(bodyTokens),
      promptLen: promptTokens.length || 1,
      bodyLen: bodyTokens.length || 1,
      normalizedSearchText: `${record.title} ${record.prompt} ${record.completion.slice(0, 450)}`.toLowerCase(),
      primaryLanguages: detectProgrammingLanguages(headAndPrompt),
      bodyLanguages: detectProgrammingLanguages(record.completion.slice(0, 600)),
    });
  }

  const n = docs.length || 1;
  const idf = new Map<string, number>();
  for (const [term, docFreq] of df.entries()) {
    idf.set(term, Math.log(1 + (n - docFreq + 0.5) / (docFreq + 0.5)));
  }

  return {
    dataset,
    docs,
    idf,
    avgPromptLen: totalPromptLen / n || 1,
    avgBodyLen: totalBodyLen / n || 1,
  };
}

const globalRetrievalCache = globalThis as typeof globalThis & {
  __teluguTechRetrievalIndex?: RetrievalIndex;
};

function getRetrievalIndex(): RetrievalIndex {
  const dataset = loadImprovedDataset();
  if (
    globalRetrievalCache.__teluguTechRetrievalIndex &&
    globalRetrievalCache.__teluguTechRetrievalIndex.dataset === dataset
  ) {
    return globalRetrievalCache.__teluguTechRetrievalIndex;
  }
  const index = buildIndex(dataset);
  globalRetrievalCache.__teluguTechRetrievalIndex = index;
  return index;
}

function bm25TermScore(tf: number, docLen: number, avgLen: number, idf: number): number {
  if (tf <= 0) return 0;
  const k1 = 1.4;
  const b = 0.65;
  return idf * ((tf * (k1 + 1)) / (tf + k1 * (1 - b + b * (docLen / avgLen))));
}

function cleanExcerpt(text: string, maxChars: number): string {
  const sanitized = text.replace(/\ufffd/g, "").trim();
  if (sanitized.length <= maxChars) {
    return sanitized;
  }
  return sanitized.slice(0, maxChars).trimEnd() + "\n...[truncated]";
}

function hasClusterMatch(doc: IndexedRecord, baseTerm: string): boolean {
  const group = SYNONYM_LOOKUP.get(baseTerm) ?? [baseTerm];
  for (const candidate of group) {
    if (
      (doc.promptTermFreq.get(candidate) ?? 0) > 0 ||
      (doc.headTermFreq.get(candidate) ?? 0) > 0 ||
      (doc.bodyTermFreq.get(candidate) ?? 0) > 0
    ) {
      return true;
    }
  }
  return false;
}

/**
 * Retrieve the top-K relevant tutorials from datasets/improved/telugu_eng_cs_tutorials.jsonl
 * using BM25 + bilingual synonym expansion + programming-language-aware ranking.
 */
export function retrieveRelevantExamples(
  query: string,
  topK = 3,
  customDataset?: LoadedDataset
): RetrievalResult {
  const index = customDataset ? buildIndex(customDataset) : getRetrievalIndex();
  const baseTokens = tokenizeText(query);
  if (baseTokens.length === 0) {
    return {
      examples: [],
      hasRelevantSupport: false,
      datasetRecordCount: index.dataset.validRecords,
      topScore: 0,
    };
  }

  const queryLanguages = detectProgrammingLanguages(query);
  const queryHasOopBroadTerm = baseTokens.some(
    (t) => t === "oop" || t === "object-oriented" || t === "ఆబ్జెక్ట్"
  );
  const expandedTokens = expandQueryTokens(baseTokens);
  const baseSet = new Set(baseTokens);
  const distinctBaseTerms = Array.from(baseSet);
  const normalizedQuery = query.toLowerCase().replace(/\s+/g, " ").trim();

  const scored: Array<{
    doc: IndexedRecord;
    score: number;
    matchedBaseCount: number;
    matchedTerms: string[];
  }> = [];

  for (const doc of index.docs) {
    let score = 0;
    const matchedTerms: string[] = [];
    let matchedBaseCount = 0;

    for (const term of expandedTokens) {
      const idf = index.idf.get(term) ?? 0;
      if (idf <= 0) continue;

      const pTf = doc.promptTermFreq.get(term) ?? 0;
      const hTf = doc.headTermFreq.get(term) ?? 0;
      const bTf = doc.bodyTermFreq.get(term) ?? 0;

      if (pTf > 0 || bTf > 0) {
        const isBase = baseSet.has(term);
        const synWeight = isBase ? 1.0 : 0.65;
        const pScore = bm25TermScore(pTf, doc.promptLen, index.avgPromptLen, idf) * 2.2;
        const hScore = hTf > 0 ? idf * 1.4 : 0;
        const bScore = bm25TermScore(bTf, doc.bodyLen, index.avgBodyLen, idf) * 1.0;

        score += synWeight * (pScore + hScore + bScore);
        matchedTerms.push(term);
        if (isBase && (pTf > 0 || hTf > 0)) {
          matchedBaseCount += 1;
        }
      }
    }

    if (score <= 0) continue;

    // Multi-term query coverage bonus: rewards records covering all requested
    // technical concepts (e.g., both "sql" AND "join", or both "oop" AND "java").
    if (distinctBaseTerms.length >= 2) {
      let covered = 0;
      for (const baseTerm of distinctBaseTerms) {
        if (hasClusterMatch(doc, baseTerm)) {
          covered += 1;
        }
      }
      score += 10.0 * (covered / distinctBaseTerms.length);
    }

    // OOP topic relevance boost when the student asks about OOP broadly
    // (rewards records explaining OOP and its core pillars in prompt/heading).
    if (queryHasOopBroadTerm) {
      let oopHits = 0;
      for (const pillar of OOP_PILLAR_TERMS) {
        if (
          (doc.promptTermFreq.get(pillar) ?? 0) > 0 ||
          (doc.headTermFreq.get(pillar) ?? 0) > 0
        ) {
          oopHits += 1;
        }
      }
      if (oopHits > 0) {
        score += Math.min(oopHits, 4) * 5.0;
      }
    }

    // Phrase / multi-word technical match bonus
    if (baseTokens.length >= 2) {
      const phrase = baseTokens.slice(0, 3).join(" ");
      if (phrase.length >= 5 && doc.normalizedSearchText.includes(phrase)) {
        score += 4.0;
      }
      if (normalizedQuery.length >= 6 && doc.normalizedSearchText.includes(normalizedQuery)) {
        score += 3.0;
      }
    }

    // Programming-language-aware bonus & cross-language mismatch penalty
    if (queryLanguages.size > 0) {
      let matchedPrimaryLang = false;
      let matchedBodyLang = false;
      for (const qLang of queryLanguages) {
        if (doc.primaryLanguages.has(qLang)) {
          matchedPrimaryLang = true;
        } else if (doc.bodyLanguages.has(qLang)) {
          matchedBodyLang = true;
        }
      }

      if (matchedPrimaryLang) {
        score += 22.0;
      } else if (matchedBodyLang) {
        score += 10.0;
      } else {
        const hasDifferentPrimaryLang = Array.from(doc.primaryLanguages).some(
          (docLang) => !queryLanguages.has(docLang)
        );
        if (hasDifferentPrimaryLang) {
          // Strongly penalize records explicitly focused on another language
          // (e.g., Python Polymorphism when the user explicitly asked for Java).
          score = score * 0.35 - 15.0;
        }
      }
    }

    if (score > 0) {
      scored.push({
        doc,
        score,
        matchedBaseCount,
        matchedTerms: Array.from(new Set(matchedTerms)).slice(0, 8),
      });
    }
  }

  scored.sort((a, b) => b.score - a.score);
  const top = scored.slice(0, topK);
  const best = top[0];

  const minScoreThreshold = baseTokens.length === 1 ? 4.2 : 5.5;
  const hasRelevantSupport = Boolean(
    best &&
      best.score >= minScoreThreshold &&
      (best.matchedBaseCount >= 1 || best.matchedTerms.length >= 2)
  );

  const examples: RetrievedExample[] = (hasRelevantSupport ? top : []).map((item) => ({
    recordNumber: item.doc.record.recordNumber,
    title: item.doc.record.title,
    domain: item.doc.record.domain,
    hasCode: item.doc.record.hasCode,
    score: Number(item.score.toFixed(2)),
    matchedTerms: item.matchedTerms,
    promptExcerpt: cleanExcerpt(item.doc.record.prompt, 420),
    completionExcerpt: cleanExcerpt(item.doc.record.completion, 1500),
  }));

  return {
    examples,
    hasRelevantSupport,
    datasetRecordCount: index.dataset.validRecords,
    topScore: best ? Number(best.score.toFixed(2)) : 0,
  };
}
