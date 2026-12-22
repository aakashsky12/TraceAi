import type { Metadata } from "next";
import "./globals.css";
export const metadata: Metadata = { title: "TraceAI | Incident intelligence", description: "Developer workspace for software incident investigation" };
export default function RootLayout({ children }: Readonly<{children: React.ReactNode}>) {
  return <html lang="en"><body>{children}</body></html>;
}
