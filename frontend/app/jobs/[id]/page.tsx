"use client";

import { useEffect, useState } from "react";
import { useParams } from "next/navigation";
import { Music } from "lucide-react";
import ProcessingSpinner from "@/components/ProcessingSpinner";
import GenreResults from "@/components/GenreResults";
import ErrorDisplay from "@/components/ErrorDisplay";
import { getJob, deleteJob, pollJob, type JobResponse } from "@/lib/api";

export default function JobPage() {
  const params = useParams();
  const jobId = params.id as string;

  const [job, setJob] = useState<JobResponse | null>(null);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    if (!jobId) return;

    getJob(jobId)
      .then((data) => {
        setJob(data);
        if (data.status === "queued" || data.status === "processing") {
          return pollJob(
            jobId,
            (updated) => setJob(updated),
            (err) => setError(err.message)
          );
        }
      })
      .catch((err) => {
        setError(err instanceof Error ? err.message : "Failed to load job");
      });
  }, [jobId]);

  return (
    <main className="min-h-screen flex flex-col items-center justify-center px-4 py-16">
      <div className="mb-12 text-center">
        <div className="inline-flex items-center justify-center w-20 h-20 rounded-2xl bg-primary-600 shadow-lg shadow-primary-200 mb-6">
          <Music className="w-10 h-10 text-white" />
        </div>
        <h1 className="text-4xl font-bold text-slate-900 tracking-tight">
          Music Genre Classifier
        </h1>
      </div>

      <div className="w-full max-w-2xl">
        {error && (
          <ErrorDisplay
            message={error}
            onRetry={() => window.location.reload()}
          />
        )}

        {!error && !job && (
          <ProcessingSpinner filename="Loading..." status="queued" />
        )}

        {!error &&
          job &&
          (job.status === "queued" || job.status === "processing") && (
            <ProcessingSpinner filename={job.filename} status={job.status} />
          )}

        {!error && job?.status === "done" && job.results && (
          <GenreResults
            results={job.results}
            filename={job.filename}
            onReset={() => {
              deleteJob(jobId).then(() => {
                window.location.href = "/";
              }).catch((err) => {
                setError(err instanceof Error ? err.message : "Failed to delete job");
              });
            }}
          />
        )}

        {!error && job?.status === "failed" && (
          <ErrorDisplay
            message={job.error || "Classification failed"}
            onRetry={() => (window.location.href = "/")}
          />
        )}
      </div>
    </main>
  );
}
