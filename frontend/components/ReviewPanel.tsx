"use client";

import { useState } from "react";
import clsx from "clsx";
import { CheckCircle2, RotateCcw, Send } from "lucide-react";
import { api } from "@/lib/api";

interface Props {
  runId: string;
  reportSections: string[];
  onDecision: (decision: "approved" | "revision_requested") => void;
}

export default function ReviewPanel({ runId, reportSections, onDecision }: Props) {
  const [decision, setDecision] = useState<"approved" | "revision_requested" | null>(null);
  const [notes, setNotes] = useState("");
  const [selectedSections, setSelectedSections] = useState<string[]>([]);
  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const toggleSection = (s: string) =>
    setSelectedSections((prev) =>
      prev.includes(s) ? prev.filter((x) => x !== s) : [...prev, s]
    );

  const handleSubmit = async () => {
    if (!decision) return;
    setSubmitting(true);
    setError(null);
    try {
      await api.submitReview(runId, decision, notes, selectedSections);
      onDecision(decision);
    } catch (e: unknown) {
      setError(e instanceof Error ? e.message : "Submission failed.");
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <div className="bg-white rounded-xl border border-gray-200 p-6 space-y-5">
      <div>
        <h2 className="text-base font-semibold text-gray-900">Review Report</h2>
        <p className="text-sm text-gray-500 mt-0.5">
          Approve the report to finalize it, or request revisions with notes.
        </p>
      </div>

      {/* decision buttons */}
      <div className="grid grid-cols-2 gap-3">
        <DecisionCard
          active={decision === "approved"}
          onClick={() => setDecision("approved")}
          icon={<CheckCircle2 className="w-5 h-5" />}
          label="Approve"
          description="Finalize and export the report"
          colorClass="border-emerald-300 bg-emerald-50 text-emerald-700"
          activeClass="ring-2 ring-emerald-400"
        />
        <DecisionCard
          active={decision === "revision_requested"}
          onClick={() => setDecision("revision_requested")}
          icon={<RotateCcw className="w-5 h-5" />}
          label="Request Revision"
          description="Send back to the writer agent"
          colorClass="border-amber-300 bg-amber-50 text-amber-700"
          activeClass="ring-2 ring-amber-400"
        />
      </div>

      {/* revision details — only shown when revision selected */}
      {decision === "revision_requested" && (
        <div className="space-y-4 animate-in fade-in slide-in-from-top-2 duration-200">
          <div>
            <label className="block text-sm font-medium text-gray-700 mb-1.5">
              Revision notes <span className="text-gray-400 font-normal">(required)</span>
            </label>
            <textarea
              value={notes}
              onChange={(e) => setNotes(e.target.value)}
              rows={3}
              placeholder="Describe what needs to be improved or corrected…"
              className="w-full rounded-lg border border-gray-300 px-3 py-2 text-sm text-gray-900 placeholder-gray-400 focus:outline-none focus:ring-2 focus:ring-blue-500 focus:border-transparent resize-none"
            />
          </div>

          {reportSections.length > 0 && (
            <div>
              <label className="block text-sm font-medium text-gray-700 mb-1.5">
                Sections to revise{" "}
                <span className="text-gray-400 font-normal">(optional)</span>
              </label>
              <div className="flex flex-wrap gap-2">
                {reportSections.map((s) => (
                  <button
                    key={s}
                    onClick={() => toggleSection(s)}
                    className={clsx(
                      "px-2.5 py-1 text-xs rounded-full border font-medium transition-colors",
                      selectedSections.includes(s)
                        ? "bg-blue-600 border-blue-600 text-white"
                        : "bg-white border-gray-300 text-gray-600 hover:border-blue-400"
                    )}
                  >
                    {s}
                  </button>
                ))}
              </div>
            </div>
          )}
        </div>
      )}

      {error && (
        <p className="text-sm text-red-600 bg-red-50 rounded-lg px-3 py-2">{error}</p>
      )}

      <button
        onClick={handleSubmit}
        disabled={
          !decision ||
          submitting ||
          (decision === "revision_requested" && !notes.trim())
        }
        className={clsx(
          "w-full flex items-center justify-center gap-2 py-2.5 px-4 rounded-lg text-sm font-semibold transition-all",
          decision && !(decision === "revision_requested" && !notes.trim())
            ? "bg-gray-900 text-white hover:bg-gray-700 active:scale-[0.98]"
            : "bg-gray-100 text-gray-400 cursor-not-allowed"
        )}
      >
        {submitting ? (
          <span className="animate-spin w-4 h-4 border-2 border-white border-t-transparent rounded-full" />
        ) : (
          <Send className="w-4 h-4" />
        )}
        {submitting ? "Submitting…" : "Submit Review"}
      </button>
    </div>
  );
}

function DecisionCard({
  active, onClick, icon, label, description, colorClass, activeClass,
}: {
  active: boolean;
  onClick: () => void;
  icon: React.ReactNode;
  label: string;
  description: string;
  colorClass: string;
  activeClass: string;
}) {
  return (
    <button
      onClick={onClick}
      className={clsx(
        "flex flex-col items-start gap-1 p-4 rounded-xl border-2 text-left transition-all",
        active ? clsx(colorClass, activeClass) : "border-gray-200 bg-white hover:border-gray-300"
      )}
    >
      <span className={clsx(active ? "" : "text-gray-400")}>{icon}</span>
      <span className={clsx("text-sm font-semibold", active ? "" : "text-gray-700")}>
        {label}
      </span>
      <span className={clsx("text-xs", active ? "opacity-80" : "text-gray-400")}>
        {description}
      </span>
    </button>
  );
}
