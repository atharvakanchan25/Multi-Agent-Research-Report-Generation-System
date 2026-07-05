"use client";

import { useEffect, useState } from "react";
import { useRouter } from "next/navigation";
import clsx from "clsx";
import { AlertCircle, ArrowLeft, Clock } from "lucide-react";
import AgentGraph from "@/components/AgentGraph";
import ProgressFeed from "@/components/ProgressFeed";
import ReportViewer from "@/components/ReportViewer";
import { api, useRunStream } from "@/lib/api";
import type { Run } from "@/types";

const POLL_INTERVAL_MS = 4000;
const TERMINAL_STATUSES = new Set(["complete", "failed", "awaiting_review"]);

export default function RunPage({ params }: { params: { id: string } }) {
  const router = useRouter();
  const runId = params.id;

  const [run, setRun] = useState<Run | null>(null);
  const [fetchError, setFetchError] = useState<string | null>(null);

  const { events, connected, done } = useRunStream(runId);

  // poll run status until terminal
  useEffect(() => {
    let timer: ReturnType<typeof setTimeout>;

    const poll = async () => {
      try {
        const data = await api.getRun(runId);
        setRun(data);
        if (!TERMINAL_STATUSES.has(data.status)) {
          timer = setTimeout(poll, POLL_INTERVAL_MS);
        }
      } catch (e: unknown) {
        setFetchError(e instanceof Error ? e.message : "Failed to load run.");
      }
    };

    poll();
    return () => clearTimeout(timer);
  }, [runId, done]);

  if (fetchError) {
    return (
      <div className="flex flex-col items-center justify-center py-24 gap-3 text-red-600">
        <AlertCircle className="w-8 h-8" />
        <p className="text-sm font-medium">{fetchError}</p>
      </div>
    );
  }

  if (!run) {
    return (
      <div className="flex items-center justify-center py-24">
        <span className="animate-spin w-6 h-6 border-2 border-gray-300 border-t-gray-700 rounded-full" />
      </div>
    );
  }

  const showReport = run.report && (run.report.draft || run.report.final);
  const isAwaitingReview = run.status === "awaiting_review";

  return (
    <div className="space-y-6">
      {/* breadcrumb + status bar */}
      <div className="flex items-start justify-between gap-4">
        <div className="flex-1 min-w-0">
          <button
            onClick={() => router.push("/")}
            className="flex items-center gap-1.5 text-xs text-gray-400 hover:text-gray-600 mb-2 transition-colors"
          >
            <ArrowLeft className="w-3.5 h-3.5" /> New research
          </button>
          <h1 className="text-lg font-semibold text-gray-900 truncate">{run.topic}</h1>
          <p className="text-xs text-gray-400 mt-0.5 font-mono">{run.run_id}</p>
        </div>
        <StatusBadge status={run.status} />
      </div>

      {/* main layout */}
      <div className="grid grid-cols-1 lg:grid-cols-[280px_1fr] gap-6">
        {/* left column: agent graph + progress feed */}
        <div className="space-y-4">
          <AgentGraph events={events} runStatus={run.status} />
          <ProgressFeed events={events} connected={connected} />
          <RunMeta run={run} />
        </div>

        {/* right column: report or waiting state */}
        <div>
          {showReport ? (
            <div className="space-y-4">
              <ReportViewer runId={runId} report={run.report!} />
              {isAwaitingReview && (
                <div className="bg-amber-50 border border-amber-200 rounded-xl px-5 py-4 flex items-center justify-between gap-4">
                  <div>
                    <p className="text-sm font-semibold text-amber-800">
                      Report ready for review
                    </p>
                    <p className="text-xs text-amber-600 mt-0.5">
                      Review the draft above, then approve or request revisions.
                    </p>
                  </div>
                  <button
                    onClick={() => router.push(`/runs/${runId}/review`)}
                    className="shrink-0 bg-amber-600 text-white text-sm font-semibold px-4 py-2 rounded-lg hover:bg-amber-700 transition-colors"
                  >
                    Review →
                  </button>
                </div>
              )}
            </div>
          ) : (
            <WaitingState status={run.status} />
          )}
        </div>
      </div>
    </div>
  );
}

function StatusBadge({ status }: { status: string }) {
  const cfg: Record<string, { color: string; dot: string }> = {
    pending:         { color: "bg-gray-100 text-gray-600",    dot: "bg-gray-400" },
    planning:        { color: "bg-blue-50 text-blue-700",     dot: "bg-blue-500 animate-pulse" },
    researching:     { color: "bg-blue-50 text-blue-700",     dot: "bg-blue-500 animate-pulse" },
    verifying:       { color: "bg-violet-50 text-violet-700", dot: "bg-violet-500 animate-pulse" },
    writing:         { color: "bg-indigo-50 text-indigo-700", dot: "bg-indigo-500 animate-pulse" },
    qa:              { color: "bg-cyan-50 text-cyan-700",     dot: "bg-cyan-500 animate-pulse" },
    awaiting_review: { color: "bg-amber-50 text-amber-700",   dot: "bg-amber-500" },
    revising:        { color: "bg-orange-50 text-orange-700", dot: "bg-orange-500 animate-pulse" },
    complete:        { color: "bg-emerald-50 text-emerald-700", dot: "bg-emerald-500" },
    failed:          { color: "bg-red-50 text-red-700",       dot: "bg-red-500" },
  };
  const { color, dot } = cfg[status] ?? cfg.pending;
  return (
    <span className={clsx("flex items-center gap-1.5 text-xs font-semibold px-3 py-1.5 rounded-full shrink-0", color)}>
      <span className={clsx("w-1.5 h-1.5 rounded-full", dot)} />
      {status.replace("_", " ")}
    </span>
  );
}

function WaitingState({ status }: { status: string }) {
  return (
    <div className="flex flex-col items-center justify-center h-80 bg-white rounded-xl border border-gray-200 gap-4 text-center px-8">
      <div className="w-12 h-12 rounded-full bg-blue-50 flex items-center justify-center">
        <Clock className="w-6 h-6 text-blue-500 animate-pulse-slow" />
      </div>
      <div>
        <p className="text-sm font-semibold text-gray-800">Agents are working…</p>
        <p className="text-xs text-gray-400 mt-1">
          Current stage: <span className="font-medium text-gray-600">{status.replace("_", " ")}</span>
        </p>
        <p className="text-xs text-gray-400 mt-0.5">
          The report will appear here once the writer agent completes.
        </p>
      </div>
    </div>
  );
}

function RunMeta({ run }: { run: Run }) {
  return (
    <div className="bg-white rounded-xl border border-gray-200 p-4 text-xs text-gray-500 space-y-1.5">
      <p className="font-semibold text-gray-700 text-sm mb-2">Run Details</p>
      <MetaRow label="Prompt tokens" value={run.total_prompt_tokens.toLocaleString()} />
      <MetaRow label="Completion tokens" value={run.total_completion_tokens.toLocaleString()} />
      <MetaRow label="Est. cost" value={`$${run.total_cost_usd.toFixed(4)}`} />
      <MetaRow label="Started" value={new Date(run.created_at).toLocaleString()} />
    </div>
  );
}

function MetaRow({ label, value }: { label: string; value: string }) {
  return (
    <div className="flex justify-between">
      <span>{label}</span>
      <span className="font-medium text-gray-700">{value}</span>
    </div>
  );
}
