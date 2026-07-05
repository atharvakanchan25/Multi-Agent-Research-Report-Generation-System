"use client";

import { useEffect, useRef } from "react";
import clsx from "clsx";
import { AlertCircle, CheckCircle2, Clock, Info } from "lucide-react";
import type { SSEEvent } from "@/types";

const NODE_LABELS: Record<string, string> = {
  supervisor:   "Supervisor",
  researcher:   "Researcher",
  critic:       "Critic",
  writer:       "Writer",
  qa:           "QA Reviewer",
  human_review: "Human Review",
};

function eventToMessage(e: SSEEvent): { text: string; variant: "info" | "success" | "warning" | "error" } {
  switch (e.type) {
    case "node_complete":
      return { text: `${NODE_LABELS[e.node!] ?? e.node} completed`, variant: "success" };
    case "awaiting_review":
      return { text: "Report ready — awaiting your review", variant: "warning" };
    case "complete":
      return { text: "Run complete. Report finalized.", variant: "success" };
    case "error":
      return { text: `Error: ${e.error ?? "unknown"}`, variant: "error" };
    default:
      return { text: JSON.stringify(e), variant: "info" };
  }
}

interface Props {
  events: SSEEvent[];
  connected: boolean;
}

export default function ProgressFeed({ events, connected }: Props) {
  const bottomRef = useRef<HTMLDivElement>(null);

  useEffect(() => {
    bottomRef.current?.scrollIntoView({ behavior: "smooth" });
  }, [events]);

  return (
    <div className="bg-white rounded-xl border border-gray-200 p-6">
      <div className="flex items-center justify-between mb-4">
        <h2 className="text-sm font-semibold text-gray-500 uppercase tracking-wider">
          Live Events
        </h2>
        <span
          className={clsx(
            "flex items-center gap-1.5 text-xs font-medium px-2 py-0.5 rounded-full",
            connected
              ? "bg-emerald-50 text-emerald-700"
              : "bg-gray-100 text-gray-500"
          )}
        >
          <span
            className={clsx(
              "w-1.5 h-1.5 rounded-full",
              connected ? "bg-emerald-500 animate-pulse" : "bg-gray-400"
            )}
          />
          {connected ? "Connected" : "Disconnected"}
        </span>
      </div>

      <div className="space-y-2 max-h-72 overflow-y-auto pr-1">
        {events.length === 0 && (
          <p className="text-sm text-gray-400 italic">Waiting for events…</p>
        )}
        {events.map((e, i) => {
          const { text, variant } = eventToMessage(e);
          return (
            <div
              key={i}
              className={clsx(
                "flex items-start gap-2.5 text-sm rounded-lg px-3 py-2",
                variant === "success" && "bg-emerald-50 text-emerald-800",
                variant === "warning" && "bg-amber-50 text-amber-800",
                variant === "error"   && "bg-red-50 text-red-800",
                variant === "info"    && "bg-gray-50 text-gray-700"
              )}
            >
              <span className="mt-0.5 shrink-0">
                {variant === "success" && <CheckCircle2 className="w-4 h-4" />}
                {variant === "warning" && <Clock className="w-4 h-4" />}
                {variant === "error"   && <AlertCircle className="w-4 h-4" />}
                {variant === "info"    && <Info className="w-4 h-4" />}
              </span>
              <span className="flex-1">{text}</span>
              <span className="text-xs opacity-50 shrink-0">
                {new Date(e.timestamp).toLocaleTimeString()}
              </span>
            </div>
          );
        })}
        <div ref={bottomRef} />
      </div>
    </div>
  );
}
