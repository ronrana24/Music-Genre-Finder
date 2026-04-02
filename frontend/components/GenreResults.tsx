"use client";

import { Music, AlertTriangle, RotateCcw } from "lucide-react";
import type { GenreResult } from "@/lib/api";

const GENRE_COLORS = [
  "bg-primary-500",
  "bg-indigo-500",
  "bg-violet-500",
  "bg-purple-500",
  "bg-fuchsia-500",
];

function formatGenreName(raw: string): string {
  return raw
    .replace(/---/g, " / ")
    .replace(/--/g, " - ")
    .split("/")
    .map((part) => part.trim())
    .filter(Boolean)
    .pop()
    ?.split("-")
    .map((w) => w.charAt(0).toUpperCase() + w.slice(1))
    .join(" ") || raw;
}

interface GenreResultsProps {
  results: GenreResult[];
  filename: string;
  onReset: () => void;
}

export default function GenreResults({
  results,
  filename,
  onReset,
}: GenreResultsProps) {
  const topResult = results[0];
  const isUncertain = topResult && topResult.confidence < 40;

  return (
    <div className="w-full max-w-xl mx-auto">
      <div className="text-center mb-8">
        <div className="inline-flex items-center justify-center w-16 h-16 rounded-full bg-green-100 mb-4">
          <Music className="w-8 h-8 text-green-600" />
        </div>
        <h2 className="text-2xl font-bold text-slate-800">
          {formatGenreName(topResult.genre)}
        </h2>
        <p className="text-slate-500 mt-1">{filename}</p>

        {isUncertain && (
          <div className="mt-3 inline-flex items-center gap-2 text-amber-600 bg-amber-50 px-4 py-2 rounded-lg text-sm">
            <AlertTriangle className="w-4 h-4" />
            Uncertain classification — confidence is below 40%
          </div>
        )}
      </div>

      <div className="bg-white rounded-2xl shadow-lg shadow-slate-200/50 border border-slate-100 p-6">
        <h3 className="text-sm font-semibold text-slate-500 uppercase tracking-wider mb-4">
          Top Genres
        </h3>
        <div className="space-y-4">
          {results.map((result, i) => (
            <div key={result.genre}>
              <div className="flex justify-between items-baseline mb-1.5">
                <span className="text-sm font-medium text-slate-700">
                  {formatGenreName(result.genre)}
                </span>
                <span className="text-sm font-semibold text-slate-500">
                  {result.confidence.toFixed(1)}%
                </span>
              </div>
              <div className="w-full h-3 bg-slate-100 rounded-full overflow-hidden">
                <div
                  className={`h-full rounded-full transition-all duration-700 ease-out ${GENRE_COLORS[i % GENRE_COLORS.length]}`}
                  style={{ width: `${Math.min(result.confidence, 100)}%` }}
                />
              </div>
            </div>
          ))}
        </div>
      </div>

      <button
        type="button"
        onClick={onReset}
        className="mt-8 w-full py-3 px-6 bg-white hover:bg-slate-50 text-slate-700 font-semibold
          rounded-xl transition-colors duration-200 border border-slate-200 flex items-center justify-center gap-2"
      >
        <RotateCcw className="w-4 h-4" />
        Classify Another Track
      </button>
    </div>
  );
}
