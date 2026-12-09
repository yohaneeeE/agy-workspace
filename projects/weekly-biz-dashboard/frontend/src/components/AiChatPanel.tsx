"use client";

import { useState } from "react";
import { MessageSquare, Send } from "lucide-react";
import { ChatMessage, sendChatQuestion } from "@/lib/api";

interface AiChatPanelProps {
  messages: ChatMessage[];
  activeWeek: string | null;
  onMessagesUpdate: (msgs: ChatMessage[]) => void;
  onNotify: (msg: string) => void;
}

const SUGGESTED_QUESTIONS = [
  "Which metric grew the fastest across the weeks?",
  "Why did operating expenses jump in the latest week?",
  "Summarize my revenue vs expenses trend.",
];

export function AiChatPanel({
  messages,
  activeWeek,
  onMessagesUpdate,
  onNotify,
}: AiChatPanelProps) {
  const [question, setQuestion] = useState("");
  const [sending, setSending] = useState(false);

  async function ask(text: string) {
    const trimmed = text.trim();
    if (!trimmed) return;
    setSending(true);
    try {
      const res = await sendChatQuestion(trimmed, activeWeek || undefined);
      onMessagesUpdate(res.messages);
      setQuestion("");
    } catch (err) {
      onNotify(err instanceof Error ? err.message : "Chat request failed.");
    } finally {
      setSending(false);
    }
  }

  return (
    <div className="flex h-full flex-col rounded-xl border border-slate-200 bg-white p-5 shadow-sm">
      <div className="mb-3 flex items-center gap-2">
        <MessageSquare className="h-5 w-5 text-indigo-600" />
        <div>
          <h3 className="text-base font-semibold text-slate-900">
            AI Business Data Q&amp;A
          </h3>
          <p className="text-xs text-slate-500">
            Ask questions grounded in your SQLite weekly business records
          </p>
        </div>
      </div>

      <div className="mb-3 flex flex-wrap gap-1.5">
        {SUGGESTED_QUESTIONS.map((q) => (
          <button
            key={q}
            type="button"
            disabled={sending}
            onClick={() => ask(q)}
            className="rounded-full border border-slate-200 bg-slate-50 px-2.5 py-1 text-xs text-slate-700 hover:bg-slate-100 disabled:opacity-50"
          >
            {q}
          </button>
        ))}
      </div>

      <div className="mb-3 max-h-72 flex-1 space-y-2.5 overflow-y-auto rounded-lg border border-slate-100 bg-slate-50 p-3">
        {messages.length ? (
          messages.map((m) => (
            <div
              key={m.id}
              className={`rounded-lg p-2.5 text-sm whitespace-pre-wrap ${
                m.role === "user"
                  ? "ml-8 bg-indigo-600 text-white"
                  : "mr-8 border border-slate-200 bg-white text-slate-800"
              }`}
            >
              {m.content}
            </div>
          ))
        ) : (
          <p className="text-center text-xs text-slate-400">
            No questions asked yet. Try one of the suggestions above!
          </p>
        )}
      </div>

      <form
        onSubmit={(e) => {
          e.preventDefault();
          ask(question);
        }}
        className="flex gap-2"
      >
        <input
          type="text"
          value={question}
          onChange={(e) => setQuestion(e.target.value)}
          placeholder="Ask about revenue, anomalies, or weekly trends..."
          disabled={sending}
          className="flex-1 rounded-lg border border-slate-300 px-3 py-2 text-sm focus:border-indigo-500 focus:outline-none"
        />
        <button
          type="submit"
          disabled={sending || !question.trim()}
          className="inline-flex items-center gap-1.5 rounded-lg bg-indigo-600 px-4 py-2 text-sm font-medium text-white hover:bg-indigo-700 disabled:opacity-50"
        >
          <Send className="h-4 w-4" />
          {sending ? "..." : "Ask"}
        </button>
      </form>
    </div>
  );
}
