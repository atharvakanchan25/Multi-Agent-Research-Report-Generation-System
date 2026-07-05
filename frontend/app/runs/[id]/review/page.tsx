"use client";

import { useEffect, useState } from "react";
import { useRouter } from "next/navigation";
import { AlertCircle, ArrowLeft } from "lucide-react";
import ReportViewer from "@/components/ReportViewer";
import ReviewPanel from "@/components/ReviewPanel";
import { api } from "@/lib/api";
import type { Run } from "@/types";

export default function ReviewPage({ params }: { params: { id: string } }) {
  const router = useRouter();
  const runId = params.id;

  const [run, setRun] = useState<Run | null>(null);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    api.getRun(runId)
      .then(setRun)
      .catch((e: unknown) =>
        setError(e instanceof Error ? e.message : "Failed to load run.")
      );
  }, [runId]);

  const handleDecision = (decision: "approved" | "revision_requested") => {
    if (decision === "approved") {
      router.push(`/runs/${runId}?reviewed=1`);
    } else {
      router.push(`/runs/${runId}?revision=1`);
    }
  };

  if (error) {
    return (
      <div className="flex flex-col items-center justify-center py-24 gap-3 text-red-600">
        <AlertCircle className="w-8 h-8" />
        <p className="text-sm font-medium">{error}</p>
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

  if (!run.report) {
    return (
      <div className="text-center py-24 text-gray-500 text-sm">
        No report available yet.
      </div>
    );
  }

  const sectionNames = Object.keys(run.report.sections);

  return (
    <div className="space-y-6 max-w-5xl mx-auto">
      <div>
        <button
          onClick={() => router.push(`/runs/${runId}`)}
          className="flex items-center gap-1.5 text-xs text-gray-400 hover:text-gray-600 mb-2 transition-colors"
        >
          <ArrowLeft className="w-3.5 h-3.5" /> Back to run
        </button>
        <h1 className="text-xl font-semibold text-gray-900">Review Report</h1>
        <p className="text-sm text-gray-500 mt-0.5 truncate">{run.topic}</p>
      </div>

      <div className="grid grid-cols-1 lg:grid-cols-[1fr_320px] gap-6 items-start">
        <ReportViewer runId={runId} report={run.report} />
        <div className="lg:sticky lg:top-6">
          <ReviewPanel
            runId={runId}
            reportSections={sectionNames}
            onDecision={handleDecision}
          />
        </div>
      </div>
    </div>
  );
}
