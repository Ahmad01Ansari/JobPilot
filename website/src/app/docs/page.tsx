import type { Metadata } from "next";
import { notFound } from "next/navigation";
import { DocsShell } from "@/components/docs/DocsShell";
import { getDocPage } from "@/lib/docs";

export const metadata: Metadata = {
  title: "Docs — JobPilot by Fayvion AI",
  description:
    "Quick Start, installation guides, AI Pilot & Vision Outreach, System Doctor, and troubleshooting for JobPilot by Fayvion AI.",
};

export default function DocsIndexPage() {
  const page = getDocPage("quick-start");
  if (!page) {
    notFound();
  }
  return <DocsShell page={page} />;
}
