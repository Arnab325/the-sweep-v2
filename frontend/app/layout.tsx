import type { Metadata } from "next";
import "./globals.css";

export const metadata: Metadata = {
  title: "The Sweep — Clear data. Confident decisions.",
  description: "A thoughtful workspace for cleaning, understanding, and preparing your CSV data.",
};

export default function RootLayout({ children }: Readonly<{ children: React.ReactNode }>) {
  return <html lang="en"><body>{children}</body></html>;
}
