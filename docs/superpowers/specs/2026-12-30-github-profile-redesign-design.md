# GitHub Profile README Redesign — Design Specification

**Date:** 2026-12-30  
**Target Repository:** `sushil930/sushil930` (`/home/suseal/Projects/sushil930`)  
**Scope:** Project (media transcoding, custom SVG editorial asset system, README rebuild with placeholder storyboard frames, automated GitHub stats generator & workflow)

---

## 1. Intent & Why

Replace the current widget-heavy, blue-badge profile template in `README.md` (and the removed `andromeda_ascii_16x9_animated.svg`) with an **Option A — Minimalist Gallery / Print Storyboard** profile anchored seamlessly to GitHub Dark Mode (`#0d1117`, matching `bg-color.png`).

The goal is to communicate frontend craft, design taste, and full-stack/AI engineering breadth in the first five seconds using editorial typography, atmospheric motion, structured project framing, and self-hosted telemetry rather than generic third-party badges and charts.

---

## 2. Goals, Non-Goals & Anti-Goals

### Goals
- **Seamless `#0d1117` integration:** Zero mismatched background boxes or jarring third-party themes.
- **Exact section flow:**
  1. Looping Hero Banner (`assets/banner.webp`)
  2. Editorial Masthead (Name, short intro, compact links)
  3. `01 / HIGHLIGHTED PROJECTS` — 5-project storyboard grid (`1` full-width lead frame + `2×2` grid below) with clean `16:10` drop-in screenshot slots
  4. `02 / STACK` — Categorized typographic index inside a hairline-bordered `#0d1117` SVG card
  5. `03 / GITHUB STATS` — Self-hosted `assets/stats.svg` updated automatically via GitHub Actions
- **Reliability:** Zero dependence on external stats/badge APIs that rate-limit or render broken `🖼️` icons.

### Non-Goals
- Building a separate web app or interactive portfolio site (covered by `Sushil.dev`).
- Retaining profile view counters, typing SVGs, GitHub Trophies, streak-flame widgets, or random developer quote boxes.
- Capturing final real screenshots of live projects in this phase (the user will supply project screenshots later; clean storyboard placeholder frames fill the slots cleanly in the interim).

### Anti-Goals
- **Broken external assets** or external `@import` fonts inside `<img>`-loaded SVGs (blocked by GitHub CSP/Camo).
- **Rainbow badge walls** (`shields.io` multi-color grids) or GitHub Markdown alternating table-row artifacts breaking the visual calm.
- **Bloated hero animation** (> 3.5 MB) that stalls or fails frame animation through GitHub's Camo image proxy.
- **Invented links or claims:** Only verified repository URLs and user-confirmed contact links may appear.

---

## 3. Technical & Platform Constraints

1. **GitHub Markdown Video Restriction:**  
   GitHub strips `<video>` tags in `README.md`, and `![alt](file.webm)` renders as a broken `<img>`. Silent autoplaying motion MUST be delivered as an **Animated WebP** (`assets/banner.webp` via `libwebp_anim`, `-loop 0`, audio stripped).
2. **Source Media (`banner.mp4`):**  
   `736×414` (16:9), `30 fps`, `10.61s`, `2.67 MB`, H.264 + AAC audio, with `SUNSOUL BY CHRONO` text near the bottom center edge. Must be cropped to a widescreen cinema strip (excluding the bottom watermark) and compressed to stay under ~3 MB for reliable Camo proxying.
3. **SVG Rendering inside `<img>` on GitHub:**  
   External CSS `@import` webfonts and `<script>` tags are stripped/ignored when SVGs render inside `<img>`. All SVG typography must use reliable cross-platform system font stacks (`Georgia, 'Times New Roman', serif` for display headlines; `-apple-system, BlinkMacSystemFont, 'Segoe UI', Helvetica, Arial, sans-serif` for UI sans; `ui-monospace, SFMono-Regular, Menlo, Consolas, monospace` for frame markers and telemetry).
4. **GitHub Light/Dark Mode Resilience:**  
   Because GitHub's `README.md` renders light-colored SVG text invisibly if a visitor uses GitHub Light Mode and the SVG has a transparent background, editorial SVG cards (`masthead.svg`, `stack.svg`, `stats.svg`, and placeholder frames) should paint explicit `#0d1117` surfaces with subtle `#21262d`/`#30363d` hairline borders (or transparent-friendly dark chapter headers using mid-tone `#8b949e` / subtle plate backgrounds).
5. **GitHub Markdown Table Styling:**  
   GitHub applies default `1px solid` cell borders and alternating even-row background shading (`tr:nth-child(2n)`) to HTML `<table>` elements. Use tables *only* for the `2×2` project grid (where uniform bordered cells reinforce storyboard framing) and keep single-column sections (`Hero`, `Masthead`, `Section Rules`, `Stack`, `Stats`) outside `<table>` elements.

---

## 4. Approaches Considered & Selected

- **Approach 1: Repo-Hosted Editorial SVGs + Auto-Updated `stats.svg` via GitHub Actions *(Selected)***  
  Combines `assets/banner.webp`, custom `#0d1117` editorial SVGs (for serif masthead, chapter rules, typographic Stack index, and daily-updated `stats.svg`), and real Markdown/HTML copy inside the `1 + 2×2` project grid with swappable `16:10` screenshot slots.
- **Approach 2: Markdown-First Editorial + Recolored External Stats** *(Not chosen)*  
  Simpler text edits, but restricted to GitHub's default sans-serif UI font, Markdown table row striping, and unreliable third-party stats hosts.
- **Approach 3: Hybrid (SVG Typography + External Stats)** *(Not chosen)*  
  Avoids GitHub Actions, but leaves the bottom telemetry dependent on external APIs with mismatched typography.
- **Dropped Alternative: Full-Page Single SVG**  
  Breaks per-project clickable links, text selection, accessibility, and easy screenshot replacement.

---

## 5. Architecture & Visual Specification

### Palette (Anchored to `bg-color.png` & `banner.mp4`)
- **Canvas / Card Surface:** `#0d1117`
- **Inner Frame / Placeholder Surface:** `#161b22`
- **Hairline Borders & Rules:** `#21262d` (subtle), `#30363d` (structural)
- **Primary Text:** `#e6edf3`
- **Muted / Metadata Text:** `#8b949e`
- **Single Restrained Accent:** Water-teal harmonized with the sunlit lake tones in `banner.mp4` (e.g., `#4ecdc4` / `#56d4dd` family at restrained saturation for frame tags, language bars, and sparkline stroke).

### File Structure & Repo Hygiene
```text
.
├── .gitignore                      (ignores refrences/, banner.mp4, bg-color.png)
├── README.md
├── docs/
│   └── superpowers/
│       └── specs/
│           └── 2026-12-30-github-profile-redesign-design.md
├── assets/
│   ├── banner.webp
│   ├── masthead.svg
│   ├── rule-projects.svg
│   ├── rule-stack.svg
│   ├── rule-stats.svg
│   ├── stack.svg
│   ├── stats.svg
│   └── projects/
│       ├── frame-01-lead.png       (16:10 editorial placeholder)
│       ├── frame-02.png            (16:10 editorial placeholder)
│       ├── frame-03.png            (16:10 editorial placeholder)
│       ├── frame-04.png            (16:10 editorial placeholder)
│       └── frame-05.png            (16:10 editorial placeholder)
└── .github/
    ├── scripts/
    │   └── update_stats.py
    └── workflows/
        └── update-stats.yml
```
- **Cleanup & Untracked Files:** Add `refrences/`, `banner.mp4`, and `bg-color.png` to `.gitignore` so local reference/source files remain intact on disk without publishing to the public profile repo. Complete removal of the deleted `andromeda_ascii_16x9_animated.svg`. Keep `docs/` tracked in the repository *(our call — can be added to `.gitignore` later if you prefer a sparser repo tree)*.

### Section-by-Section Design

#### 00 / Hero (`assets/banner.webp`)
- Transcoded from `banner.mp4` via `ffmpeg` (`libwebp_anim`, `-loop 0`, `-an`).
- Cropped vertically to remove the bottom `SUNSOUL BY CHRONO` watermark and establish a cinematic editorial strip (~`2.5:1` to `16:6`, e.g. `736×280`) under ~`3 MB` *(our call)*.
- Embedded full-width at top of `README.md` (`<img src="./assets/banner.webp" alt="..." width="100%" />`).

#### Masthead & Short Intro (`assets/masthead.svg` + Markdown)
- `assets/masthead.svg` (`viewBox="0 0 880 120"`): Editorial serif display name (`Sushil Patel`), uppercase monospace role stamp (`FRONTEND-FOCUSED FULL-STACK DEVELOPER`), and hairline bottom rule on `#0d1117`.
- Directly below in Markdown/HTML: a concise 2-line editorial intro adapted from the existing `README.md` voice (building fast, thoughtful web experiences with modern JavaScript, increasingly blending data and AI into products) followed by a single clean row of confirmed links:
  - **Portfolio:** `https://sushil930.github.io`
  - **LinkedIn:** `https://www.linkedin.com/in/devsushil/`
  - **Email:** `mailto:sushilpatel5113@gmail.com`
  - **GitHub / Repositories:** `https://github.com/sushil930` / `https://github.com/sushil930?tab=repositories`

#### `01 / HIGHLIGHTED PROJECTS` (Storyboard Grid)
- Chapter header SVG (`assets/rule-projects.svg`): `01` index tag · `HIGHLIGHTED PROJECTS` · horizontal hairline rule + `✦` mark.
- **Lead Frame (`01`)** full-width above a **2×2 grid (`02`–`05`)**, populated from the 5 projects already in `README.md` *(our call: lead with `Sushil.dev` as the visual/frontend flagship, and link all 5 project cards directly to their GitHub repositories while the Masthead Portfolio link points to `sushil930.github.io`)*:
  - `01` — **Sushil.dev** (`https://github.com/sushil930/Sushil.dev` · `React · TypeScript · Tailwind CSS`)
  - `02` — **AI-Career-Forge** (`https://github.com/sushil930/AI-Career-Forge` · `React · TypeScript · Express · Firebase · Google Generative AI`)
  - `03` — **House Price Intelligence System** (`https://github.com/sushil930/house-price-intelligence-system` · `Python · Pandas · scikit-learn · Streamlit`)
  - `04` — **dear-reader** (`https://github.com/sushil930/dear-reader` · `React · TypeScript · Tailwind CSS · Express`)
  - `05` — **PassKeyForge** (`https://github.com/sushil930/PassKeyForge` · `JavaScript · Tailwind CSS · zxcvbn`)
- Each frame card renders inside clickable HTML/Markdown:
  - `16:10` preview image (`assets/projects/frame-0X*.png`, wrapped in `<a href="...">`) — initially clean dark editorial wireframe/storyboard placeholder plates (`FRAME 01`, project slug, aspect grid marks) so the page looks finished before real screenshots replace them 1:1.
  - Monospace frame stamp + bold linked project title (`01 — Sushil.dev`).
  - Crisp 1–2 sentence description + muted tech line.
- Subtle footer line below grid: link to `Browse all repositories →`.

#### `02 / STACK` (`assets/stack.svg`)
- Chapter header SVG (`assets/rule-stack.svg`).
- Clean `#0d1117` hairline-bordered SVG container (`viewBox="0 0 880 ..."`), 4 neatly aligned typographic rows using monospace labels and clean sans-serif items separated by `·`:
  - `FRONTEND` — `HTML · CSS · JavaScript · TypeScript · React · Next.js · Tailwind CSS · Vite`
  - `BACKEND & DATA` — `Node.js · Express · Python · Django · PostgreSQL · MySQL · Firebase · Supabase`
  - `DATA SCIENCE & AI` — `Pandas · NumPy · scikit-learn · Jupyter · Streamlit · Google Generative AI`
  - `TOOLS` — `Git · GitHub · Vercel · Figma · VS Code`

#### `03 / GITHUB STATS` (`assets/stats.svg` + Automation)
- Chapter header SVG (`assets/rule-stats.svg`).
- `assets/stats.svg` (`viewBox="0 0 880 190"`): Single dark `#0d1117` hairline-bordered telemetry panel divided into 3 clean editorial columns:
  1. **Overview Metrics:** Contributions (past year), Pull Requests, Public Repositories, Stars Earned.
  2. **Language Distribution:** Proportional horizontal stacked bar + top 5–6 languages with percentages in a muted palette anchored by the water-teal accent.
  3. **Activity Rhythm:** Clean 12-week / 30-day SVG sparkline path showing recent commit cadence.
- **Generator (`.github/scripts/update_stats.py`):** Uses Python 3 standard library (`urllib.request`, `json`, `os`, `xml.sax.saxutils`) against `https://api.github.com/graphql` authenticated via `GITHUB_TOKEN` (with optional `GH_STATS_TOKEN` secret fallback if private commit counts are enabled later — *our call so it runs out of the box with zero extra secrets*), writing `assets/stats.svg` deterministically (only committing when metrics/SVG content changes).
- **Workflow (`.github/workflows/update-stats.yml`):** Runs on daily `schedule` (`0 0 * * *`), `workflow_dispatch`, and `push` to `main` (ignoring `assets/stats.svg` / skipping CI on bot commit), with `permissions: contents: write`.

---

## 6. Left to the Builder

- Exact `ffmpeg` crop rectangle, segment duration/trim, frame rate (`12–18 fps`), and WebP quality parameter to balance water shimmer smoothness with < 3 MB target size.
- Exact SVG layout dimensions, vertical spacing, typography sizes, and exact muted teal hex value matching `banner.webp`.
- Clean graphic design of the `16:10` placeholder frames (`frame-01-lead.png` through `frame-05.png`) generated programmatically (e.g., via Python Pillow / SVG rasterization or crisp PNG templates).
- Exact GraphQL query fields and sparkline scaling math in `.github/scripts/update_stats.py`, plus local dry-run test with mock/sample data to verify valid XML and SVG rendering.
