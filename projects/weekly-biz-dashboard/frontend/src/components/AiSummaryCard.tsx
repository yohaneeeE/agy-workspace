"use client";

import { useState } from "react";
import { AlertTriangle, CheckCircle2, Lightbulb, RefreshCw, Sparkles } from "lucide-react";
import { WeeklyAnalysis, regenerateAnalysis } from "@/lib/api";

interface AiSummaryCardProps {
  analysis: WeeklyAnalysis | null;
  activeWeek: string | null;
  onRefresh: () => Promise<void>;
  onNotify: (msg: string) => void;
}

export function AiSummaryCard({
  analysis,
  activeWeek,
  onRefresh,
  onNotify,
}: AiSummaryCardProps) {
  const [loading, setLoading] = useState(false);

  async function handleRegenerate() {
    setLoading(true);
    try {
      await regenerateAnalysis(activeWeek || undefined);
      await onRefresh();
      onNotify("Weekly AI analysis updated.");
    } catch (err) {
      onNotify(err instanceof Error ? err.message : "Failed to generate analysis.");
    } finally {
      setLoading(false);
    }
  }

  return (
    <div className="rounded-xl border border-slate-200 bg-white p-5 shadow-sm">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <div className="flex items-center gap-2">
          <Sparkles className="h-5 w-5 text-indigo-600" />
          <div>
            <h3 className="text-base font-semibold text-slate-900">
              AI Weekly Executive Summary & Anomaly Alerts
            </h3>
            <p className="text-xs text-slate-500">
              {analysis
                ? `Week of ${analysis.week_start} • Generated via ${analysis.generated_by}`
                : "Ingest weekly records to generate insights"}
            </p>
          </div>
        </div>

        <button
          onClick={handleRegenerate}
          disabled={loading || !activeWeek}
          className="inline-flex items-center gap-1.5 rounded-lg border border-slate-300 px-3 py-1.5 text-xs font-medium text-slate-700 hover:bg-slate-50 disabled:opacity-50"
        >
          <RefreshCw className={`h-3.5 w-3.5 ${loading ? "animate-spin" : ""}`} />
          {loading ? "Analyzing..." : "Regenerate Analysis"}
        </button>
      </div>

      {analysis ? (
        <div className="mt-4 space-y-4">
          <p className="rounded-lg bg-slate-50 p-3.5 text-sm leading-relaxed text-slate-700">
            {analysis.summary}
          </p>

          <div className="grid grid-cols-1 gap-4 md:grid-cols-3">
            <ListBlock
              icon={<CheckCircle2 className="h-4 w-4 text-emerald-600" />}
              title="Key Highlights"
              items={analysis.highlights}
              emptyText="No highlights yet."
            />
            <ListBlock
              icon={<AlertTriangle className="h-4 w-4 text-amber-600" />}
              title="Anomaly Alerts"
              items={analysis.anomalies}
              emptyText="No anomalies flagged."
            />
            <ListBlock
              icon={<Lightbulb className="h-4 w-4 text-indigo-600" />}
              title="Recommendations"
              items={analysis.recommendations}
              emptyText="No recommendations yet."
            />
          </div>
        </div>
      ) : (
        <p className="mt-4 text-sm text-slate-500">
          No analysis available for this week yet.
        </p>
      )}
    </div>
  );
}

function ListBlock({
  icon,
  title,
  items,
  emptyText,
}: {
  icon: React.ReactNode;
  title: string;
  items: string[];
  emptyText: string;
}) {
  return (
    <div className="rounded-lg border border-slate-100 bg-slate-50/70 p-3.5">
      <div className="mb-2 flex items-center gap-1.5 text-xs font-semibold uppercase tracking-wide text-slate-700">
        {icon}
        {title}
      </div>
      {items.length ? (
        <ul className="space-y-1.5 text-xs text-slate-700">
          {items.map((item, idx) => (
            <li key={idx} className="leading-relaxed">
              • {item}
            </li>
          ))}
        </ul>
      ) : (
        <p className="text-xs text-slate-400">{emptyText}</p>
      )}
    </div>
  );
}
