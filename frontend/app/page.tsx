"use client";

import { useState, useCallback, useEffect } from "react";
import { Music } from "lucide-react";
import DropZone from "@/components/DropZone";
import ProcessingSpinner from "@/components/ProcessingSpinner";
import GenreResults from "@/components/GenreResults";
import ErrorDisplay from "@/components/ErrorDisplay";
import { uploadFile, pollJob, type JobResponse } from "@/lib/api";

type AppState =
  | { step: "idle" }
  | { step: "uploading"; filename: string }
  | { step: "processing"; filename: string; jobId: string; status: string }
  | { step: "done"; filename: string; job: JobResponse }
  | { step: "error"; message: string };

export default function Home() {
  const [state, setState] = useState<AppState>({ step: "idle" });

  useEffect(() => {
    if (state.step !== "processing") return;

    const cleanup = pollJob(
      state.jobId,
      (job) => {
        if (job.status === "done" && job.results) {
          setState({ step: "done", filename: state.filename, job });
        } else if (job.status === "failed") {
          setState({
            step: "error",
            message: job.error || "Classification failed. Please try again.",
          });
        } else {
          setState((prev) =>
            prev.step === "processing"
              ? { ...prev, status: job.status }
              : prev
          );
        }
      },
      (err) => {
        setState({ step: "error", message: err.message });
      }
    );

    return cleanup;
  }, [state.step === "processing" ? state.jobId : null]); // eslint-disable-line react-hooks/exhaustive-deps

  const handleFileSelected = useCallback(async (file: File) => {
    setState({ step: "uploading", filename: file.name });
    try {
      const jobId = await uploadFile(file);
      setState({
        step: "processing",
        filename: file.name,
        jobId,
        status: "queued",
      });
    } catch (err) {
      const message =
        err instanceof Error ? err.message : "Upload failed. Please try again.";
      setState({ step: "error", message });
    }
  }, []);

  const reset = useCallback(() => {
    setState({ step: "idle" });
  }, []);

  return (
    <main className="min-h-screen flex flex-col items-center justify-center px-4 py-16">
      <div className="mb-12 text-center">
        <div className="inline-flex items-center justify-center w-20 h-20 rounded-2xl bg-primary-600 shadow-lg shadow-primary-200 mb-6">
          <Music className="w-10 h-10 text-white" />
        </div>
        <h1 className="text-4xl font-bold text-slate-900 tracking-tight">
          Music Genre Classifier
        </h1>
        <p className="text-slate-500 mt-3 max-w-md mx-auto text-lg">
          Upload an audio file and our ML model will identify its genre with
          confidence scores.
        </p>
      </div>

      <div className="w-full max-w-2xl">
        {state.step === "idle" && (
          <DropZone onFileSelected={handleFileSelected} />
        )}

        {state.step === "uploading" && (
          <ProcessingSpinner filename={state.filename} status="uploading" />
        )}

        {state.step === "processing" && (
          <ProcessingSpinner
            filename={state.filename}
            status={state.status}
          />
        )}

        {state.step === "done" && state.job.results && (
          <GenreResults
            results={state.job.results}
            filename={state.filename}
            onReset={reset}
          />
        )}

        {state.step === "error" && (
          <ErrorDisplay message={state.message} onRetry={reset} />
        )}
      </div>

      <footer className="mt-16 text-center text-sm text-slate-400">
        Powered by{" "}
        <a
          href="https://huggingface.co/mtg-upf/discogs-maest-30s-pw-129e"
          target="_blank"
          rel="noopener noreferrer"
          className="text-primary-500 hover:underline"
        >
          MAEST
        </a>{" "}
        — trained on 400K+ tracks, 400+ genre labels
      </footer>
    </main>
  );
}
