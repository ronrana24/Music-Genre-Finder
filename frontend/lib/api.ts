import axios from "axios";

const API = process.env.NEXT_PUBLIC_API_URL || "http://localhost:8000";

export interface GenreResult {
  genre: string;
  confidence: number;
}

export interface JobResponse {
  id: string;
  filename: string;
  status: "queued" | "processing" | "done" | "failed";
  results: GenreResult[] | null;
  error: string | null;
  created_at: string;
  completed_at: string | null;
}

export async function uploadFile(file: File): Promise<string> {
  const form = new FormData();
  form.append("file", file);
  const res = await axios.post(`${API}/jobs/`, form, {
    headers: { "Content-Type": "multipart/form-data" },
  });
  return res.data.job_id as string;
}

export async function getJob(jobId: string): Promise<JobResponse> {
  const res = await axios.get(`${API}/jobs/${jobId}`);
  return res.data;
}

export async function deleteJob(jobId: string): Promise<void> {
  await axios.delete(`${API}/jobs/${jobId}`);
}

export function pollJob(
  jobId: string,
  onUpdate: (job: JobResponse) => void,
  onError: (err: Error) => void
): () => void {
  const interval = setInterval(async () => {
    try {
      const job = await getJob(jobId);
      onUpdate(job);
      if (job.status === "done" || job.status === "failed") {
        clearInterval(interval);
      }
    } catch (err) {
      clearInterval(interval);
      onError(err instanceof Error ? err : new Error("Polling failed"));
    }
  }, 2000);

  return () => clearInterval(interval);
}
