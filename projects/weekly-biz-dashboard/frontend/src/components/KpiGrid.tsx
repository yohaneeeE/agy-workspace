"use client";

import { ArrowDownRight, ArrowUpRight } from "lucide-react";
import { KpiCardData } from "@/lib/api";

function formatMetricValue(value: number, unit: string): string {
  const formatted = Number.isInteger(value)
    ? value.toLocaleString()
    : value.toLocaleString(undefined, { maximumFractionDigits: 2 });
  if (unit === "USD") return `$${formatted}`;
  if (unit === "%") return `${formatted}%`;
  return unit && unit !== "count" ? `${formatted} ${unit}` : formatted;
}

export function KpiGrid({ cards }: { cards: KpiCardData[] }) {
  if (!cards.length) {
    return (
      <div className="rounded-xl border border-dashed border-slate-300 bg-white p-8 text-center text-sm text-slate-500">
        No KPI metrics yet. Click <strong>Load Sample Data</strong> or{" "}
        <strong>Upload / Test Email</strong> above to populate your dashboard.
      </div>
    );
  }

  return (
    <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-3">
      {cards.map((card) => {
        const up = (card.change_pct ?? 0) >= 0;
        return (
          <div
            key={card.metric_name}
            className="rounded-xl border border-slate-200 bg-white p-5 shadow-sm"
          >
            <div className="flex items-start justify-between gap-2">
              <div>
                <p className="text-xs font-medium uppercase tracking-wide text-slate-500">
                  {card.category}
                </p>
                <h3 className="mt-1 text-sm font-semibold text-slate-800">
                  {card.metric_name}
                </h3>
              </div>

              {card.change_pct !== null && (
                <span
                  className={`inline-flex items-center gap-0.5 rounded-full px-2 py-0.5 text-xs font-semibold ${
                    up ? "bg-emerald-50 text-emerald-700" : "bg-rose-50 text-rose-700"
                  }`}
                >
                  {up ? (
                    <ArrowUpRight className="h-3.5 w-3.5" />
                  ) : (
                    <ArrowDownRight className="h-3.5 w-3.5" />
                  )}
                  {card.change_pct > 0 ? `+${card.change_pct}%` : `${card.change_pct}%`}
                </span>
              )}
            </div>

            <p className="mt-3 text-2xl font-bold text-slate-900">
              {formatMetricValue(card.value, card.unit)}
            </p>
            <p className="mt-1 text-xs text-slate-500">
              {card.previous_value !== null
                ? `Prior week: ${formatMetricValue(card.previous_value, card.unit)}`
                : "First recorded week"}
            </p>
          </div>
        );
      })}
    </div>
  );
}
