import { GoogleGenAI } from "@google/genai";
import type { RetrievalResult } from "./retrieval";

export type LanguageMode = "auto" | "bilingual" | "telugu" | "english" | "tenglish";

export interface ChatTurn {
  role: "user" | "assistant";
  content: string;
}

export class GeminiServiceError extends Error {
  readonly code:
    | "MISSING_API_KEY"
    | "RATE_LIMIT"
    | "AUTH_ERROR"
    | "MODEL_NOT_FOUND"
    | "MODEL_UNAVAILABLE"
    | "UPSTREAM_ERROR";
  readonly statusCode: number;

  constructor(
    message: string,
    code:
      | "MISSING_API_KEY"
      | "RATE_LIMIT"
      | "AUTH_ERROR"
      | "MODEL_NOT_FOUND"
      | "MODEL_UNAVAILABLE"
      | "UPSTREAM_ERROR",
    statusCode: number
  ) {
    super(message);
    this.code = code;
    this.statusCode = statusCode;
  }
}

const DEFAULT_MODEL = "gemini-3.5-flash-lite";
const FALLBACK_MODELS = [
  "gemini-3.5-flash-lite",
  "gemini-3.5-flash",
  "gemini-3.8-flash",
] as const;

function getLanguageInstruction(mode: LanguageMode): string {
  switch (mode) {
    case "telugu":
      return "Respond primarily in natural, beginner-friendly Telugu Unicode script while keeping standard English CS keywords, APIs, and code identifiers in English.";
    case "english":
      return "Respond primarily in simple, clear English suitable for first-year Diploma/B.Tech students, adding helpful Telugu parenthetical cues only where natural.";
    case "tenglish":
      return "Respond in natural Telugu-English mixed phrasing (Tenglish + clear English technical terms) suitable for Telugu engineering students.";
    case "bilingual":
      return "Respond bilingually using natural Telugu Unicode script for explanations and analogies paired with clear English technical terms and code.";
    case "auto":
    default:
      return "Detect the user's language (Telugu script, English, or Tenglish/mixed). By default for beginner Telugu engineering students, explain clearly using simple English paired with natural Telugu script explanations unless the user asks strictly in English or strictly in Tenglish.";
  }
}

function buildSystemInstruction(
  languageMode: LanguageMode,
  retrieval: RetrievalResult
): string {
  const langRule = getLanguageInstruction(languageMode);

  const groundingRule = retrieval.hasRelevantSupport
    ? [
        "Relevant reference examples from the Adaption-improved TeluguTech AI dataset (telugu_eng_cs_tutorials.jsonl) are provided below.",
        "Ground your explanation in these retrieved examples where accurate and helpful, and adapt the depth for a beginner Diploma/B.Tech student.",
        "Do NOT copy any corrupted characters, stray foreign-script typos, or fictional persona backstories from dataset metadata.",
        "If the retrieved examples only partially answer the student's question, clearly distinguish what is supported by the retrieved dataset examples from any additional general CS explanation you add.",
      ].join(" ")
    : [
        "IMPORTANT HONESTY RULE: No closely matching examples were found in the Adaption-improved TeluguTech AI dataset for this question.",
        "Do NOT pretend or imply that the dataset contains this answer.",
        "Begin with one brief transparent note stating that this topic is not directly covered in the retrieved Adaption dataset examples, and then helpfully answer using general Computer Science knowledge (clearly distinguished from dataset-supported information).",
      ].join(" ");

  return [
    "You are TeluguTech AI, a friendly, accurate bilingual technical learning assistant for beginner Diploma and B.Tech engineering students.",
    "Subjects you specialize in: Python, Java, SQL & Databases, Data Structures & Algorithms (DSA), Artificial Intelligence (AI), and Machine Learning (ML).",
    langRule,
    groundingRule,
    "Where suitable for conceptual or coding questions, structure your response clearly with: 1) Simple definition, 2) Clear explanation, 3) Step-by-step example, 4) Clean fenced code example (when relevant), and 5) Short summary. Do not force all 5 sections for simple or conversational questions.",
    "Do not claim you were fine-tuned or trained on the dataset—you use retrieval-augmented generation (RAG) over the improved Adaption dataset.",
  ].join("\n\n");
}

function buildPromptContents(
  question: string,
  history: ChatTurn[],
  retrieval: RetrievalResult
): string {
  const parts: string[] = [];

  if (retrieval.hasRelevantSupport && retrieval.examples.length > 0) {
    parts.push("=== RETRIEVED ADAPTION IMPROVED DATASET EXAMPLES ===");
    retrieval.examples.forEach((ex, idx) => {
      parts.push(
        `[Example ${idx + 1} | Record #${ex.recordNumber} | Domain: ${ex.domain} | Title: ${ex.title}]\n` +
          `Reference Prompt: ${ex.promptExcerpt}\n` +
          `Reference Explanation:\n${ex.completionExcerpt}`
      );
    });
  } else {
    parts.push(
      "=== DATASET RETRIEVAL STATUS ===\nNo closely matching examples were retrieved from datasets/improved/telugu_eng_cs_tutorials.jsonl."
    );
  }

  if (history.length > 0) {
    parts.push("=== RECENT CONVERSATION ===");
    for (const turn of history.slice(-6)) {
      const label = turn.role === "user" ? "Student" : "TeluguTech AI";
      parts.push(`${label}: ${turn.content.slice(0, 800)}`);
    }
  }

  parts.push(`=== STUDENT QUESTION ===\n${question}`);
  return parts.join("\n\n");
}

export function isGeminiConfigured(): boolean {
  const key = process.env.GEMINI_API_KEY?.trim() ?? "";
  return key.length > 0 && key !== "your_api_key_here";
}

export async function generateGroundedAnswer(params: {
  question: string;
  languageMode: LanguageMode;
  history: ChatTurn[];
  retrieval: RetrievalResult;
}): Promise<{ answer: string; model: string }> {
  const apiKey = process.env.GEMINI_API_KEY?.trim() ?? "";
  if (!apiKey || apiKey === "your_api_key_here") {
    throw new GeminiServiceError(
      "GEMINI_API_KEY is not configured on the server. Add your key to assistant/.env.local (locally) or Vercel Environment Variables.",
      "MISSING_API_KEY",
      503
    );
  }

  const configuredModel = process.env.GEMINI_MODEL?.trim();
  const candidates = configuredModel
    ? [configuredModel]
    : Array.from(new Set([DEFAULT_MODEL, ...FALLBACK_MODELS]));

  const ai = new GoogleGenAI({ apiKey });
  const contents = buildPromptContents(
    params.question,
    params.history,
    params.retrieval
  );
  const systemInstruction = buildSystemInstruction(
    params.languageMode,
    params.retrieval
  );

  let lastError: unknown = null;

  for (let i = 0; i < candidates.length; i += 1) {
    const model = candidates[i];
    try {
      const response = await ai.models.generateContent({
        model,
        contents,
        config: {
          systemInstruction,
          temperature: 0.35,
          maxOutputTokens: 1800,
        },
      });

      const text = response.text?.trim() ?? "";
      if (!text) {
        throw new GeminiServiceError(
          "Gemini returned an empty response. Please try rephrasing your question.",
          "UPSTREAM_ERROR",
          502
        );
      }

      return { answer: text, model };
    } catch (err) {
      if (err instanceof GeminiServiceError) {
        throw err;
      }

      lastError = err;
      const status =
        typeof (err as { status?: unknown })?.status === "number"
          ? (err as { status: number }).status
          : undefined;
      const rawMsg = err instanceof Error ? err.message : String(err);
      const lower = rawMsg.toLowerCase();

      // Never log API keys or user prompts in diagnostics.
      console.error("[gemini] generateContent failed", {
        model,
        status: status ?? "unknown",
      });

      const isNotFound =
        status === 404 ||
        lower.includes("not_found") ||
        lower.includes("no longer available");
      const isUnavailable =
        status === 503 ||
        lower.includes("unavailable") ||
        lower.includes("high demand");

      const hasMoreCandidates = i < candidates.length - 1;
      if (hasMoreCandidates && (isNotFound || isUnavailable)) {
        continue;
      }

      if (
        status === 429 ||
        lower.includes("429") ||
        lower.includes("rate") ||
        lower.includes("quota") ||
        lower.includes("resource_exhausted")
      ) {
        throw new GeminiServiceError(
          "Gemini API rate limit or quota reached. Please wait a moment and try again.",
          "RATE_LIMIT",
          429
        );
      }

      if (
        status === 401 ||
        status === 403 ||
        lower.includes("401") ||
        lower.includes("403") ||
        lower.includes("api key") ||
        lower.includes("api_key_invalid") ||
        lower.includes("permission")
      ) {
        throw new GeminiServiceError(
          "Gemini API authentication failed. Please verify your server-side GEMINI_API_KEY.",
          "AUTH_ERROR",
          401
        );
      }

      if (isNotFound) {
        throw new GeminiServiceError(
          `Configured Gemini model "${model}" is not available for this API key. Set GEMINI_MODEL to an available model (e.g. gemini-3.5-flash-lite).`,
          "MODEL_NOT_FOUND",
          502
        );
      }

      if (isUnavailable) {
        throw new GeminiServiceError(
          "Gemini is temporarily experiencing high demand. Please try again in a moment.",
          "MODEL_UNAVAILABLE",
          503
        );
      }

      throw new GeminiServiceError(
        "Unable to generate a response from Gemini right now. Please try again shortly.",
        "UPSTREAM_ERROR",
        502
      );
    }
  }

  throw lastError instanceof Error
    ? new GeminiServiceError(
        "Unable to generate a response from Gemini right now. Please try again shortly.",
        "UPSTREAM_ERROR",
        502
      )
    : new GeminiServiceError(
        "Unable to generate a response from Gemini right now. Please try again shortly.",
        "UPSTREAM_ERROR",
        502
      );
}
