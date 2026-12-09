"use client";

import { Search } from "lucide-react";
import { MetricRecord } from "@/lib/api";

interface RecordsTableProps {
  records: MetricRecord[];
  search: string;
  category: string;
  onSearchChange: (val: string) => void;
  onCategoryChange: (val: string) => void;
}

export function RecordsTable({
  records,
  search,
  category,
  onSearchChange,
  onCategoryChange,
}: RecordsTableProps) {
  const categories = Array.from(new Set(records.map((r) => r.category))).sort();

  return (
    <div className="rounded-xl border border-slate-200 bg-white p-5 shadow-sm">
      <div className="mb-4 flex flex-wrap items-center justify-between gap-3">
        <div>
          <h3 className="text-base font-semibold text-slate-900">
            Business Metric Records ({records.length})
          </h3>
          <p className="text-xs text-slate-500">
            Trace every metric back to its source email/file and Google Sheets sync state
          </p>
        </div>

        <div className="flex flex-wrap items-center gap-2">
          <div className="relative">
            <Search className="pointer-events-none absolute left-2.5 top-2.5 h-4 w-4 text-slate-400" />
            <input
              type="text"
              value={search}
              onChange={(e) => onSearchChange(e.target.value)}
              placeholder="Search metrics or notes..."
              className="rounded-lg border border-slate-300 py-1.5 pl-8 pr-3 text-sm focus:border-indigo-500 focus:outline-none"
            />
          </div>

          <select
            value={category}
            onChange={(e) => onCategoryChange(e.target.value)}
            className="rounded-lg border border-slate-300 px-3 py-1.5 text-sm text-slate-700"
          >
            <option value="">All Categories</option>
            {categories.map((cat) => (
              <option key={cat} value={cat}>
                {cat}
              </option>
            ))}
          </select>
        </div>
      </div>

      <div className="overflow-x-auto">
        <table className="w-full border-collapse text-left text-sm">
          <thead>
            <tr className="border-b border-slate-200 text-xs font-semibold uppercase text-slate-500">
              <th className="py-2.5 pr-4">Week</th>
              <th className="py-2.5 pr-4">Metric</th>
              <th className="py-2.5 pr-4">Category</th>
              <th className="py-2.5 pr-4">Value</th>
              <th className="py-2.5 pr-4">Source</th>
              <th className="py-2.5 pr-4">Sheets</th>
              <th className="py-2.5">Notes</th>
            </tr>
          </thead>
          <tbody className="divide-y divide-slate-100">
            {records.length ? (
              records.map((rec) => (
                <tr key={rec.id} className="hover:bg-slate-50">
                  <td className="whitespace-nowrap py-2.5 pr-4 font-mono text-xs text-slate-600">
                    {rec.week_start}
                  </td>
                  <td className="py-2.5 pr-4 font-medium text-slate-900">
                    {rec.metric_name}
                  </td>
                  <td className="py-2.5 pr-4 text-xs text-slate-600">{rec.category}</td>
                  <td className="whitespace-nowrap py-2.5 pr-4 font-semibold text-slate-900">
                    {rec.value_text || rec.value_num}{" "}
                    <span className="text-xs font-normal text-slate-500">{rec.unit}</span>
                  </td>
                  <td className="py-2.5 pr-4 text-xs text-slate-600">
                    <span className="rounded bg-slate-100 px-1.5 py-0.5 font-medium">
                      {rec.source_type}
                    </span>{" "}
                    <span className="text-slate-500">{rec.subject}</span>
                  </td>
                  <td className="py-2.5 pr-4 text-xs">
                    {rec.synced_to_sheets ? (
                      <span className="rounded-full bg-emerald-50 px-2 py-0.5 font-medium text-emerald-700">
                        Synced
                      </span>
                    ) : (
                      <span className="rounded-full bg-amber-50 px-2 py-0.5 font-medium text-amber-700">
                        Pending
                      </span>
                    )}
                  </td>
                  <td className="py-2.5 text-xs text-slate-500">{rec.notes || "—"}</td>
                </tr>
              ))
            ) : (
              <tr>
                <td colSpan={7} className="py-6 text-center text-sm text-slate-400">
                  No matching records found.
                </td>
              </tr>
            )}
          </tbody>
        </table>
      </div>
    </div>
  );
}
