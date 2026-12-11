import type { Metadata } from "next";

/** OWASP: the reset page must not leak its token to other sites (Referrer-Policy) or appear in search results. */
export const metadata: Metadata = {
  title: "Choose a new password",
  referrer: "no-referrer",
  robots: { index: false, follow: false },
};

export default function ResetPasswordLayout({ children }: { children: React.ReactNode }) {
  return children;
}
