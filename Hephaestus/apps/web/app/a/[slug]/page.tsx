import { redirect } from "next/navigation";

/** /a/<app> opens the app's first page; the page component works out which one that is. */
export default async function AppHome({ params }: { params: Promise<{ slug: string }> }) {
  const { slug } = await params;
  redirect(`/a/${slug}/_`);
}
