export type RunStatus =
  | "pending"
  | "planning"
  | "researching"
  | "verifying"
  | "writing"
  | "qa"
  | "awaiting_review"
  | "revising"
  | "complete"
  | "failed";

export type ReviewDecision = "approved" | "revision_requested";

export interface Citation {
  id: string;
  url: string;
  title: string;
  snippet: string;
  source_type: "web" | "vector_store";
  credibility_score: number;
}

export interface Report {
  draft: string;
  final: string;
  sections: Record<string, string>;
  qa_feedback: string;
  revision_count: number;
  review_decision: ReviewDecision | null;
  citations: Citation[];
}

export interface Run {
  run_id: string;
  topic: string;
  status: RunStatus;
  created_at: string;
  updated_at: string;
  error: string | null;
  total_prompt_tokens: number;
  total_completion_tokens: number;
  total_cost_usd: number;
  report: Report | null;
}

// SSE event shapes
export type SSEEventType =
  | "node_complete"
  | "awaiting_review"
  | "complete"
  | "error";

export interface SSEEvent {
  type: SSEEventType;
  node?: string;
  status?: string;
  run_id?: string;
  error?: string;
  timestamp: string;
}

// Agent node metadata for graph visualisation
export interface AgentNode {
  id: string;
  label: string;
  description: string;
  order: number;
}
