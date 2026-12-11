import { NextResponse } from "next/server";
import { loadImprovedDataset } from "@/lib/dataset";
import { isGeminiConfigured } from "@/lib/gemini";

export const runtime = "nodejs";
export const dynamic = "force-dynamic";

export async function GET() {
  try {
    const dataset = loadImprovedDataset();
    return NextResponse.json({
      status: "ok",
      datasetSource: "datasets/improved/telugu_eng_cs_tutorials.jsonl",
      validRecords: dataset.validRecords,
      invalidLines: dataset.invalidLines,
      geminiConfigured: isGeminiConfigured(),
    });
  } catch {
    return NextResponse.json(
      {
        status: "degraded",
        datasetLoaded: false,
        geminiConfigured: isGeminiConfigured(),
      },
      { status: 500 }
    );
  }
}
