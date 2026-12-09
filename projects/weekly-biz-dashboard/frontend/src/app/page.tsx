"use client";

import { useCallback, useEffect, useState } from "react";
import { BarChart3, Calendar } from "lucide-react";
import {
  ChatMessage,
  DashboardResponse,
  IntegrationStatus,
  MetricRecord,
  fetchChatHistory,
  fetchDashboard,
  fetchHealth,
  fetchRecords,
} from "@/lib/api";
import { AiChatPanel } from "@/components/AiChatPanel";
import { AiSummaryCard } from "@/components/AiSummaryCard";
import { KpiGrid } from "@/components/KpiGrid";
import { RecordsTable } from "@/components/RecordsTable";
import { SyncBar } from "@/components/SyncBar";
import { TrendCharts } from "@/components/TrendCharts";

export default function DashboardPage() {
  const [integrations, setIntegrations] = useState<IntegrationStatus | null>(null);
  const [dashboard, setDashboard] = useState<DashboardResponse | null>(null);
  const [records, setRecords] = useState<MetricRecord[]>([]);
  const [chatMessages, setChatMessages] = useState<ChatMessage[]>([]);
  const [selectedWeek, setSelectedWeek] = useState<string>("");
  const [search, setSearch] = useState("");
  const [category, setCategory] = useState("");
  const [banner, setBanner] = useState<string | null>(null);

  const loadAll = useCallback(
    async (weekOverride?: string) => {
      const targetWeek = weekOverride !== undefined ? weekOverride : selectedWeek;
      const [healthRes, dashRes, chatRes] = await Promise.all([
        fetchHealth(),
        fetchDashboard(targetWeek || undefined),
        fetchChatHistory(),
      ]);
      setIntegrations(healthRes.integrations);
      setDashboard(dashRes);
      setChatMessages(chatRes.messages);
      const effectiveWeek = targetWeek || dashRes.active_week || "";
      if (!targetWeek && dashRes.active_week) {
        setSelectedWeek(dashRes.active_week);
      }
      const recRes = await fetchRecords({
        week: effectiveWeek || undefined,
        category: category || undefined,
        q: search || undefined,
      });
      setRecords(recRes.records);
    },
    [selectedWeek, category, search]
  );

  useEffect(() => {
    loadAll().catch((err) => {
      setBanner(err instanceof Error ? err.message : "Could not reach backend API.");
    });
  }, [loadAll]);

  return (
    <main className="mx-auto max-w-7xl space-y-6 px-4 py-8 sm:px-6 lg:px-8">
      <header className="flex flex-wrap items-center justify-between gap-4">
        <div className="flex items-center gap-3">
          <div className="flex h-11 w-11 items-center justify-center rounded-xl bg-indigo-600 text-white shadow-sm">
            <BarChart3 className="h-6 w-6" />
          </div>
          <div>
            <h1 className="text-2xl font-bold tracking-tight text-slate-900">
              Weekly Business Pulse
            </h1>
            <p className="text-sm text-slate-600">
              Email-updated business records, Google Sheets sync &amp; AI analysis
            </p>
          </div>
        </div>

        <div className="flex items-center gap-2">
          <Calendar className="h-4 w-4 text-slate-500" />
          <select
            value={selectedWeek}
            onChange={(e) => setSelectedWeek(e.target.value)}
            className="rounded-lg border border-slate-300 bg-white px-3 py-1.5 text-sm font-medium text-slate-800 shadow-sm"
          >
            {dashboard?.weeks.length ? (
              dashboard.weeks.map((wk) => (
                <option key={wk} value={wk}>
                  Week of {wk}
                </option>
              ))
            ) : (
              <option value="">No weeks loaded</option>
            )}
          </select>
        </div>
      </header>

      {banner && (
        <div className="flex items-center justify-between rounded-lg border border-indigo-200 bg-indigo-50 px-4 py-2.5 text-sm text-indigo-800">
          <span>{banner}</span>
          <button
            onClick={() => setBanner(null)}
            className="ml-4 text-xs font-semibold underline"
          >
            Dismiss
          </button>
        </div>
      )}

      <SyncBar
        integrations={integrations}
        unsyncedCount={dashboard?.unsynced_records ?? 0}
        onRefresh={() => loadAll()}
        onNotify={(msg) => setBanner(msg)}
      />

      <KpiGrid cards={dashboard?.kpi_cards ?? []} />

      <TrendCharts
        trendMetrics={dashboard?.trend_metrics ?? []}
        trendSeries={dashboard?.trend_series ?? []}
        categoryBreakdown={dashboard?.category_breakdown ?? []}
      />

      <AiSummaryCard
        analysis={dashboard?.analysis ?? null}
        activeWeek={dashboard?.active_week ?? null}
        onRefresh={() => loadAll()}
        onNotify={(msg) => setBanner(msg)}
      />

      <div className="grid grid-cols-1 gap-6 lg:grid-cols-3">
        <div className="lg:col-span-2">
          <RecordsTable
            records={records}
            search={search}
            category={category}
            onSearchChange={setSearch}
            onCategoryChange={setCategory}
          />
        </div>
        <div>
          <AiChatPanel
            messages={chatMessages}
            activeWeek={dashboard?.active_week ?? null}
            onMessagesUpdate={setChatMessages}
            onNotify={(msg) => setBanner(msg)}
          />
        </div>
      </div>
    </main>
  );
}
