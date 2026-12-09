"use client";

import { useState } from "react";
import {
  Database,
  FileSpreadsheet,
  Mail,
  Sparkles,
  Upload,
  X,
} from "lucide-react";
import {
  IntegrationStatus,
  ingestEmailText,
  loadSampleData,
  syncGoogleSheets,
  syncImapInbox,
  uploadReportFile,
} from "@/lib/api";

interface SyncBarProps {
  integrations: IntegrationStatus | null;
  unsyncedCount: number;
  onRefresh: () => Promise<void>;
  onNotify: (msg: string) => void;
}

export function SyncBar({
  integrations,
  unsyncedCount,
  onRefresh,
  onNotify,
}: SyncBarProps) {
  const [busy, setBusy] = useState<string | null>(null);
  const [modalOpen, setModalOpen] = useState(false);
  const [mode, setMode] = useState<"file" | "text">("file");
  const [file, setFile] = useState<File | null>(null);
  const [weekStart, setWeekStart] = useState("");
  const [subject, setSubject] = useState("Weekly Business Update");
  const [bodyText, setBodyText] = useState("");

  async function runAction(label: string, fn: () => Promise<string>) {
    setBusy(label);
    try {
      const message = await fn();
      onNotify(message);
      await onRefresh();
    } catch (err) {
      onNotify(err instanceof Error ? err.message : "Action failed.");
    } finally {
      setBusy(null);
    }
  }

  async function handleIngestSubmit(e: React.FormEvent) {
    e.preventDefault();
    if (mode === "file") {
      if (!file) {
        onNotify("Choose a .csv, .xlsx, .pdf, .txt, or .eml file first.");
        return;
      }
      await runAction("upload", async () => {
        const res = await uploadReportFile(file, weekStart || undefined, subject || undefined);
        setModalOpen(false);
        setFile(null);
        return res.message || `Ingested ${res.records_count} record(s) from ${file.name}.`;
      });
    } else {
      if (!bodyText.trim()) {
        onNotify("Paste email body text first.");
        return;
      }
      await runAction("text", async () => {
        const res = await ingestEmailText({
          subject,
          sender: "manual-test@local",
          week_start: weekStart || undefined,
          body: bodyText,
        });
        setModalOpen(false);
        setBodyText("");
        return res.message || `Ingested ${res.records_count} record(s) from pasted email.`;
      });
    }
  }

  return (
    <>
      <div className="rounded-xl border border-slate-200 bg-white p-4 shadow-sm">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <div className="flex flex-wrap items-center gap-2 text-xs">
            <StatusBadge
              icon={<Sparkles className="h-3.5 w-3.5" />}
              label={integrations?.gemini_configured ? "Gemini AI Ready" : "Gemini Fallback Mode"}
              active={Boolean(integrations?.gemini_configured)}
            />
            <StatusBadge
              icon={<Mail className="h-3.5 w-3.5" />}
              label={integrations?.imap_configured ? "Gmail IMAP Ready" : "IMAP Local Test Mode"}
              active={Boolean(integrations?.imap_configured)}
            />
            <StatusBadge
              icon={<FileSpreadsheet className="h-3.5 w-3.5" />}
              label={
                integrations?.sheets_configured
                  ? `Google Sheets Ready (${unsyncedCount} pending)`
                  : `Sheets Not Linked (${unsyncedCount} pending)`
              }
              active={Boolean(integrations?.sheets_configured)}
            />
          </div>

          <div className="flex flex-wrap items-center gap-2">
            <button
              onClick={() =>
                runAction("sample", async () => {
                  const res = await loadSampleData();
                  return `Loaded ${res.records_count} sample record(s) from ${res.loaded_files} report(s).`;
                })
              }
              disabled={busy !== null}
              className="inline-flex items-center gap-1.5 rounded-lg border border-slate-300 bg-white px-3 py-1.5 text-sm font-medium text-slate-700 hover:bg-slate-50 disabled:opacity-50"
            >
              <Database className="h-4 w-4" />
              {busy === "sample" ? "Loading..." : "Load Sample Data"}
            </button>

            <button
              onClick={() => setModalOpen(true)}
              disabled={busy !== null}
              className="inline-flex items-center gap-1.5 rounded-lg border border-indigo-200 bg-indigo-50 px-3 py-1.5 text-sm font-medium text-indigo-700 hover:bg-indigo-100 disabled:opacity-50"
            >
              <Upload className="h-4 w-4" />
              Upload / Test Email
            </button>

            <button
              onClick={() =>
                runAction("imap", async () => {
                  const res = await syncImapInbox();
                  return res.message;
                })
              }
              disabled={busy !== null}
              className="inline-flex items-center gap-1.5 rounded-lg bg-slate-900 px-3 py-1.5 text-sm font-medium text-white hover:bg-slate-800 disabled:opacity-50"
            >
              <Mail className="h-4 w-4" />
              {busy === "imap" ? "Checking Inbox..." : "Sync Inbox"}
            </button>

            <button
              onClick={() =>
                runAction("sheets", async () => {
                  const res = await syncGoogleSheets();
                  return res.message;
                })
              }
              disabled={busy !== null}
              className="inline-flex items-center gap-1.5 rounded-lg bg-emerald-600 px-3 py-1.5 text-sm font-medium text-white hover:bg-emerald-700 disabled:opacity-50"
            >
              <FileSpreadsheet className="h-4 w-4" />
              {busy === "sheets" ? "Syncing..." : "Sync Google Sheets"}
            </button>
          </div>
        </div>
      </div>

      {modalOpen && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-slate-900/50 p-4">
          <div className="w-full max-w-lg rounded-2xl bg-white p-6 shadow-xl">
            <div className="mb-4 flex items-center justify-between">
              <h3 className="text-lg font-semibold text-slate-900">
                Ingest Weekly Report (Local Test Mode)
              </h3>
              <button
                onClick={() => setModalOpen(false)}
                className="rounded-lg p-1 text-slate-500 hover:bg-slate-100"
              >
                <X className="h-5 w-5" />
              </button>
            </div>

            <div className="mb-4 flex gap-2 rounded-lg bg-slate-100 p-1 text-sm font-medium">
              <button
                type="button"
                onClick={() => setMode("file")}
                className={`flex-1 rounded-md py-1.5 ${
                  mode === "file" ? "bg-white text-slate-900 shadow-sm" : "text-slate-600"
                }`}
              >
                File (.csv, .xlsx, .pdf, .eml)
              </button>
              <button
                type="button"
                onClick={() => setMode("text")}
                className={`flex-1 rounded-md py-1.5 ${
                  mode === "text" ? "bg-white text-slate-900 shadow-sm" : "text-slate-600"
                }`}
              >
                Paste Email Body
              </button>
            </div>

            <form onSubmit={handleIngestSubmit} className="space-y-4">
              <div className="grid grid-cols-1 gap-3 sm:grid-cols-2">
                <div>
                  <label className="mb-1 block text-xs font-medium text-slate-600">
                    Subject
                  </label>
                  <input
                    type="text"
                    value={subject}
                    onChange={(e) => setSubject(e.target.value)}
                    className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm"
                  />
                </div>
                <div>
                  <label className="mb-1 block text-xs font-medium text-slate-600">
                    Week Start (optional)
                  </label>
                  <input
                    type="date"
                    value={weekStart}
                    onChange={(e) => setWeekStart(e.target.value)}
                    className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm"
                  />
                </div>
              </div>

              {mode === "file" ? (
                <div>
                  <label className="mb-1 block text-xs font-medium text-slate-600">
                    Select Attachment or Email File
                  </label>
                  <input
                    type="file"
                    accept=".csv,.xlsx,.pdf,.txt,.eml"
                    onChange={(e) => setFile(e.target.files?.[0] || null)}
                    className="w-full rounded-lg border border-dashed border-slate-300 p-3 text-sm"
                  />
                </div>
              ) : (
                <div>
                  <label className="mb-1 block text-xs font-medium text-slate-600">
                    Email Body Text
                  </label>
                  <textarea
                    rows={6}
                    value={bodyText}
                    onChange={(e) => setBodyText(e.target.value)}
                    placeholder={"Total Revenue: $19,200\nOrders Completed: 220\nOperating Expenses: $6,400"}
                    className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm"
                  />
                </div>
              )}

              <div className="flex justify-end gap-2">
                <button
                  type="button"
                  onClick={() => setModalOpen(false)}
                  className="rounded-lg border border-slate-300 px-4 py-2 text-sm font-medium text-slate-700 hover:bg-slate-50"
                >
                  Cancel
                </button>
                <button
                  type="submit"
                  disabled={busy !== null}
                  className="rounded-lg bg-indigo-600 px-4 py-2 text-sm font-medium text-white hover:bg-indigo-700 disabled:opacity-50"
                >
                  {busy ? "Processing..." : "Ingest & Analyze"}
                </button>
              </div>
            </form>
          </div>
        </div>
      )}
    </>
  );
}

function StatusBadge({
  icon,
  label,
  active,
}: {
  icon: React.ReactNode;
  label: string;
  active: boolean;
}) {
  return (
    <span
      className={`inline-flex items-center gap-1.5 rounded-full px-2.5 py-1 font-medium ${
        active
          ? "bg-emerald-50 text-emerald-700 ring-1 ring-emerald-200"
          : "bg-amber-50 text-amber-700 ring-1 ring-amber-200"
      }`}
    >
      {icon}
      {label}
    </span>
  );
}
