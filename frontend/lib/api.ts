import { useEffect, useRef, useState } from "react";
import type { Run, SSEEvent } from "@/types";

const API_URL = process.env.NEXT_PUBLIC_API_URL ?? "http://localhost:8000";
const API_KEY = process.env.NEXT_PUBLIC_API_KEY ?? "dev-secret";

const headers = () => ({
  "Content-Type": "application/json",
  "X-API-Key": API_KEY,
});

async function apiFetch<T>(path: string, init?: RequestInit): Promise<T> {
  const res = await fetch(`${API_URL}${path}`, {
    ...init,
    headers: { ...headers(), ...(init?.headers ?? {}) },
  });
  if (!res.ok) {
    const body = await res.json().catch(() => ({}));
    throw new Error(body.detail ?? `HTTP ${res.status}`);
  }
  return res.json() as Promise<T>;
}

// ── API calls ─────────────────────────────────────────────────────────────────

export const api = {
  createRun: (topic: string) =>
    apiFetch<{ run_id: string; status: string }>("/runs", {
      method: "POST",
      body: JSON.stringify({ topic }),
    }),

  getRun: (runId: string) => apiFetch<Run>(`/runs/${runId}`),

  submitReview: (
    runId: string,
    decision: "approved" | "revision_requested",
    notes: string,
    sections: string[]
  ) =>
    apiFetch(`/runs/${runId}/review`, {
      method: "POST",
      body: JSON.stringify({ decision, notes, sections_to_revise: sections }),
    }),

  exportUrl: (runId: string, fmt: "pdf" | "docx") =>
    `${API_URL}/runs/${runId}/export/${fmt}`,
};

// ── SSE hook ──────────────────────────────────────────────────────────────────

export interface UseSSEResult {
  events: SSEEvent[];
  connected: boolean;
  done: boolean;
}

export function useRunStream(runId: string | null): UseSSEResult {
  const [events, setEvents] = useState<SSEEvent[]>([]);
  const [connected, setConnected] = useState(false);
  const [done, setDone] = useState(false);
  const esRef = useRef<EventSource | null>(null);

  useEffect(() => {
    if (!runId || done) return;

    // EventSource doesn't support custom headers — pass key as query param
    const url = `${API_URL}/runs/${runId}/stream?api_key=${API_KEY}`;
    const es = new EventSource(url);
    esRef.current = es;

    es.onopen = () => setConnected(true);

    es.onmessage = (e) => {
      try {
        const event: SSEEvent = JSON.parse(e.data);
        setEvents((prev) => [...prev, event]);
        if (["complete", "error", "awaiting_review"].includes(event.type)) {
          setDone(true);
          es.close();
        }
      } catch {
        // malformed event — ignore
      }
    };

    es.onerror = () => {
      setConnected(false);
      es.close();
    };

    return () => {
      es.close();
      esRef.current = null;
    };
  }, [runId, done]);

  return { events, connected, done };
}
