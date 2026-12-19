import type { Metadata } from "next";
import { notFound } from "next/navigation";
import { DocsShell } from "@/components/docs/DocsShell";
import { DOC_PAGES, getDocPage } from "@/lib/docs";

export function generateStaticParams() {
  return DOC_PAGES.filter((p) => p.slug !== "quick-start").map((page) => ({
    slug: page.slug,
  }));
}

export async function generateMetadata({
  params,
}: {
  params: Promise<{ slug: string }>;
}): Promise<Metadata> {
  const { slug } = await params;
  const page = getDocPage(slug);
  if (!page) {
    return { title: "Docs — JobPilot by Fayvion AI" };
  }
  return {
    title: `${page.title} — JobPilot Docs`,
    description: page.description,
  };
}

export default async function DocDetailPage({
  params,
}: {
  params: Promise<{ slug: string }>;
}) {
  const { slug } = await params;
  const page = getDocPage(slug);
  if (!page) {
    notFound();
  }
  return <DocsShell page={page} />;
}
