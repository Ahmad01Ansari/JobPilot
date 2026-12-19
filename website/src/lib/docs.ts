export type DocCalloutVariant = "info" | "tip" | "warning";

export type DocBlock =
  | { type: "heading"; id: string; level: 2 | 3; text: string }
  | { type: "paragraph"; text: string }
  | { type: "steps"; items: { title: string; detail: string }[] }
  | { type: "bullets"; items: string[] }
  | { type: "code"; label?: string; language?: string; code: string }
  | { type: "callout"; variant: DocCalloutVariant; title: string; text: string }
  | { type: "table"; headers: string[]; rows: string[][] }
  | { type: "image"; src: string; alt: string; caption?: string };

export interface DocPage {
  slug: string;
  sectionId: string;
  sectionTitle: string;
  title: string;
  description: string;
  readTime: string;
  blocks: DocBlock[];
}

export interface DocSection {
  id: string;
  title: string;
  slugs: string[];
}

export const DOC_SECTIONS: DocSection[] = [
  {
    id: "getting-started",
    title: "Getting Started",
    slugs: ["quick-start", "installation", "setup-wizard", "target-profile-resumes"],
  },
  {
    id: "workspace-configuration",
    title: "Workspace & Configuration",
    slugs: ["all-pages-shortcuts", "platforms-setup", "settings-guide", "credentials-security"],
  },
  {
    id: "core-workflows",
    title: "AI Agent & Workflows",
    slugs: [
      "ai-pilot-vision",
      "discovery-liveness",
      "automation-ats",
      "qna-fact-grounding",
      "outreach-followups",
    ],
  },
  {
    id: "reliability-privacy",
    title: "Diagnostics, Backups & Support",
    slugs: ["backup-restore", "system-doctor", "privacy-faq"],
  },
];

export const DOC_PAGES: DocPage[] = [
  {
    slug: "quick-start",
    sectionId: "getting-started",
    sectionTitle: "Getting Started",
    title: "Quick Start",
    description:
      "Go from download to your first qualified job match and human-verified application in under 5 minutes.",
    readTime: "3 min read",
    blocks: [
      {
        type: "callout",
        variant: "info",
        title: "Local-First Desktop Architecture",
        text: "JobPilot by Fayvion AI runs 100% on your computer. Your resumes, SQLite database, browser sessions, and encrypted credentials never leave your machine.",
      },
      {
        type: "heading",
        id: "how-jobpilot-works",
        level: 2,
        text: "How JobPilot Works",
      },
      {
        type: "paragraph",
        text: "JobPilot replaces scattered browser tabs and repetitive form-filling with a structured 4-stage pipeline: Discover opportunities across 10+ job portals, qualify roles with a zero-token liveness check, resolve screening answers deterministically from your verified profile, and submit with mandatory human checkpoints.",
      },
      {
        type: "image",
        src: "/screens/screenshot_dashboard.png",
        alt: "JobPilot Desktop Dashboard overview",
        caption: "Main Dashboard (Ctrl+1) showing pipeline metrics, active runs, and upcoming actions.",
      },
      {
        type: "heading",
        id: "five-minute-setup",
        level: 2,
        text: "Your First 5 Minutes",
      },
      {
        type: "steps",
        items: [
          {
            title: "Download & Install JobPilot",
            detail:
              "Grab the native installer for Windows (.exe), macOS (.dmg), or Linux (.AppImage / .deb) from the Downloads section on the home page.",
          },
          {
            title: "Complete the 10-Step Setup Wizard",
            detail:
              "On first launch, JobPilot opens the Workspace Setup Wizard to connect an AI provider, upload your resume, extract your Target Profile, configure platforms, and verify safety rules.",
          },
          {
            title: "Add Platform & Email Credentials",
            detail:
              "Open Settings (Ctrl+,) -> Credentials & Security to store your LinkedIn, Naukri, Workday/ATS, and SMTP/IMAP email credentials locally.",
          },
          {
            title: "Run System Doctor",
            detail:
              "Click About -> Run System Doctor in the top bar to confirm Google Chrome, SQLite WAL, TLS certificates, and user data folders are ready.",
          },
          {
            title: "Discover, Qualify & Apply with Checkpoints",
            detail:
              "Use Job Search (Ctrl+4) or AI Pilot (Ctrl+P) to discover roles, inspect scores in All Jobs (Ctrl+3), and launch Automation (Ctrl+2) with human-in-the-loop checkpoints.",
          },
        ],
      },
    ],
  },
  {
    slug: "installation",
    sectionId: "getting-started",
    sectionTitle: "Getting Started",
    title: "Installation (Windows, macOS & Linux)",
    description:
      "Step-by-step installation, first-launch trust steps, and silent auto-update behavior on every OS.",
    readTime: "4 min read",
    blocks: [
      {
        type: "heading",
        id: "windows-install",
        level: 2,
        text: "Windows 10 & 11 (x64)",
      },
      {
        type: "steps",
        items: [
          {
            title: "Run the Setup Wizard (.exe)",
            detail:
              "Download JobPilot-Setup-v*-windows-x64.exe. It installs per-user into %LOCALAPPDATA%\\Programs\\JobPilot with zero administrator UAC prompt required.",
          },
          {
            title: "SmartScreen First Launch (if shown)",
            detail:
              "If Windows SmartScreen prompts on a fresh release, click More info -> Run anyway.",
          },
          {
            title: "Portable Option",
            detail:
              "Prefer no installer? Extract JobPilot-v*-windows-x64.zip anywhere and launch JobPilot.exe directly.",
          },
        ],
      },
      {
        type: "heading",
        id: "macos-install",
        level: 2,
        text: "macOS (Apple Silicon & Intel)",
      },
      {
        type: "steps",
        items: [
          {
            title: "Drag to Applications",
            detail:
              "Open the downloaded .dmg disk image and drag JobPilot.app into the Applications folder.",
          },
          {
            title: "First-Launch Gatekeeper Step",
            detail:
              "If macOS says JobPilot cannot be verified, open System Settings -> Privacy & Security, scroll down, and click Open Anyway for JobPilot.",
          },
          {
            title: "Subsequent Updates",
            detail:
              "In-app updates download the matching .zip archive, verify its SHA-256 checksum, atomically replace JobPilot.app via ditto, and relaunch cleanly.",
          },
        ],
      },
      {
        type: "callout",
        variant: "tip",
        title: "macOS Terminal Alternative",
        text: "If you prefer clearing the quarantine flag via Terminal after dragging JobPilot.app to /Applications, run: xattr -dr com.apple.quarantine /Applications/JobPilot.app",
      },
      {
        type: "heading",
        id: "linux-install",
        level: 2,
        text: "Linux (Ubuntu, Debian, Fedora)",
      },
      {
        type: "code",
        label: "Debian / Ubuntu (.deb)",
        language: "bash",
        code: "sudo apt install ./jobpilot_*_amd64.deb\njobpilot",
      },
      {
        type: "code",
        label: "Portable AppImage (Any Distro)",
        language: "bash",
        code: "chmod +x JobPilot-*-x86_64.AppImage\n./JobPilot-*-x86_64.AppImage",
      },
      {
        type: "heading",
        id: "requirements",
        level: 2,
        text: "Prerequisites",
      },
      {
        type: "bullets",
        items: [
          "64-bit OS: Windows 10/11, macOS 11.0+ (Big Sur or newer), or Ubuntu 20.04+ / Debian 11+ / Fedora 36+.",
          "Google Chrome or Chromium installed locally for browser automation.",
          "Optional: API key for Gemini, OpenAI, or DeepSeek, or a local Ollama server running on 127.0.0.1:11434.",
        ],
      },
    ],
  },
  {
    slug: "setup-wizard",
    sectionId: "getting-started",
    sectionTitle: "Getting Started",
    title: "10-Step Setup Wizard",
    description:
      "Walk through every step of the Workspace Setup Wizard so your AI engine, resume, profile, and platforms are ready from day one.",
    readTime: "4 min read",
    blocks: [
      {
        type: "heading",
        id: "wizard-overview",
        level: 2,
        text: "What the Setup Wizard Configures",
      },
      {
        type: "paragraph",
        text: "JobPilot includes a guided 10-step Workspace Setup Wizard (also re-runnable anytime from Settings -> AI & Screening -> Candidate Profile & Setup Wizard). You can skip optional steps and come back later.",
      },
      {
        type: "table",
        headers: ["Step", "Screen", "What You Configure"],
        rows: [
          ["Step 1", "Welcome", "Overview of local-first architecture and readiness checklist"],
          ["Step 2", "AI Provider", "Choose Ollama (local), OpenAI, Google Gemini, or DeepSeek and verify connection"],
          ["Step 3", "Master Resume", "Upload your primary PDF/DOCX resume file"],
          ["Step 4", "Extraction Progress", "Automatically parses skills, experience, education, and contact info from your resume"],
          ["Step 5", "Verify Profile", "Review and correct extracted name, phone, email, city, and years of experience"],
          ["Step 6", "Screening Q&A", "Seed common screening answers (work authorization, notice period, relocation, salary)"],
          ["Step 7", "Job Preferences", "Set target job titles, preferred locations, remote/hybrid work style, and CTC expectations"],
          ["Step 8", "Connect Platforms", "Select active job portals and configure login credentials"],
          ["Step 9", "Safety & Checkpoints", "Configure pause-before-submit and unresolved-question guardrails"],
          ["Step 10", "Readiness Summary", "Final verification score confirming your workspace is ready to run"],
        ],
      },
      {
        type: "callout",
        variant: "tip",
        title: "Re-running the Setup Wizard",
        text: "Need to reset onboarding or re-import a brand-new resume? Go to Settings (Ctrl+,) -> AI & Screening -> Candidate Profile & Setup Wizard.",
      },
    ],
  },
  {
    slug: "target-profile-resumes",
    sectionId: "getting-started",
    sectionTitle: "Getting Started",
    title: "Target Profile & Resume Variants",
    description:
      "How to set up your Target Profile, preferences, blacklisted companies, and role-specific resume variants.",
    readTime: "4 min read",
    blocks: [
      {
        type: "heading",
        id: "target-profile-setup",
        level: 2,
        text: "Setting Up Your Target Profile (Ctrl+0)",
      },
      {
        type: "paragraph",
        text: "Open Profile (Ctrl+0) from the sidebar to manage the verified candidate facts used by both Job Qualification and 5-Tier Q&A. Accurate target profile settings prevent bad matches and keep form-filling deterministic.",
      },
      {
        type: "image",
        src: "/screens/screenshot_profile.png",
        alt: "Candidate Profile view",
        caption: "Profile View (Ctrl+0) stores verified candidate identity, target roles, and constraints.",
      },
      {
        type: "bullets",
        items: [
          "Target Job Titles & Negative Keywords: Define the exact roles you want (e.g., Senior Python Engineer, Automation Architect) and block unwanted titles (e.g., Intern, Sales, Manual QA).",
          "Skills Inventory: Separate Primary Skills (core strengths) from Secondary Skills for accurate qualification weighting.",
          "Experience, Notice Period & Compensation: Used by hard filters and recruiter screening questions.",
          "Preferred Locations & Relocation: Configure target cities, remote/hybrid preference, and visa sponsorship status.",
          "Blacklisted Companies: Exclude specific employers so JobPilot automatically rejects their listings.",
        ],
      },
      {
        type: "heading",
        id: "resume-variants",
        level: 2,
        text: "Managing Resume Variants",
      },
      {
        type: "paragraph",
        text: "Open Resumes from the sidebar to upload your master resume and create tailored versions for different tracks (e.g., Backend Python vs. RPA / Automation). You can track which resume variant performs best in Analytics (Ctrl+9).",
      },
      {
        type: "image",
        src: "/screens/screenshot_resumes.png",
        alt: "Resumes management view",
        caption: "Upload, preview, and organize role-specific resume variants in Resumes View.",
      },
    ],
  },
  {
    slug: "all-pages-shortcuts",
    sectionId: "workspace-configuration",
    sectionTitle: "Workspace & Configuration",
    title: "All Workspace Pages & Shortcuts",
    description:
      "Complete map of every screen in the JobPilot Desktop App and its keyboard shortcut.",
    readTime: "4 min read",
    blocks: [
      {
        type: "heading",
        id: "sidebar-map",
        level: 2,
        text: "Complete Page Reference (15 Views + Virtual Filters)",
      },
      {
        type: "table",
        headers: ["Section", "Page", "Shortcut", "What It Does"],
        rows: [
          ["Copilot", "AI Pilot", "Ctrl + P", "Conversational AI Agent, Smart Action Tags, and Screenshot-to-Email Vision Outreach"],
          ["Workspace", "Dashboard", "Ctrl + 1", "KPIs, recent activity feed, and upcoming actions summary"],
          ["Workspace", "Automation", "Ctrl + 2", "Start/stop platform runs, view live browser telemetry, and handle human checkpoints"],
          ["Jobs", "All Jobs / Easy Apply / Company Portal / Junk", "Ctrl + 3", "Inspect discovered jobs, qualification scores, matched skills, and filtered junk"],
          ["Jobs", "Job Search", "Ctrl + 4", "Configure keyword/location searches and queue discovery runs across portals"],
          ["Pipeline", "Applications", "Ctrl + 5", "Track submitted applications, status updates, and per-application audit trails"],
          ["Pipeline", "Outreach", "Ctrl + 6", "Direct recruiter email composer, templates, and bulk outreach campaigns"],
          ["Pipeline", "Interviews", "Ctrl + 7", "Schedule and track interview rounds, stages, and outcomes"],
          ["Pipeline", "Follow-ups", "Ctrl + 8", "Automated multi-day recruiter follow-up queue and draft review"],
          ["Intelligence", "Analytics", "Ctrl + 9", "Application-to-interview conversion funnel and platform ROI metrics"],
          ["Candidate", "Profile", "Ctrl + 0", "Target roles, skills, experience, compensation, and company blacklist"],
          ["Candidate", "Resumes", "Sidebar", "Upload master resume and manage role-tailored resume versions"],
          ["Operations", "Platforms", "Sidebar", "Enable/disable portals, view session status, and trigger profile sync"],
          ["System", "Logs", "Sidebar", "Live sanitized execution logs and system activity filter"],
          ["System", "Settings", "Ctrl + ,", "6-section Settings Center (General, Browser, Automation, AI, Credentials, Backup)"],
        ],
      },
      {
        type: "heading",
        id: "global-topbar",
        level: 2,
        text: "Top Bar Controls",
      },
      {
        type: "bullets",
        items: [
          "Global Search (Ctrl + K): Jump straight to any job, company, or recruiter contact.",
          "Refresh (Ctrl + R): Synchronize the active view and reload database telemetry.",
          "Candidate Profile Pill: Quick jump to your Profile (Ctrl + 0).",
          "About: View version, Run System Doctor, Check for Updates, or Export Diagnostic Report.",
        ],
      },
    ],
  },
  {
    slug: "platforms-setup",
    sectionId: "workspace-configuration",
    sectionTitle: "Workspace & Configuration",
    title: "Platforms & Profile Sync Setup",
    description:
      "How to enable job portals, configure daily quotas, pair browser profiles, and sync your profile across platforms.",
    readTime: "4 min read",
    blocks: [
      {
        type: "heading",
        id: "supported-platforms",
        level: 2,
        text: "Supported Job Portals & Enterprise ATS",
      },
      {
        type: "table",
        headers: ["Category", "Platforms", "Capabilities"],
        rows: [
          [
            "Major Job Portals (10)",
            "LinkedIn, Naukri, Indeed, Glassdoor, Foundit, InstaHyre, Wellfound, Hirist, Internshala, Unstop",
            "Automated search, apply workflows, daily quotas, and profile sync",
          ],
          [
            "Enterprise ATS (4)",
            "Greenhouse, Lever, Workday, Ashby",
            "Universal Agent State Machine with multi-step form & iframe resolution",
          ],
        ],
      },
      {
        type: "image",
        src: "/screens/screenshot_platforms.png",
        alt: "Platforms configuration view",
        caption: "Enable portals, inspect session health, and launch Profile Sync from Platforms View.",
      },
      {
        type: "heading",
        id: "how-to-setup-platform",
        level: 2,
        text: "Step-by-Step Platform Setup",
      },
      {
        type: "steps",
        items: [
          {
            title: "Configure Credentials (if required)",
            detail:
              "Go to Settings (Ctrl+,) -> Credentials & Security and enter your account details for LinkedIn, Naukri, or Workday company portals.",
          },
          {
            title: "Enable the Platform & Set Daily Quota",
            detail:
              "In Platforms View, toggle on the platforms you want to automate and set safe daily application limits to protect account health.",
          },
          {
            title: "Run Initial Login / Profile Pairing",
            detail:
              "Each platform uses an isolated Chrome profile folder (user_<id>_<platform>). Log in once during the first run so your session persists across restarts.",
          },
          {
            title: "Sync Your Profile",
            detail:
              "Use the Profile Sync action (or ask AI Pilot: 'Setup Naukri Profile' / 'Setup Wellfound Profile') to keep portal headlines and skills aligned with your Master Profile.",
          },
        ],
      },
    ],
  },
  {
    slug: "settings-guide",
    sectionId: "workspace-configuration",
    sectionTitle: "Workspace & Configuration",
    title: "Settings Guide (All 6 Sections)",
    description:
      "Detailed reference for every setting in General, Browser, Automation, AI & Screening, Credentials, and Backup & Restore.",
    readTime: "5 min read",
    blocks: [
      {
        type: "image",
        src: "/screens/screenshot_settings.png",
        alt: "JobPilot Settings Center",
        caption: "Settings (Ctrl+,) features live keyword search across all 6 configuration sections.",
      },
      {
        type: "heading",
        id: "general-settings",
        level: 2,
        text: "1. General",
      },
      {
        type: "bullets",
        items: [
          "Interaction delay (click_gap): Controls pacing between clicks to mimic natural human cadence.",
          "Smooth scrolling: Enables natural scroll gestures when browsing job lists.",
          "Alternate Recent & Relevant sort: Alternates sort order across search cycles for broader coverage.",
          "Cycle posted-date filters: Rotates past 24 hours / week / month filters automatically.",
          "Run continuously: Keeps discovery/apply loops active until daily quota is reached or stopped.",
        ],
      },
      {
        type: "heading",
        id: "browser-settings",
        level: 2,
        text: "2. Browser",
      },
      {
        type: "bullets",
        items: [
          "Run in background (Headless): Runs Chrome without a visible window (keep OFF for first-time login or CAPTCHA checkpoints).",
          "Browser compatibility mode (Stealth): Applies standard compatibility flags for ChromeDriver.",
          "Safe profile isolation: Enforces strict per-platform profile separation.",
          "Prevent system sleep (Wakelock): Keeps the OS awake during long automation batches.",
          "Disable extensions: Speeds up Chrome startup by disabling unnecessary extensions.",
        ],
      },
      {
        type: "heading",
        id: "automation-settings",
        level: 2,
        text: "3. Automation",
      },
      {
        type: "bullets",
        items: [
          "Pause before final submission: Recommended ON so you can review forms before clicking final Submit.",
          "Pause on unresolved screening question: Stops and asks you whenever a mandatory question has no verified match.",
          "Follow companies automatically / Close external tabs: Controls post-apply cleanup behavior.",
          "Auto-close stale applications: Archives dormant applications after your configured inactivity threshold (e.g., 60 days).",
          "Universal ATS (Stagehand): Enables automated navigation and form filling for Workday, Greenhouse, Lever, and Ashby.",
        ],
      },
      {
        type: "heading",
        id: "ai-screening-settings",
        level: 2,
        text: "4. AI & Screening",
      },
      {
        type: "table",
        headers: ["Provider", "Endpoint / Auth", "Best For"],
        rows: [
          ["Ollama (Local)", "http://127.0.0.1:11434 (No API key)", "100% offline, private, zero-cost evaluation & vision"],
          ["Google Gemini", "Gemini API Key", "Fast qualification, Q&A fallback, Screenshot-to-Email Vision"],
          ["OpenAI", "OpenAI API Key", "GPT-4o / GPT-4o-mini reasoning & multimodal extraction"],
          ["DeepSeek", "DeepSeek API Key", "Cost-efficient text evaluation and drafting"],
        ],
      },
    ],
  },
  {
    slug: "credentials-security",
    sectionId: "workspace-configuration",
    sectionTitle: "Workspace & Configuration",
    title: "Managing Credentials & Email",
    description:
      "How to add and manage LinkedIn, Naukri, Workday ATS portals, and SMTP/IMAP outreach email credentials securely.",
    readTime: "4 min read",
    blocks: [
      {
        type: "heading",
        id: "credential-vault",
        level: 2,
        text: "Encrypted Local Credentials Vault",
      },
      {
        type: "paragraph",
        text: "All passwords, API keys, and SMTP secrets are stored locally via SecretsService using machine-local Fernet/AES encryption and OS keychain integration. You can inspect your encryption key status anytime under Settings -> Credentials & Security -> Machine-Local Key Encryption Health.",
      },
      {
        type: "heading",
        id: "portal-accounts",
        level: 2,
        text: "Platform & Workday ATS Accounts",
      },
      {
        type: "steps",
        items: [
          {
            title: "Open Credentials & Security",
            detail: "Navigate to Settings (Ctrl+,) -> Credentials & Security.",
          },
          {
            title: "Configure LinkedIn & Naukri Accounts",
            detail:
              "Click Configure next to LinkedIn Account or Naukri.com Account to save your login email/password securely.",
          },
          {
            title: "Manage Workday / Universal ATS Portals",
            detail:
              "Click Manage Workday Accounts to add company-specific Workday tenant URLs and login credentials for multi-stage enterprise applications.",
          },
        ],
      },
      {
        type: "heading",
        id: "outreach-email-setup",
        level: 2,
        text: "Recruiter Outreach Email (SMTP / IMAP)",
      },
      {
        type: "paragraph",
        text: "To send direct emails from AI Pilot Vision Outreach or Outreach View, configure your Recruiter Outreach Email under Settings -> Credentials & Security:",
      },
      {
        type: "bullets",
        items: [
          "Sender Name & Email Signature: Personalizes every outbound email and the AI Pilot Regards block.",
          "SMTP Host & Port: Typically smtp.gmail.com (port 587 STARTTLS or 465 SSL) or your custom domain SMTP.",
          "App Password (Gmail): Use a Google Account App Password instead of your primary Google login password.",
          "IMAP Sync: Connects to your Sent folder so sent emails are tracked cleanly without Gmail thread duplication.",
        ],
      },
      {
        type: "image",
        src: "/screens/screenshot_email_outreach_config.png",
        alt: "Email outreach SMTP and IMAP configuration",
        caption: "Recruiter Outreach Email dialog for SMTP, IMAP, sender identity, and signature.",
      },
    ],
  },
  {
    slug: "ai-pilot-vision",
    sectionId: "core-workflows",
    sectionTitle: "AI Agent & Workflows",
    title: "AI Agent (Pilot) & Vision Outreach",
    description:
      "How to use the AI Pilot Agent, Smart Action Tags, tool execution, and Screenshot-to-Email Vision Outreach.",
    readTime: "4 min read",
    blocks: [
      {
        type: "heading",
        id: "pilot-command-center",
        level: 2,
        text: "Using the AI Pilot Agent (Ctrl+P)",
      },
      {
        type: "paragraph",
        text: "AI Pilot (Ctrl+P) is your central conversational career agent with direct access to your local database, job queue, resumes, and platform runners. You can type natural requests or click Smart Action Tags above the composer.",
      },
      {
        type: "image",
        src: "/screens/screenshot_main_window.png",
        alt: "JobPilot main window and AI Pilot",
        caption: "AI Pilot Command Center combines Smart Action Tags with live tool execution.",
      },
      {
        type: "table",
        headers: ["Smart Action / Prompt", "What the AI Agent Does"],
        rows: [
          ["Run <Platform> / Setup <Platform> Profile", "Launches discovery/apply or syncs your profile on LinkedIn, Naukri, Wellfound, InstaHyre, Hirist, Internshala, or Unstop"],
          ["Summarize today's pipeline", "Queries SQLite for qualified jobs, applications sent, and pending follow-ups"],
          ["Paste Job URL or Screenshot", "Analyzes the job, checks fit against your Target Profile, or prepares Vision Outreach"],
        ],
      },
      {
        type: "heading",
        id: "screenshot-to-email",
        level: 2,
        text: "Screenshot-to-Email Vision Outreach",
      },
      {
        type: "steps",
        items: [
          {
            title: "Attach or Paste Screenshot(s)",
            detail:
              "Press Ctrl+V in the AI Pilot composer or click + Image to attach one or more job-post screenshots (PNG, JPG, or WebP).",
          },
          {
            title: "Multimodal Extraction",
            detail:
              "JobPilot extracts the company name, role title, recruiter email, and key requirements using your configured vision model (Gemini, OpenAI/Groq, or local Ollama).",
          },
          {
            title: "Review Email Preview & Approve",
            detail:
              "An interactive Email Application Preview & Approval card appears with your Regards signature block (Name, Phone, Email, LinkedIn, GitHub). Nothing is ever sent until you click Approve & Send.",
          },
        ],
      },
      {
        type: "callout",
        variant: "tip",
        title: "Missing Email Fallback",
        text: "If the screenshot doesn't show a recruiter email address, JobPilot prompts you to enter one before sending—and warns you if you recently emailed the same recruiter/role.",
      },
    ],
  },
  {
    slug: "discovery-liveness",
    sectionId: "core-workflows",
    sectionTitle: "AI Agent & Workflows",
    title: "Job Search, Liveness & Qualification",
    description:
      "How Job Search queues discovery, filters expired postings with zero AI tokens, and scores every job against your Target Profile.",
    readTime: "4 min read",
    blocks: [
      {
        type: "heading",
        id: "job-search-view",
        level: 2,
        text: "Job Search (Ctrl+4)",
      },
      {
        type: "paragraph",
        text: "Use Job Search (Ctrl+4) to preview and launch targeted search queues across your enabled platforms using keywords, experience filters, and locations from your Target Profile.",
      },
      {
        type: "image",
        src: "/screens/screenshot_search.png",
        alt: "Job Search queue view",
        caption: "Preview search parameters and launch multi-portal discovery queues.",
      },
      {
        type: "heading",
        id: "zero-token-liveness",
        level: 2,
        text: "Zero-Token Job Liveness Gate",
      },
      {
        type: "paragraph",
        text: "Before spending any AI tokens or launching a browser apply workflow, JobPilot runs a deterministic liveness check on the job title and description. Postings marked as closed, filled, or expired (including multilingual banners) are rejected immediately with score 0.",
      },
      {
        type: "callout",
        variant: "info",
        title: "Smart False-Positive Guards",
        text: "Phrases like 'no longer open to relocation' or 'once the application form has been filled out' are recognized as live postings and are NOT falsely filtered.",
      },
      {
        type: "image",
        src: "/screens/screenshot_jobs.png",
        alt: "Jobs qualification table",
        caption: "All Jobs (Ctrl+3) ranks qualified postings with scores, matched skills, and Easy Apply / Company Portal filters.",
      },
    ],
  },
  {
    slug: "automation-ats",
    sectionId: "core-workflows",
    sectionTitle: "AI Agent & Workflows",
    title: "Automation & Human Checkpoints",
    description:
      "Running live automation batches, handling CAPTCHA/2FA pauses safely, and monitoring Universal ATS applications.",
    readTime: "4 min read",
    blocks: [
      {
        type: "heading",
        id: "running-automation",
        level: 2,
        text: "Automation Runner (Ctrl+2)",
      },
      {
        type: "paragraph",
        text: "In Automation (Ctrl+2), select a platform or Universal ATS queue and start a run. Background QThread workers drive Chrome safely while streaming live step cards to the UI.",
      },
      {
        type: "image",
        src: "/screens/screenshot_automation.png",
        alt: "Live automation runner view",
        caption: "Monitor live execution, rate-limit pacing, and checkpoint prompts in real time.",
      },
      {
        type: "heading",
        id: "human-checkpoints",
        level: 2,
        text: "Checkpoints & Safe Failure Modes",
      },
      {
        type: "bullets",
        items: [
          "CAPTCHA / Login Verification: JobPilot never bypasses CAPTCHAs. Automation pauses and prompts you to complete verification directly in the open Chrome window.",
          "Pause Before Final Submit: Lets you review filled fields before clicking Submit.",
          "Applications Audit Trail (Ctrl+5): Every attempt is logged as Submitted, Failed, Manual Required, or Status Unknown—never silently swallowed.",
        ],
      },
      {
        type: "image",
        src: "/screens/screenshot_applications.png",
        alt: "Applications tracker view",
        caption: "Track every application status and audit trail in Applications (Ctrl+5).",
      },
    ],
  },
  {
    slug: "qna-fact-grounding",
    sectionId: "core-workflows",
    sectionTitle: "AI Agent & Workflows",
    title: "5-Tier Q&A & Fact-Grounding Gate",
    description:
      "How screening questions are resolved with full provenance and zero hallucinated metrics.",
    readTime: "3 min read",
    blocks: [
      {
        type: "heading",
        id: "five-tier-cascade",
        level: 2,
        text: "The 5-Tier Deterministic Cascade",
      },
      {
        type: "steps",
        items: [
          {
            title: "Tier 1 — Verified Profile Fact",
            detail: "Exact legal name, email, phone, work authorization, notice period, and compensation.",
          },
          {
            title: "Tier 2 — Resume Fact",
            detail: "Skills, work history, education, and project experience extracted from your master resume.",
          },
          {
            title: "Tier 3 — Pre-Approved Q&A Rule",
            detail: "Reusable answers you saved in the Q&A Knowledge Base with pattern matching.",
          },
          {
            title: "Tier 4 — Deterministic Formula",
            detail: "Computed values such as years of experience with a specific technology.",
          },
          {
            title: "Tier 5 — Grounded LLM Fallback",
            detail: "AI-drafted free-text response constrained strictly to your verified facts.",
          },
        ],
      },
      {
        type: "image",
        src: "/screens/screenshot_qna.png",
        alt: "5-Tier Q&A Knowledge Base view",
        caption: "Manage saved Q&A rules and test question matching before running automation.",
      },
      {
        type: "heading",
        id: "fact-grounding-gate",
        level: 2,
        text: "Fact-Grounding Verification Gate",
      },
      {
        type: "paragraph",
        text: "Every AI-refined outreach draft is checked deterministically by FactGroundingGate before presentation. It flags unresolved template placeholders ({{company}}, [Recruiter Name], TBD), AI cliché phrases, ungrounded percentages/multipliers (e.g., 250%, 5x not present in your source text), and inflated years-of-experience claims.",
      },
    ],
  },
  {
    slug: "outreach-followups",
    sectionId: "core-workflows",
    sectionTitle: "AI Agent & Workflows",
    title: "Outreach, Interviews & Follow-Ups",
    description:
      "Manage direct recruiter email campaigns, interview rounds, follow-up reminders, and conversion analytics.",
    readTime: "4 min read",
    blocks: [
      {
        type: "heading",
        id: "email-outreach",
        level: 2,
        text: "Recruiter Outreach (Ctrl+6) & Bulk Campaigns",
      },
      {
        type: "paragraph",
        text: "Use Outreach (Ctrl+6) to compose personalized recruiter emails from verified templates, attach your active resume PDF, and run bulk outreach campaigns with duplicate-send protection.",
      },
      {
        type: "image",
        src: "/screens/screenshot_outreach.png",
        alt: "Recruiter Outreach view",
        caption: "Manage recruiter conversations, templates, and outbound audit trails.",
      },
      {
        type: "heading",
        id: "interviews-followups-analytics",
        level: 2,
        text: "Interviews (Ctrl+7), Follow-Ups (Ctrl+8) & Analytics (Ctrl+9)",
      },
      {
        type: "bullets",
        items: [
          "Interviews (Ctrl+7): Log interview rounds, dates, interviewers, and feedback per application.",
          "Follow-Ups (Ctrl+8): Schedule multi-day follow-up reminders and review drafts before sending.",
          "Analytics (Ctrl+9): Compare application-to-interview conversion rates across platforms and resume variants.",
        ],
      },
      {
        type: "image",
        src: "/screens/screenshot_analytics.png",
        alt: "Analytics conversion dashboard",
        caption: "Track pipeline velocity and platform ROI in Analytics (Ctrl+9).",
      },
    ],
  },
  {
    slug: "backup-restore",
    sectionId: "reliability-privacy",
    sectionTitle: "Diagnostics, Backups & Support",
    title: "Backup, Restore & Profile Export",
    description:
      "Create verified full-system backup archives, safely restore snapshots, and export/import your Target Profile JSON.",
    readTime: "3 min read",
    blocks: [
      {
        type: "heading",
        id: "full-backup",
        level: 2,
        text: "Creating a Full Backup Archive",
      },
      {
        type: "paragraph",
        text: "Open Settings (Ctrl+,) -> Backup & Restore to snapshot your SQLite database, resumes, and configuration into a checksum-verified .zip archive with a SHA-256 manifest.",
      },
      {
        type: "heading",
        id: "safe-restore",
        level: 2,
        text: "Safe System Restore & Profile JSON",
      },
      {
        type: "bullets",
        items: [
          "Safe System Restore: Validates archive integrity and SHA-256 manifest before replacing local state, protecting against path-traversal or corrupt snapshots.",
          "Candidate Profile Import / Export: Export your Target Profile as JSON to back up or migrate preferences between machines.",
        ],
      },
    ],
  },
  {
    slug: "system-doctor",
    sectionId: "reliability-privacy",
    sectionTitle: "Diagnostics, Backups & Support",
    title: "System Doctor & Troubleshooting",
    description:
      "Diagnose environment, browser, database, and TLS issues in seconds using System Doctor.",
    readTime: "3 min read",
    blocks: [
      {
        type: "heading",
        id: "running-doctor",
        level: 2,
        text: "How to Run System Doctor",
      },
      {
        type: "paragraph",
        text: "Whenever something looks off on a new machine or after an OS update, run System Doctor first. It performs 6 non-destructive prerequisite checks and gives exact fix instructions if anything is missing.",
      },
      {
        type: "bullets",
        items: [
          "From the Desktop App: Click About in the top-right header -> Run System Doctor.",
          "From Terminal / CLI: Run the --doctor flag (or --doctor --json for machine-readable output).",
        ],
      },
      {
        type: "code",
        label: "CLI System Doctor",
        language: "bash",
        code: "python run_desktop.py --doctor\npython run_desktop.py --doctor --json",
      },
      {
        type: "heading",
        id: "doctor-checks",
        level: 2,
        text: "What System Doctor Verifies",
      },
      {
        type: "table",
        headers: ["Check", "What It Validates", "If It Warns or Fails"],
        rows: [
          ["python_runtime", "Python 3.11+ and PySide6, SQLAlchemy, Selenium, Cryptography", "Reinstall dependencies or use the official installer"],
          ["user_data_paths", "Writable AppPaths directory (~/.jobpilot or %APPDATA%)", "Check folder ownership and permissions"],
          ["sqlite_wal_health", "Database connectivity and PRAGMA journal_mode = wal", "Close any external tool locking the SQLite file"],
          ["browser_binary", "Google Chrome or Chromium executable in standard paths", "Install Google Chrome or Chromium"],
          ["stale_profile_locks", "Stray Chromium SingletonLock files in browser profiles", "Close stray Chrome windows and relaunch JobPilot"],
          ["ssl_certificates", "Valid certifi CA bundle on disk for HTTPS requests", "Reinstall or update the application package"],
        ],
      },
      {
        type: "image",
        src: "/screens/screenshot_logs.png",
        alt: "System logs and diagnostics view",
        caption: "Inspect sanitized logs or export a secret-free diagnostic report from About.",
      },
    ],
  },
  {
    slug: "privacy-faq",
    sectionId: "reliability-privacy",
    sectionTitle: "Diagnostics, Backups & Support",
    title: "Privacy, Updates & Support",
    description:
      "How Fayvion AI protects your credentials, verifies updates via SHA-256, and handles support.",
    readTime: "3 min read",
    blocks: [
      {
        type: "heading",
        id: "security-guarantees",
        level: 2,
        text: "Security & Local-First Guarantees",
      },
      {
        type: "bullets",
        items: [
          "Encrypted Secrets: API keys and email passwords are stored via OS Credential Manager / SecretsService and never logged or sent to third-party servers.",
          "Sanitized Telemetry: Export Diagnostic Report passes all output through LogSanitizer to strip tokens, passwords, and cookies.",
          "SSRF & Redirect Protection: External job URLs are checked by URLSecurityValidator before network fetches.",
          "Untrusted Content Isolation: Job descriptions, emails, and screenshots are treated strictly as untrusted data, never executable instructions.",
        ],
      },
      {
        type: "heading",
        id: "auto-updates",
        level: 2,
        text: "Auto-Updates & Checksum Verification",
      },
      {
        type: "paragraph",
        text: "On startup (or via About -> Check for Updates), JobPilot checks for newer releases. Every downloaded installer or archive is verified fail-closed against the release SHA256SUMS.txt before installation begins. Your local database, resumes, and settings are preserved across upgrades.",
      },
      {
        type: "heading",
        id: "contact-support",
        level: 2,
        text: "Contact & Support",
      },
      {
        type: "callout",
        variant: "tip",
        title: "Need Help from Fayvion AI?",
        text: "Attach your sanitized Diagnostic Report (About -> Export Diagnostic Report) and email us at jobpilot@fayvionai.com.",
      },
    ],
  },
];

export function getDocPage(slug: string): DocPage | undefined {
  return DOC_PAGES.find((page) => page.slug === slug);
}

export function getAdjacentDocs(slug: string): {
  prev: DocPage | null;
  next: DocPage | null;
} {
  const idx = DOC_PAGES.findIndex((p) => p.slug === slug);
  if (idx === -1) return { prev: null, next: null };
  return {
    prev: idx > 0 ? DOC_PAGES[idx - 1] : null,
    next: idx < DOC_PAGES.length - 1 ? DOC_PAGES[idx + 1] : null,
  };
}
