import type { Metadata } from "next";
import "./globals.css";

export const metadata: Metadata = {
  title: "Music Genre Classifier",
  description:
    "Upload audio files and get accurate genre classifications powered by ML",
};

export default function RootLayout({
  children,
}: {
  children: React.ReactNode;
}) {
  return (
    <html lang="en">
      <body className="antialiased">{children}</body>
    </html>
  );
}
