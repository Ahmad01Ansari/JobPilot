import type { Metadata } from "next";
import { Bricolage_Grotesque, IBM_Plex_Sans, JetBrains_Mono } from "next/font/google";
import "./globals.css";

const displayFont = Bricolage_Grotesque({
  subsets: ["latin"],
  weight: ["600", "700", "800"],
  variable: "--font-display",
  display: "swap",
});

const sansFont = IBM_Plex_Sans({
  subsets: ["latin"],
  weight: ["400", "500", "600", "700"],
  variable: "--font-sans",
  display: "swap",
});

const monoFont = JetBrains_Mono({
  subsets: ["latin"],
  weight: ["400", "500", "600", "700"],
  variable: "--font-mono",
  display: "swap",
});

export const metadata: Metadata = {
  metadataBase: new URL("https://jobpilot.fayvionai.com"),
  title: "JobPilot by Fayvion AI — Autonomous Career Navigation & Multi-Platform Application Cockpit",
  description:
    "A Fayvion AI product. Discover opportunities, qualify the right roles, automate repetitive applications, and manage your entire career pipeline from one intelligent, local-first desktop cockpit.",
  authors: [{ name: "Fayvion AI", url: "https://fayvionai.com" }],
  creator: "Fayvion AI",
  keywords: [
    "JobPilot",
    "Fayvion AI",
    "fayvionai.com",
    "job search automation",
    "desktop career cockpit",
    "universal ATS applier",
    "LinkedIn automation",
    "local-first job agent",
  ],
  openGraph: {
    title: "JobPilot by Fayvion AI — Autonomous Career Navigation & Multi-Platform Application Cockpit",
    description:
      "A Fayvion AI product. Discover opportunities, qualify the right roles, automate repetitive applications, and manage your entire career pipeline from one intelligent, local-first desktop cockpit.",
    url: "https://jobpilot.fayvionai.com",
    siteName: "JobPilot by Fayvion AI",
    images: [
      {
        url: "/brand/jobpilot_badge.png",
        width: 1200,
        height: 630,
        alt: "JobPilot Autonomous Career Cockpit",
      },
    ],
    locale: "en_US",
    type: "website",
  },
  twitter: {
    card: "summary_large_image",
    title: "JobPilot — Autonomous Career Navigation & Multi-Platform Application Cockpit",
    description:
      "Discover opportunities, qualify the right roles, automate repetitive applications, and manage your entire career pipeline from one intelligent, local-first desktop cockpit.",
    images: ["/brand/jobpilot_badge.png"],
  },
  icons: {
    icon: "/brand/jobpilot-symbol-dark.svg",
    shortcut: "/brand/jobpilot-symbol-dark.svg",
    apple: "/brand/jobpilot-symbol-dark.svg",
  },
};

export default function RootLayout({
  children,
}: Readonly<{
  children: React.ReactNode;
}>) {
  return (
    <html
      lang="en"
      className={`dark scroll-smooth ${displayFont.variable} ${sansFont.variable} ${monoFont.variable}`}
    >
      <head>
        <link rel="icon" href="/brand/jobpilot-symbol-dark.svg" type="image/svg+xml" />
      </head>
      <body className="min-h-screen bg-obsidian text-slate-100 antialiased selection:bg-orange-safety selection:text-white">
        {children}
      </body>
    </html>
  );
}

