import fs from "node:fs";
import path from "node:path";

export interface TutorialRecord {
  recordNumber: number;
  prompt: string;
  completion: string;
  title: string;
  domain: string;
  hasCode: boolean;
  promptField: string;
  completionField: string;
}

export interface LoadedDataset {
  filePath: string;
  totalLines: number;
  validRecords: number;
  invalidLines: number;
  records: TutorialRecord[];
}

const PROMPT_CANDIDATES = [
  "enhanced_prompt",
  "prompt",
  "instruction",
  "question",
  "user_prompt",
  "input",
] as const;

const COMPLETION_CANDIDATES = [
  "enhanced_completion",
  "completion",
  "response",
  "output",
  "answer",
  "target",
] as const;

const DOMAIN_RE = /from a ([a-zA-Z0-9_\- ]+) domain/;

function resolveField(
  obj: Record<string, unknown>,
  candidates: readonly string[]
): { field: string | null; value: string } {
  for (const key of candidates) {
    if (key in obj && obj[key] !== null && obj[key] !== undefined) {
      const raw = obj[key];
      const text = typeof raw === "string" ? raw : String(raw);
      if (text.trim().length > 0) {
        return { field: key, value: text };
      }
    }
  }
  return { field: null, value: "" };
}

function extractTitle(prompt: string, completion: string): string {
  const sources = [completion, prompt];
  for (const src of sources) {
    for (const line of src.split(/\r?\n/)) {
      const trimmed = line.trim();
      if (!trimmed) continue;
      if (trimmed.startsWith("#")) {
        const cleaned = trimmed.replace(/^#+\s*/, "").replace(/[*_`]/g, "").trim();
        if (cleaned.length >= 4 && !/^(role|task|context|constraints|విధి|విషయం|పని)$/i.test(cleaned)) {
          return cleaned.slice(0, 96);
        }
      }
    }
  }
  const singleLine = prompt.replace(/\s+/g, " ").trim();
  return singleLine.slice(0, 88) + (singleLine.length > 88 ? "..." : "");
}

function extractSafeDomain(raw: Record<string, unknown>): string {
  const persona = raw.persona_injection;
  if (typeof persona === "string") {
    const match = DOMAIN_RE.exec(persona);
    if (match?.[1]) {
      return match[1].trim();
    }
  }
  return "computer-science";
}

export function resolveImprovedDatasetPath(): string {
  const envPath = process.env.TELUGUTECH_DATASET_PATH?.trim();
  const candidates = [
    ...(envPath ? [path.resolve(envPath)] : []),
    path.resolve(process.cwd(), "../datasets/improved/telugu_eng_cs_tutorials.jsonl"),
    path.resolve(process.cwd(), "datasets/improved/telugu_eng_cs_tutorials.jsonl"),
    path.resolve(process.cwd(), "../../datasets/improved/telugu_eng_cs_tutorials.jsonl"),
  ];

  for (const candidate of candidates) {
    if (
      fs.existsSync(/*turbopackIgnore: true*/ candidate) &&
      fs.statSync(/*turbopackIgnore: true*/ candidate).isFile()
    ) {
      return candidate;
    }
  }

  throw new Error(
    "Improved dataset file (datasets/improved/telugu_eng_cs_tutorials.jsonl) was not found."
  );
}

/**
 * Parse JSONL text safely line-by-line without crashing on malformed rows.
 */
export function parseImprovedJsonlContent(
  content: string,
  filePath = "in-memory"
): LoadedDataset {
  const lines = content.split(/\r?\n/);
  // Trailing newline creates an empty final split element; avoid counting it as an error.
  if (lines.length > 0 && lines[lines.length - 1] === "") {
    lines.pop();
  }

  const records: TutorialRecord[] = [];
  let invalidLines = 0;

  for (let i = 0; i < lines.length; i += 1) {
    const lineNumber = i + 1;
    const trimmed = lines[i].trim();
    if (!trimmed) {
      invalidLines += 1;
      continue;
    }

    let parsed: unknown;
    try {
      parsed = JSON.parse(trimmed);
    } catch {
      invalidLines += 1;
      continue;
    }

    if (!parsed || typeof parsed !== "object" || Array.isArray(parsed)) {
      invalidLines += 1;
      continue;
    }

    const obj = parsed as Record<string, unknown>;
    const p = resolveField(obj, PROMPT_CANDIDATES);
    const c = resolveField(obj, COMPLETION_CANDIDATES);

    if (!p.field || !c.field) {
      invalidLines += 1;
      continue;
    }

    records.push({
      recordNumber: lineNumber,
      prompt: p.value,
      completion: c.value,
      title: extractTitle(p.value, c.value),
      domain: extractSafeDomain(obj),
      hasCode: c.value.includes("```"),
      promptField: p.field,
      completionField: c.field,
    });
  }

  return {
    filePath,
    totalLines: lines.length,
    validRecords: records.length,
    invalidLines,
    records,
  };
}

const globalCache = globalThis as typeof globalThis & {
  __teluguTechDataset?: LoadedDataset;
};

export function loadImprovedDataset(): LoadedDataset {
  if (globalCache.__teluguTechDataset) {
    return globalCache.__teluguTechDataset;
  }

  const filePath = resolveImprovedDatasetPath();
  const content = fs.readFileSync(/*turbopackIgnore: true*/ filePath, "utf-8");
  const loaded = parseImprovedJsonlContent(content, filePath);
  globalCache.__teluguTechDataset = loaded;
  return loaded;
}
