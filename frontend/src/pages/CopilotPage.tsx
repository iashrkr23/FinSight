import React, { useState } from "react";
import { Bot, ChevronDown, ChevronUp, Loader2, Send, Sparkles, Wrench } from "lucide-react";
import { apiFetch } from "../api/client";
import { Badge, Card } from "../components/UI";
import type { CopilotResponse } from "../types";

interface ChatTurn {
  role: "user" | "assistant";
  content: string;
  meta?: CopilotResponse;
}

const SAMPLE_PROMPTS = [
  "How much did I spend on food this month?",
  "Compare my expenses with last month",
  "Which category consumes most of my income?",
  "How much can I save if I reduce shopping expenses by 15%?",
  "Can I afford a ₹10,000 purchase based on my current budget?",
  "What are my three biggest spending problems?",
];

export const CopilotPage: React.FC = () => {
  const [messages, setMessages] = useState<ChatTurn[]>([
    {
      role: "assistant",
      content:
        "Hello! I am your FinSight AI Financial Copilot. Every figure I share is calculated directly from your real transaction, budget, and goal records via structured backend tools. Ask me anything about your finances!",
    },
  ]);
  const [input, setInput] = useState("");
  const [loading, setLoading] = useState(false);
  const [expandedToolIdx, setExpandedToolIdx] = useState<number | null>(null);

  const sendQuery = async (question: string) => {
    const trimmed = question.trim();
    if (!trimmed || loading) return;

    const userTurn: ChatTurn = { role: "user", content: trimmed };
    const nextMessages = [...messages, userTurn];
    setMessages(nextMessages);
    setInput("");
    setLoading(true);

    try {
      const history = nextMessages.slice(-6).map((m) => ({ role: m.role, content: m.content }));
      const res = await apiFetch<CopilotResponse>("/copilot/query", {
        method: "POST",
        body: JSON.stringify({ question: trimmed, history }),
      });
      setMessages([...nextMessages, { role: "assistant", content: res.answer, meta: res }]);
    } catch (err) {
      setMessages([
        ...nextMessages,
        {
          role: "assistant",
          content: err instanceof Error ? `Error: ${err.message}` : "Failed to query Copilot.",
        },
      ]);
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="space-y-5 max-w-5xl mx-auto">
      <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-2">
        <div>
          <h1 className="text-2xl font-bold tracking-tight flex items-center gap-2">
            <Bot className="h-6 w-6 text-brand-500" /> AI Financial Copilot
          </h1>
          <p className="text-sm text-slate-500 dark:text-slate-400">
            Tool-grounded financial intelligence · Zero fabricated numbers · Facts separated from forecasts
          </p>
        </div>
        <Badge variant="info">
          <Sparkles className="h-3 w-3" /> Structured Tool Execution
        </Badge>
      </div>

      {/* Quick Prompt Chips */}
      <div className="flex flex-wrap gap-2">
        {SAMPLE_PROMPTS.map((prompt) => (
          <button
            key={prompt}
            onClick={() => sendQuery(prompt)}
            disabled={loading}
            className="text-xs px-3 py-1.5 rounded-full border border-slate-200 dark:border-slate-800 bg-white dark:bg-slate-900 hover:border-brand-500/50 hover:text-brand-500 transition text-left"
          >
            {prompt}
          </button>
        ))}
      </div>

      {/* Chat Area */}
      <Card className="p-4 sm:p-6 flex flex-col min-h-[460px] max-h-[65vh]">
        <div className="flex-1 overflow-y-auto space-y-4 pr-1">
          {messages.map((turn, idx) => (
            <div
              key={idx}
              className={`flex ${turn.role === "user" ? "justify-end" : "justify-start"}`}
            >
              <div
                className={`max-w-[85%] rounded-2xl px-4 py-3 text-sm leading-relaxed ${
                  turn.role === "user"
                    ? "bg-brand-600 text-white"
                    : "bg-slate-100 dark:bg-slate-800/80 text-slate-900 dark:text-slate-100"
                }`}
              >
                <div className="whitespace-pre-wrap">{turn.content}</div>

                {turn.meta && (
                  <div className="mt-3 pt-2.5 border-t border-slate-200/70 dark:border-slate-700/70 space-y-2">
                    <div className="flex flex-wrap items-center justify-between gap-2 text-[11px] text-slate-500 dark:text-slate-400">
                      <span>Engine: {turn.meta.mode}</span>
                      {turn.meta.tools_used.length > 0 && (
                        <button
                          type="button"
                          onClick={() => setExpandedToolIdx(expandedToolIdx === idx ? null : idx)}
                          className="inline-flex items-center gap-1 text-brand-600 dark:text-brand-400 font-semibold hover:underline"
                        >
                          <Wrench className="h-3 w-3" />
                          {turn.meta.tools_used.length} Backend Tool(s) Used
                          {expandedToolIdx === idx ? (
                            <ChevronUp className="h-3 w-3" />
                          ) : (
                            <ChevronDown className="h-3 w-3" />
                          )}
                        </button>
                      )}
                    </div>

                    {expandedToolIdx === idx && (
                      <div className="rounded-xl bg-white/80 dark:bg-slate-950/80 p-3 text-xs font-mono space-y-2 overflow-x-auto">
                        {turn.meta.tools_used.map((t, ti) => (
                          <div key={ti}>
                            <p className="font-semibold text-brand-500">{t.tool_name}</p>
                            <pre className="text-[11px] text-slate-600 dark:text-slate-300 whitespace-pre-wrap">
                              {JSON.stringify(t.result_summary, null, 2)}
                            </pre>
                          </div>
                        ))}
                      </div>
                    )}
                  </div>
                )}
              </div>
            </div>
          ))}
          {loading && (
            <div className="flex items-center gap-2 text-xs text-slate-500">
              <Loader2 className="h-4 w-4 animate-spin text-brand-500" />
              <span>Executing backend financial calculations...</span>
            </div>
          )}
        </div>

        <form
          onSubmit={(e) => {
            e.preventDefault();
            sendQuery(input);
          }}
          className="mt-4 pt-3 border-t border-slate-200 dark:border-slate-800 flex gap-2"
        >
          <input
            type="text"
            value={input}
            onChange={(e) => setInput(e.target.value)}
            placeholder="Ask about your food spend, MoM comparison, affordability, or savings simulation..."
            className="flex-1 px-4 py-2.5 rounded-xl border border-slate-300 dark:border-slate-700 bg-white dark:bg-slate-950 text-sm focus:outline-none focus:ring-2 focus:ring-brand-500"
          />
          <button
            type="submit"
            disabled={loading || !input.trim()}
            className="px-5 py-2.5 rounded-xl bg-brand-600 hover:bg-brand-500 disabled:opacity-50 text-white font-semibold text-sm flex items-center gap-2 transition"
          >
            <Send className="h-4 w-4" /> Ask
          </button>
        </form>
      </Card>
    </div>
  );
};
