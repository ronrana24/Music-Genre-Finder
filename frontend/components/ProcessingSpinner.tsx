"use client";

interface ProcessingSpinnerProps {
  filename: string;
  status: string;
}

export default function ProcessingSpinner({
  filename,
  status,
}: ProcessingSpinnerProps) {
  const statusText =
    status === "queued" ? "Waiting in queue..." : "Analyzing audio...";

  return (
    <div className="w-full max-w-xl mx-auto text-center">
      <div className="relative w-24 h-24 mx-auto mb-6">
        <div className="absolute inset-0 rounded-full border-4 border-slate-200" />
        <div className="absolute inset-0 rounded-full border-4 border-primary-500 border-t-transparent animate-spin" />
        <div className="absolute inset-3 rounded-full border-4 border-primary-300 border-b-transparent animate-spin [animation-direction:reverse] [animation-duration:1.5s]" />
      </div>
      <h2 className="text-xl font-semibold text-slate-800">{statusText}</h2>
      <p className="text-slate-500 mt-2">{filename}</p>
      <div className="mt-6 flex items-center justify-center gap-2">
        <div className="w-2 h-2 rounded-full bg-primary-400 animate-bounce [animation-delay:0ms]" />
        <div className="w-2 h-2 rounded-full bg-primary-400 animate-bounce [animation-delay:150ms]" />
        <div className="w-2 h-2 rounded-full bg-primary-400 animate-bounce [animation-delay:300ms]" />
      </div>
      <p className="text-xs text-slate-400 mt-4">
        This usually takes 5–15 seconds
      </p>
    </div>
  );
}
