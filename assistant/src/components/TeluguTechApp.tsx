"use client";

import React, { useEffect, useRef, useState } from "react";
import {
  AlertCircle,
  ArrowUpRight,
  BookOpen,
  Bot,
  ChevronDown,
  ChevronUp,
  GraduationCap,
  Languages,
  Loader2,
  Send,
  Trash2,
  User,
} from "lucide-react";
import { MarkdownRenderer } from "./MarkdownRenderer";

type LanguageMode = "auto" | "bilingual" | "telugu" | "english" | "tenglish";

interface RetrievedSource {
  recordNumber: number;
  title: string;
  domain: string;
  hasCode: boolean;
  score: number;
  matchedTerms: string[];
}

interface ChatMessage {
  id: string;
  role: "user" | "assistant";
  content: string;
  groundedInDataset?: boolean;
  retrievedSources?: RetrievedSource[];
  model?: string;
}

const SUGGESTED_QUESTIONS = [
  {
    question: "Explain Python loops.",
    subject: "Python",
    teluguHint: "పైథాన్ లూప్స్",
  },
  {
    question: "What is OOP in Java?",
    subject: "Java",
    teluguHint: "జావా OOP భావనలు",
  },
  {
    question: "Explain SQL joins.",
    subject: "SQL & DBMS",
    teluguHint: "SQL జాయిన్స్",
  },
  {
    question: "What is a Stack and Queue?",
    subject: "DSA",
    teluguHint: "స్టాక్ & క్యూ",
  },
  {
    question: "Explain Machine Learning in simple words.",
    subject: "AI / ML",
    teluguHint: "మెషీన్ లెర్నింగ్",
  },
] as const;

const SUBJECT_LIST = [
  "Python",
  "Java",
  "SQL & Databases",
  "Data Structures",
  "AI & Machine Learning",
];

let messageCounter = 0;
function createMessageId(prefix: "user" | "assistant"): string {
  messageCounter += 1;
  return `${prefix}-${messageCounter}`;
}

function ViewSourcesSection({
  groundedInDataset,
  sources,
}: {
  groundedInDataset?: boolean;
  sources?: RetrievedSource[];
}) {
  const [open, setOpen] = useState(false);

  if (groundedInDataset === undefined) return null;

  const hasMaterials = Boolean(groundedInDataset && sources && sources.length > 0);

  return (
    <div className="mt-3 border-t border-slate-100 pt-2">
      <button
        type="button"
        onClick={() => setOpen((prev) => !prev)}
        className="inline-flex items-center gap-1 text-xs font-medium text-slate-500 transition hover:text-indigo-700"
      >
        <BookOpen className="h-3.5 w-3.5" />
        <span>View sources</span>
        {open ? <ChevronUp className="h-3.5 w-3.5" /> : <ChevronDown className="h-3.5 w-3.5" />}
      </button>

      {open && (
        <div className="mt-2 rounded-xl border border-slate-200/80 bg-slate-50/70 px-3 py-2.5 text-xs leading-relaxed text-slate-600">
          {hasMaterials ? (
            <div className="space-y-1.5">
              <p className="text-slate-700">
                This response was supported by relevant bilingual learning materials curated for
                beginner engineering students.
              </p>
              {sources && sources.length > 0 && (
                <ul className="list-disc space-y-0.5 pl-4 text-[11px] text-slate-600">
                  {sources.map((src) => (
                    <li key={src.recordNumber}>{src.title}</li>
                  ))}
                </ul>
              )}
            </div>
          ) : (
            <p className="text-slate-600">
              No close topic match was found in the learning materials for this question, so this
              explanation uses general Computer Science guidance.
            </p>
          )}
        </div>
      )}
    </div>
  );
}

export function TeluguTechApp() {
  const [messages, setMessages] = useState<ChatMessage[]>([]);
  const [input, setInput] = useState("");
  const [languageMode, setLanguageMode] = useState<LanguageMode>("auto");
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [geminiConfigured, setGeminiConfigured] = useState<boolean | null>(null);
  const [aboutOpen, setAboutOpen] = useState(false);

  const chatEndRef = useRef<HTMLDivElement | null>(null);
  const inputRef = useRef<HTMLTextAreaElement | null>(null);

  useEffect(() => {
    fetch("/api/health")
      .then((res) => res.json())
      .then((data) => {
        if (typeof data.geminiConfigured === "boolean") {
          setGeminiConfigured(data.geminiConfigured);
        }
      })
      .catch(() => {
        // Ignore transient health check error.
      });
  }, []);

  useEffect(() => {
    chatEndRef.current?.scrollIntoView({ behavior: "smooth" });
  }, [messages, loading]);

  const sendMessage = async (rawText?: string) => {
    const trimmed = (rawText ?? input).trim();
    if (!trimmed || loading) return;

    setError(null);
    const userMessage: ChatMessage = {
      id: createMessageId("user"),
      role: "user",
      content: trimmed,
    };

    const nextHistory = [...messages, userMessage];
    setMessages(nextHistory);
    if (rawText === undefined) {
      setInput("");
    }
    setLoading(true);

    try {
      const response = await fetch("/api/chat", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          message: trimmed,
          languageMode,
          history: messages.slice(-6).map((m) => ({
            role: m.role,
            content: m.content,
          })),
        }),
      });

      const data = await response.json();
      if (!response.ok) {
        setError(data?.error || "Unable to get a response right now.");
        setLoading(false);
        return;
      }

      const assistantMessage: ChatMessage = {
        id: createMessageId("assistant"),
        role: "assistant",
        content: data.answer,
        groundedInDataset: data.groundedInDataset,
        retrievedSources: data.retrievedSources,
        model: data.model,
      };
      setMessages((prev) => [...prev, assistantMessage]);
    } catch {
      setError(
        "Network error while contacting the server. Please check your connection and try again."
      );
    } finally {
      setLoading(false);
      inputRef.current?.focus();
    }
  };

  const handleKeyDown = (e: React.KeyboardEvent<HTMLTextAreaElement>) => {
    if (e.key === "Enter" && !e.shiftKey) {
      e.preventDefault();
      void sendMessage();
    }
  };

  const handleClearChat = () => {
    setMessages([]);
    setError(null);
    inputRef.current?.focus();
  };

  return (
    <div className="min-h-screen flex flex-col bg-slate-50/70 text-slate-900">
      {/* Minimal Header */}
      <header className="sticky top-0 z-20 border-b border-slate-200/80 bg-white/95 backdrop-blur-md">
        <div className="mx-auto flex max-w-4xl flex-wrap items-center justify-between gap-3 px-4 py-3.5 sm:px-6">
          <div className="flex items-center gap-3">
            <div className="flex h-9 w-9 items-center justify-center rounded-xl bg-indigo-600 text-white shadow-xs">
              <GraduationCap className="h-5 w-5" />
            </div>
            <div>
              <h1 className="text-base font-bold tracking-tight text-slate-900 sm:text-lg leading-tight">
                TeluguTech AI
              </h1>
              <p className="text-xs text-slate-500">
                Your bilingual technical learning companion
              </p>
            </div>
          </div>

          <div className="flex items-center gap-2">
            <label className="inline-flex items-center gap-1.5 rounded-xl border border-slate-200 bg-white px-3 py-1.5 text-xs text-slate-700 shadow-2xs transition hover:border-slate-300">
              <Languages className="h-3.5 w-3.5 text-indigo-600" />
              <span className="sr-only">Response language</span>
              <select
                value={languageMode}
                onChange={(e) => setLanguageMode(e.target.value as LanguageMode)}
                className="cursor-pointer bg-transparent font-medium text-slate-800 focus:outline-none"
                aria-label="Response language preference"
              >
                <option value="auto">Auto (తెలుగు + Eng)</option>
                <option value="bilingual">Bilingual (తెలుగు + Eng)</option>
                <option value="telugu">Telugu Script Focus</option>
                <option value="tenglish">Tenglish Mixed</option>
                <option value="english">Simple English</option>
              </select>
            </label>

            {messages.length > 0 && (
              <button
                type="button"
                onClick={handleClearChat}
                className="inline-flex items-center gap-1.5 rounded-xl border border-slate-200 bg-white px-3 py-1.5 text-xs font-medium text-slate-600 shadow-2xs transition hover:border-slate-300 hover:bg-slate-50 hover:text-slate-900"
              >
                <Trash2 className="h-3.5 w-3.5" />
                <span className="hidden sm:inline">Clear chat</span>
              </button>
            )}
          </div>
        </div>
      </header>

      {/* Main Content */}
      <main className="mx-auto flex w-full max-w-4xl flex-1 flex-col gap-5 px-4 py-6 sm:px-6">
        {geminiConfigured === false && (
          <div className="flex items-start gap-2.5 rounded-xl border border-amber-200 bg-amber-50 px-4 py-3 text-xs text-amber-900">
            <AlertCircle className="mt-0.5 h-4 w-4 shrink-0 text-amber-600" />
            <div>
              <span className="font-semibold">Assistant setup incomplete:</span> Add{" "}
              <code className="rounded bg-amber-100 px-1 py-0.5 font-mono">GEMINI_API_KEY</code>{" "}
              on the server to enable live answers.
            </div>
          </div>
        )}

        {/* Welcome Section */}
        {messages.length === 0 && (
          <section className="animate-fade-slide rounded-2xl border border-slate-200/80 bg-white p-6 shadow-2xs sm:p-8">
            <div className="space-y-4">
              <div className="space-y-2">
                <h2 className="text-2xl font-bold tracking-tight text-slate-900 sm:text-3xl">
                  Learn Technology in Your Language.
                </h2>
                <p className="max-w-2xl text-sm leading-relaxed text-slate-600 sm:text-[15px]">
                  Ask computer science questions in{" "}
                  <span className="font-medium text-slate-800">Telugu (తెలుగు)</span>,{" "}
                  <span className="font-medium text-slate-800">English</span>, or natural{" "}
                  <span className="font-medium text-slate-800">Tenglish</span>. Designed for
                  Diploma and B.Tech beginners with simple definitions, step-by-step examples, and
                  clear code.
                </p>
              </div>

              <p className="text-xs font-medium text-slate-500">
                Topics: {SUBJECT_LIST.join(" · ")}
              </p>

              {/* Suggested Question Cards */}
              <div className="pt-2">
                <p className="mb-3 text-xs font-semibold uppercase tracking-wider text-slate-400">
                  Suggested questions
                </p>
                <div className="grid grid-cols-1 gap-2.5 sm:grid-cols-2 lg:grid-cols-3">
                  {SUGGESTED_QUESTIONS.map((item) => (
                    <button
                      key={item.question}
                      type="button"
                      disabled={loading}
                      onClick={() => void sendMessage(item.question)}
                      className="group flex flex-col justify-between rounded-xl border border-slate-200/90 bg-slate-50/50 p-4 text-left transition duration-150 hover:-translate-y-0.5 hover:border-indigo-300 hover:bg-white hover:shadow-sm disabled:opacity-60"
                    >
                      <div className="flex items-center justify-between gap-2 text-[11px]">
                        <span className="font-semibold text-indigo-600">{item.subject}</span>
                        <span className="text-slate-400">{item.teluguHint}</span>
                      </div>
                      <div className="mt-2.5 flex items-end justify-between gap-2">
                        <p className="text-sm font-semibold text-slate-800 group-hover:text-indigo-950">
                          {item.question}
                        </p>
                        <ArrowUpRight className="h-4 w-4 shrink-0 text-slate-300 transition group-hover:text-indigo-500" />
                      </div>
                    </button>
                  ))}
                </div>
              </div>
            </div>
          </section>
        )}

        {/* Chat Interface */}
        <section className="flex flex-1 flex-col overflow-hidden rounded-2xl border border-slate-200/90 bg-white shadow-2xs">
          <div className="chat-scroll flex-1 space-y-5 overflow-y-auto p-4 sm:p-6 min-h-[240px] max-h-[64vh]">
            {messages.length === 0 ? (
              <div className="flex h-full min-h-[160px] flex-col items-center justify-center text-center text-slate-500">
                <div className="mb-2.5 flex h-10 w-10 items-center justify-center rounded-full bg-indigo-50 text-indigo-600">
                  <Bot className="h-5 w-5" />
                </div>
                <p className="text-sm font-medium text-slate-700">
                  Choose a question above or ask your own doubt below
                </p>
                <p className="mt-1 text-xs text-slate-400">
                  Try &ldquo;Python లో list మరియు tuple మధ్య తేడా ఏమిటి?&rdquo; or &ldquo;SQL lo
                  INNER JOIN ela work avtundi?&rdquo;
                </p>
              </div>
            ) : (
              messages.map((msg) => (
                <div
                  key={msg.id}
                  className={`animate-fade-slide flex gap-3 ${
                    msg.role === "user" ? "justify-end" : "justify-start"
                  }`}
                >
                  {msg.role === "assistant" && (
                    <div className="mt-1 flex h-8 w-8 shrink-0 items-center justify-center rounded-full bg-indigo-50 text-indigo-600">
                      <Bot className="h-4 w-4" />
                    </div>
                  )}

                  <div
                    className={`max-w-[90%] sm:max-w-[82%] rounded-2xl px-4 py-3.5 ${
                      msg.role === "user"
                        ? "bg-indigo-600 text-white shadow-xs"
                        : "border border-slate-200/80 bg-white text-slate-800"
                    }`}
                  >
                    {msg.role === "user" ? (
                      <p className="whitespace-pre-wrap text-sm leading-relaxed">
                        {msg.content}
                      </p>
                    ) : (
                      <>
                        <MarkdownRenderer content={msg.content} />
                        <ViewSourcesSection
                          groundedInDataset={msg.groundedInDataset}
                          sources={msg.retrievedSources}
                        />
                      </>
                    )}
                  </div>

                  {msg.role === "user" && (
                    <div className="mt-1 flex h-8 w-8 shrink-0 items-center justify-center rounded-full bg-slate-100 text-slate-600">
                      <User className="h-4 w-4" />
                    </div>
                  )}
                </div>
              ))
            )}

            {loading && (
              <div className="animate-fade-slide flex items-center gap-3">
                <div className="flex h-8 w-8 shrink-0 items-center justify-center rounded-full bg-indigo-50 text-indigo-600">
                  <Bot className="h-4 w-4" />
                </div>
                <div className="inline-flex items-center gap-2 rounded-2xl border border-slate-200/80 bg-slate-50 px-4 py-2.5 text-sm text-slate-600">
                  <Loader2 className="h-4 w-4 animate-spin text-indigo-600" />
                  <span>Preparing your explanation...</span>
                </div>
              </div>
            )}

            <div ref={chatEndRef} />
          </div>

          {error && (
            <div className="mx-4 mb-3 flex items-start gap-2 rounded-xl border border-red-200 bg-red-50 px-3.5 py-2.5 text-xs text-red-800 sm:mx-6">
              <AlertCircle className="mt-0.5 h-4 w-4 shrink-0 text-red-600" />
              <span>{error}</span>
            </div>
          )}

          {/* Input Composer */}
          <div className="border-t border-slate-200/80 bg-slate-50/60 p-3.5 sm:p-4">
            <div className="flex items-end gap-2.5">
              <textarea
                ref={inputRef}
                rows={2}
                value={input}
                onChange={(e) => setInput(e.target.value)}
                onKeyDown={handleKeyDown}
                maxLength={2000}
                placeholder="Ask in Telugu, English, or Tenglish... (e.g., Explain Python loops / జావాలో inheritance అంటే ఏమిటి?)"
                className="flex-1 resize-none rounded-xl border border-slate-200 bg-white px-3.5 py-2.5 text-sm text-slate-900 placeholder:text-slate-400 shadow-2xs focus:border-indigo-500 focus:outline-none focus:ring-2 focus:ring-indigo-500/15"
              />
              <button
                type="button"
                disabled={loading || input.trim().length === 0}
                onClick={() => void sendMessage()}
                className="inline-flex h-11 items-center justify-center gap-1.5 rounded-xl bg-indigo-600 px-4 text-sm font-semibold text-white shadow-xs transition hover:bg-indigo-700 disabled:cursor-not-allowed disabled:bg-slate-300"
                aria-label="Send question"
              >
                {loading ? (
                  <Loader2 className="h-4 w-4 animate-spin" />
                ) : (
                  <Send className="h-4 w-4" />
                )}
                <span className="hidden sm:inline">Send</span>
              </button>
            </div>
            <div className="mt-2 flex items-center justify-between text-[11px] text-slate-400">
              <span>Press Enter to send · Shift+Enter for new line</span>
              <span>{input.length}/2000</span>
            </div>
          </div>
        </section>
      </main>

      {/* Minimal Student-Facing Footer */}
      <footer className="border-t border-slate-200/70 bg-white/80">
        <div className="mx-auto max-w-4xl px-4 py-4 sm:px-6">
          <div className="flex flex-col items-center justify-between gap-2 text-center text-xs text-slate-500 sm:flex-row sm:text-left">
            <p>Made for students. Learn technology in Telugu and English.</p>
            <button
              type="button"
              onClick={() => setAboutOpen((prev) => !prev)}
              className="inline-flex items-center gap-1 font-medium text-slate-600 transition hover:text-indigo-700"
            >
              <span>About TeluguTech AI</span>
              {aboutOpen ? (
                <ChevronUp className="h-3.5 w-3.5" />
              ) : (
                <ChevronDown className="h-3.5 w-3.5" />
              )}
            </button>
          </div>

          {aboutOpen && (
            <div className="mt-3 rounded-xl border border-slate-200/80 bg-slate-50/70 px-4 py-3 text-xs leading-relaxed text-slate-600">
              TeluguTech AI helps beginners understand programming and computer science concepts
              through simple Telugu and English explanations.
            </div>
          )}
        </div>
      </footer>
    </div>
  );
}
