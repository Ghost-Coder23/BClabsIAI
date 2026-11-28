import type { Metadata } from "next";
import "./globals.css";

export const metadata: Metadata = {
  title: "BC Labs AI | Command Centre",
  description: "The operating platform for BC Labs.",
};

export default function RootLayout({ children }: Readonly<{ children: React.ReactNode }>) {
  return <html lang="en"><body>{children}</body></html>;
}
