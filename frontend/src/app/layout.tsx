import type { Metadata } from "next";
import { Geist, Geist_Mono, Luckiest_Guy, Special_Elite } from "next/font/google";
import { AnimeBackdrop } from "@/components/anime-backdrop";
import { SiteFooter } from "@/components/site-footer";
import { SiteHeader } from "@/components/site-header";
import "./globals.css";

// Chunky manga-style title lettering.
const luckiest = Luckiest_Guy({
  variable: "--font-luckiest",
  subsets: ["latin"],
  weight: "400",
});

// Worn typewriter face for labels, badges, buttons and navigation (logbook / wanted poster).
const elite = Special_Elite({
  variable: "--font-elite",
  subsets: ["latin"],
  weight: "400",
});

const geistSans = Geist({
  variable: "--font-geist-sans",
  subsets: ["latin"],
});

const geistMono = Geist_Mono({
  variable: "--font-geist-mono",
  subsets: ["latin"],
});

export const metadata: Metadata = {
  title: "S.E.E.N. · Summarising Everything Everyone Neglected",
  description:
    "Upload a WhatsApp export to discover the personalities behind the messages, then see your group recast as a fictional universe.",
};

export default function RootLayout({ children }: LayoutProps<"/">) {
  return (
    <html
      lang="en"
      className={`${luckiest.variable} ${elite.variable} ${geistSans.variable} ${geistMono.variable} h-full antialiased`}
    >
      <body className="relative isolate flex min-h-full flex-col">
        <AnimeBackdrop />
        <a
          href="#main"
          className="sr-only focus:not-sr-only focus:absolute focus:left-4 focus:top-4 focus:z-50 focus:bg-paper-raised focus:px-3 focus:py-2"
        >
          Skip to content
        </a>
        <SiteHeader />
        <main id="main" className="flex-1">
          {children}
        </main>
        <SiteFooter />
      </body>
    </html>
  );
}
