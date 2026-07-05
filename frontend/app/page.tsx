"use client";

import { useState } from "react";
import { useRouter } from "next/navigation";
import { ArrowRight, BookOpen, Loader2 } from "lucide-react";
import { api } from "@/lib/api";

const EXAMPLES = [
  "Impact of quantum computing on current encryption standards",
  "The role of large language models in drug discovery",
  "Economic implications of widespread autonomous vehicle adoption",
  "How CRISPR gene editing is reshaping modern medicine",
];

export default function HomePage() {
  const router = useRouter();
  const [topic, setTopic] = useState("");
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    if (topic.trim().length < 10) {
      setError("Topic must be at least 10 characters.");
      return;
    }
    setLoading(true);
    setError(null);
    try {
      const { run_id } = await api.createRun(topic.trim());
      router.push(`/runs/${run_id}`);
    } catch (err: unknown) {
      setError(err instanceof Error ? err.message : "Failed to start run.");
      setLoading(false);
    }
  };

  return (
    <div className="max-w-2xl mx-auto">
      {/* hero */}
      <div className="text-center mb-10">
        <div className="inline-flex items-center gap-2 bg-blue-50 text-blue-700 text-xs font-medium px-3 py-1.5 rounded-full mb-4">
          <span className="w-1.5 h-1.5 rounded-full bg-blue-500 animate-pulse" />
          Powered by LangGraph + Ollama
        </div>
        <h1 className="text-3xl font-bold text-gray-900 mb-3">
          Multi-Agent Research System
        </h1>
        <p className="text-gray-500 text-base leading-relaxed">
          Submit a research topic. A team of specialized AI agents will plan,
          research, fact-check, and write a structured report — then hand it
          to you for review.
        </p>
      </div>

      {/* form */}
      <form onSubmit={handleSubmit} className="space-y-4">
        <div>
          <label
            htmlFor="topic"
            className="block text-sm font-medium text-gray-700 mb-1.5"
          >
            Research topic or question
          </label>
          <textarea
            id="topic"
            value={topic}
            onChange={(e) => { setTopic(e.target.value); setError(null); }}
            rows={3}
            placeholder="e.g. Impact of quantum computing on current encryption standards"
            className="w-full rounded-xl border border-gray-300 px-4 py-3 text-sm text-gray-900 placeholder-gray-400 focus:outline-none focus:ring-2 focus:ring-blue-500 focus:border-transparent resize-none shadow-sm"
          />
          <div className="flex justify-between mt-1">
            {error ? (
              <p className="text-xs text-red-600">{error}</p>
            ) : (
              <span />
            )}
            <span className="text-xs text-gray-400">{topic.length} / 2000</span>
          </div>
        </div>

        <button
          type="submit"
          disabled={loading || topic.trim().length < 10}
          className="w-full flex items-center justify-center gap-2 bg-gray-900 text-white py-3 px-6 rounded-xl text-sm font-semibold hover:bg-gray-700 disabled:bg-gray-200 disabled:text-gray-400 disabled:cursor-not-allowed transition-all active:scale-[0.98]"
        >
          {loading ? (
            <Loader2 className="w-4 h-4 animate-spin" />
          ) : (
            <ArrowRight className="w-4 h-4" />
          )}
          {loading ? "Starting research…" : "Start Research"}
        </button>
      </form>

      {/* example topics */}
      <div className="mt-8">
        <p className="text-xs font-medium text-gray-400 uppercase tracking-wider mb-3 flex items-center gap-2">
          <BookOpen className="w-3.5 h-3.5" /> Example topics
        </p>
        <div className="space-y-2">
          {EXAMPLES.map((ex) => (
            <button
              key={ex}
              onClick={() => setTopic(ex)}
              className="w-full text-left text-sm text-gray-600 bg-white border border-gray-200 rounded-lg px-4 py-2.5 hover:border-blue-300 hover:text-blue-700 transition-colors"
            >
              {ex}
            </button>
          ))}
        </div>
      </div>
    </div>
  );
}
