import { NextResponse } from "next/server";
import {
  GeminiServiceError,
  generateGroundedAnswer,
  type ChatTurn,
  type LanguageMode,
} from "@/lib/gemini";
import { retrieveRelevantExamples } from "@/lib/retrieval";

export const runtime = "nodejs";
export const dynamic = "force-dynamic";

const ALLOWED_LANGUAGE_MODES = new Set<LanguageMode>([
  "auto",
  "bilingual",
  "telugu",
  "english",
  "tenglish",
]);

function sanitizeHistory(rawHistory: unknown): ChatTurn[] {
  if (!Array.isArray(rawHistory)) return [];
  const cleaned: ChatTurn[] = [];
  for (const item of rawHistory.slice(-6)) {
    if (!item || typeof item !== "object") continue;
    const rec = item as Record<string, unknown>;
    const role = rec.role === "user" || rec.role === "assistant" ? rec.role : null;
    const content = typeof rec.content === "string" ? rec.content.trim() : "";
    if (role && content.length > 0) {
      cleaned.push({ role, content: content.slice(0, 1000) });
    }
  }
  return cleaned;
}

export async function POST(request: Request) {
  let body: unknown;
  try {
    body = await request.json();
  } catch {
    return NextResponse.json(
      { error: "Invalid JSON request body.", code: "INVALID_JSON" },
      { status: 400 }
    );
  }

  if (!body || typeof body !== "object" || Array.isArray(body)) {
    return NextResponse.json(
      { error: "Request body must be a JSON object.", code: "INVALID_BODY" },
      { status: 400 }
    );
  }

  const payload = body as Record<string, unknown>;
  const message =
    typeof payload.message === "string" ? payload.message.trim() : "";

  if (message.length === 0) {
    return NextResponse.json(
      { error: "Please enter a question before sending.", code: "EMPTY_MESSAGE" },
      { status: 400 }
    );
  }

  if (message.length > 2000) {
    return NextResponse.json(
      {
        error: "Question is too long (maximum 2,000 characters).",
        code: "MESSAGE_TOO_LONG",
      },
      { status: 400 }
    );
  }

  const rawMode =
    typeof payload.languageMode === "string" ? payload.languageMode : "auto";
  const languageMode: LanguageMode = ALLOWED_LANGUAGE_MODES.has(
    rawMode as LanguageMode
  )
    ? (rawMode as LanguageMode)
    : "auto";

  const history = sanitizeHistory(payload.history);

  try {
    const retrieval = retrieveRelevantExamples(message, 3);
    const { answer, model } = await generateGroundedAnswer({
      question: message,
      languageMode,
      history,
      retrieval,
    });

    return NextResponse.json({
      answer,
      model,
      groundedInDataset: retrieval.hasRelevantSupport,
      datasetRecordCount: retrieval.datasetRecordCount,
      retrievedSources: retrieval.examples.map((ex) => ({
        recordNumber: ex.recordNumber,
        title: ex.title,
        domain: ex.domain,
        hasCode: ex.hasCode,
        score: ex.score,
        matchedTerms: ex.matchedTerms,
      })),
    });
  } catch (err) {
    if (err instanceof GeminiServiceError) {
      return NextResponse.json(
        { error: err.message, code: err.code },
        { status: err.statusCode }
      );
    }

    return NextResponse.json(
      {
        error: "An unexpected server error occurred while processing your question.",
        code: "INTERNAL_ERROR",
      },
      { status: 500 }
    );
  }
}
