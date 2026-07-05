"use client";

import clsx from "clsx";
import {
  BrainCircuit,
  CheckCircle2,
  Circle,
  FileSearch,
  FileText,
  Loader2,
  ShieldCheck,
  UserCheck,
} from "lucide-react";
import type { RunStatus, SSEEvent } from "@/types";

const NODES = [
  { id: "supervisor",   label: "Supervisor",   icon: BrainCircuit, description: "Plans research strategy" },
  { id: "researcher",   label: "Researcher",   icon: FileSearch,   description: "Parallel web + KB search" },
  { id: "critic",       label: "Critic",       icon: ShieldCheck,  description: "Fact-checks & scores sources" },
  { id: "writer",       label: "Writer",       icon: FileText,     description: "Synthesizes report draft" },
  { id: "qa",           label: "QA",           icon: CheckCircle2, description: "Checks completeness & citations" },
  { id: "human_review", label: "Human Review", icon: UserCheck,    description: "Awaiting your approval" },
];

type NodeState = "pending" | "active" | "complete" | "failed";

function deriveNodeStates(
  events: SSEEvent[],
  runStatus: RunStatus
): Record<string, NodeState> {
  const completed = new Set(
    events.filter((e) => e.type === "node_complete").map((e) => e.node!)
  );
  const lastEvent = events.at(-1);
  const activeNode =
    lastEvent?.type === "node_complete" ? undefined : lastEvent?.node;

  return Object.fromEntries(
    NODES.map(({ id }) => {
      if (runStatus === "failed") return [id, "failed" as NodeState];
      if (completed.has(id)) return [id, "complete" as NodeState];
      if (activeNode === id) return [id, "active" as NodeState];
      return [id, "pending" as NodeState];
    })
  );
}

interface Props {
  events: SSEEvent[];
  runStatus: RunStatus;
}

export default function AgentGraph({ events, runStatus }: Props) {
  const states = deriveNodeStates(events, runStatus);

  return (
    <div className="bg-white rounded-xl border border-gray-200 p-6">
      <h2 className="text-sm font-semibold text-gray-500 uppercase tracking-wider mb-5">
        Agent Pipeline
      </h2>
      <div className="flex flex-col gap-0">
        {NODES.map(({ id, label, icon: Icon, description }, idx) => {
          const state = states[id] ?? "pending";
          return (
            <div key={id} className="flex items-stretch gap-4">
              {/* connector line + icon */}
              <div className="flex flex-col items-center">
                <div
                  className={clsx(
                    "w-9 h-9 rounded-full flex items-center justify-center shrink-0 border-2 transition-all duration-500",
                    state === "complete" && "bg-emerald-50 border-emerald-400 text-emerald-600",
                    state === "active"   && "bg-blue-50 border-blue-400 text-blue-600 shadow-md shadow-blue-100",
                    state === "pending"  && "bg-gray-50 border-gray-200 text-gray-300",
                    state === "failed"   && "bg-red-50 border-red-400 text-red-500"
                  )}
                >
                  {state === "active" ? (
                    <Loader2 className="w-4 h-4 animate-spin" />
                  ) : (
                    <Icon className="w-4 h-4" />
                  )}
                </div>
                {idx < NODES.length - 1 && (
                  <div
                    className={clsx(
                      "w-0.5 flex-1 my-1 min-h-[1.5rem] transition-colors duration-500",
                      state === "complete" ? "bg-emerald-300" : "bg-gray-200"
                    )}
                  />
                )}
              </div>

              {/* label + description */}
              <div className="pb-5 pt-1.5">
                <p
                  className={clsx(
                    "text-sm font-medium leading-none",
                    state === "active"   && "text-blue-700",
                    state === "complete" && "text-gray-800",
                    state === "pending"  && "text-gray-400",
                    state === "failed"   && "text-red-600"
                  )}
                >
                  {label}
                  {state === "active" && (
                    <span className="ml-2 text-xs font-normal text-blue-500 animate-pulse">
                      running…
                    </span>
                  )}
                </p>
                <p className="text-xs text-gray-400 mt-0.5">{description}</p>
              </div>
            </div>
          );
        })}
      </div>
    </div>
  );
}
