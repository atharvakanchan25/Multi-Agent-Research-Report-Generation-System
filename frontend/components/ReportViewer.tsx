"use client";

import { useState } from "react";
import ReactMarkdown from "react-markdown";
import remarkGfm from "remark-gfm";
import clsx from "clsx";
import { Download, ExternalLink, FileText } from "lucide-react";
import type { Citation, Report } from "@/types";
import { api } from "@/lib/api";

interface Props {
  runId: string;
  report: Report;
}

export default function ReportViewer({ runId, report }: Props) {
  const [activeTab, setActiveTab] = useState<"report" | "citations">("report");
  const text = report.final || report.draft;

  return (
    <div className="bg-white rounded-xl border border-gray-200 overflow-hidden">
      {/* toolbar */}
      <div className="flex items-center justify-between px-6 py-3 border-b border-gray-100 bg-gray-50">
        <div className="flex gap-1">
          {(["report", "citations"] as const).map((tab) => (
            <button
              key={tab}
              onClick={() => setActiveTab(tab)}
              className={clsx(
                "px-3 py-1.5 text-sm rounded-md font-medium transition-colors",
                activeTab === tab
                  ? "bg-white text-gray-900 shadow-sm border border-gray-200"
                  : "text-gray-500 hover:text-gray-700"
              )}
            >
              {tab === "report" ? "Report" : `Citations (${report.citations.length})`}
            </button>
          ))}
        </div>

        <div className="flex gap-2">
          <ExportButton runId={runId} fmt="pdf" label="PDF" />
          <ExportButton runId={runId} fmt="docx" label="DOCX" />
        </div>
      </div>

      {/* content */}
      <div className="p-6 overflow-y-auto max-h-[70vh]">
        {activeTab === "report" ? (
          <MarkdownReport text={text} citations={report.citations} />
        ) : (
          <CitationsList citations={report.citations} />
        )}
      </div>

      {/* QA feedback banner */}
      {report.qa_feedback && (
        <div className="px-6 py-3 bg-blue-50 border-t border-blue-100 text-sm text-blue-700">
          <span className="font-medium">QA feedback: </span>
          {report.qa_feedback}
        </div>
      )}
    </div>
  );
}

// ── Markdown renderer with citation tooltip support ───────────────────────────

function MarkdownReport({ text, citations }: { text: string; citations: Citation[] }) {
  return (
    <div className="prose prose-gray max-w-none prose-headings:text-gray-900 prose-a:text-blue-600">
      <ReactMarkdown
        remarkPlugins={[remarkGfm]}
        components={{
          // intercept inline text to replace [N] with citation badges
          p: ({ children }) => (
            <p>{injectCitationBadges(children, citations)}</p>
          ),
          li: ({ children }) => (
            <li>{injectCitationBadges(children, citations)}</li>
          ),
        }}
      >
        {text}
      </ReactMarkdown>
    </div>
  );
}

function injectCitationBadges(
  children: React.ReactNode,
  citations: Citation[]
): React.ReactNode {
  if (typeof children !== "string") return children;
  const parts = children.split(/(\[\d+\])/g);
  return parts.map((part, i) => {
    const match = part.match(/^\[(\d+)\]$/);
    if (!match) return part;
    const idx = parseInt(match[1], 10) - 1;
    const citation = citations[idx];
    if (!citation) return part;
    return <CitationBadge key={i} num={parseInt(match[1], 10)} citation={citation} />;
  });
}

function CitationBadge({ num, citation }: { num: number; citation: Citation }) {
  const [open, setOpen] = useState(false);
  return (
    <span className="relative inline-block">
      <button
        onClick={() => setOpen((v) => !v)}
        className="inline-flex items-center justify-center w-5 h-5 text-xs font-bold rounded-full bg-blue-100 text-blue-700 hover:bg-blue-200 transition-colors align-super mx-0.5"
      >
        {num}
      </button>
      {open && (
        <div className="absolute z-10 bottom-full left-1/2 -translate-x-1/2 mb-2 w-72 bg-white border border-gray-200 rounded-lg shadow-lg p-3 text-left">
          <p className="text-xs font-semibold text-gray-800 mb-1 line-clamp-2">
            {citation.title}
          </p>
          <p className="text-xs text-gray-500 mb-2 line-clamp-3">{citation.snippet}</p>
          <div className="flex items-center justify-between">
            <span
              className={clsx(
                "text-xs px-1.5 py-0.5 rounded font-medium",
                citation.source_type === "web"
                  ? "bg-blue-50 text-blue-700"
                  : "bg-purple-50 text-purple-700"
              )}
            >
              {citation.source_type === "web" ? "Web" : "Knowledge Base"}
            </span>
            <span className="text-xs text-gray-400">
              {Math.round(citation.credibility_score * 100)}% credibility
            </span>
          </div>
          {citation.url && (
            <a
              href={citation.url}
              target="_blank"
              rel="noopener noreferrer"
              className="mt-2 flex items-center gap-1 text-xs text-blue-600 hover:underline"
            >
              <ExternalLink className="w-3 h-3" /> View source
            </a>
          )}
        </div>
      )}
    </span>
  );
}

// ── Citations list tab ────────────────────────────────────────────────────────

function CitationsList({ citations }: { citations: Citation[] }) {
  if (citations.length === 0)
    return <p className="text-sm text-gray-400 italic">No citations recorded.</p>;

  return (
    <ol className="space-y-3">
      {citations.map((c, i) => (
        <li key={c.id} className="flex gap-3 text-sm">
          <span className="shrink-0 w-6 h-6 rounded-full bg-gray-100 text-gray-600 flex items-center justify-center text-xs font-bold">
            {i + 1}
          </span>
          <div className="flex-1 min-w-0">
            <p className="font-medium text-gray-800 truncate">{c.title || "Untitled"}</p>
            <p className="text-gray-500 text-xs mt-0.5 line-clamp-2">{c.snippet}</p>
            <div className="flex items-center gap-3 mt-1">
              {c.url && (
                <a
                  href={c.url}
                  target="_blank"
                  rel="noopener noreferrer"
                  className="text-xs text-blue-600 hover:underline flex items-center gap-1 truncate max-w-xs"
                >
                  <ExternalLink className="w-3 h-3 shrink-0" />
                  {c.url}
                </a>
              )}
              <span className="text-xs text-gray-400 shrink-0">
                {Math.round(c.credibility_score * 100)}% credibility
              </span>
            </div>
          </div>
        </li>
      ))}
    </ol>
  );
}

// ── Export button ─────────────────────────────────────────────────────────────

function ExportButton({ runId, fmt, label }: { runId: string; fmt: "pdf" | "docx"; label: string }) {
  return (
    <a
      href={api.exportUrl(runId, fmt)}
      download
      className="flex items-center gap-1.5 px-3 py-1.5 text-xs font-medium rounded-md border border-gray-200 text-gray-600 hover:bg-gray-50 hover:text-gray-900 transition-colors"
    >
      <Download className="w-3.5 h-3.5" />
      {label}
    </a>
  );
}
