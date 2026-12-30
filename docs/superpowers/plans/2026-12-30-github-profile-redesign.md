# GitHub Profile README Redesign Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Rebuild Sushil Patel's GitHub profile `README.md` into an editorial, storyboard-styled profile anchored to `#0d1117` with a cropped looping Animated WebP hero, bespoke repo-hosted SVGs, a `1 + 2×2` project grid with swappable `16:10` placeholder frames, and a GitHub Actions-driven `stats.svg`.

**Architecture:** All visual assets live inside the repository (`assets/banner.webp`, `assets/*.svg`, `assets/projects/*.png`) so nothing depends on flaky external stats/font CDNs. `README.md` uses clean HTML/Markdown for clickable copy and a borderless `1 + 2×2` project `<table>` grid, while `.github/scripts/update_stats.py` (run daily via GitHub Actions) regenerates `assets/stats.svg` via the GitHub GraphQL API.

**Tech Stack:** `ffmpeg` (`libwebp_anim`), SVG (`1.1` with system font stacks), Python 3 stdlib (`urllib.request`, `json`, `xml.etree.ElementTree`, `unittest`), Pillow (`PIL`) for `16:10` placeholder PNGs, GitHub Actions, GitHub Flavored Markdown + HTML.

**Spec:** [2026-12-30-github-profile-redesign-design.md](file:///home/suseal/Projects/sushil930/docs/superpowers/specs/2026-12-30-github-profile-redesign-design.md)

## Global Constraints

- Canvas/Card surface `#0d1117`, elevated frame surface `#161b22`, hairline borders `#21262d`/`#30363d`, primary text `#e6edf3`, secondary text `#8b949e`, single restrained water-teal accent (`#56d4dd`/`#4ecdc4` family).
- Hero must be a silent, infinitely looping Animated WebP (`assets/banner.webp`) cropped to exclude the bottom `SUNSOUL BY CHRONO` watermark and weighing `<= 3,000,000` bytes; no `<video>` or `.webm` in `README.md`.
- SVGs rendered via `<img>` must use system font stacks only (`Georgia, 'Times New Roman', serif`; `-apple-system, BlinkMacSystemFont, 'Segoe UI', Helvetica, Arial, sans-serif`; `ui-monospace, SFMono-Regular, Menlo, Consolas, monospace`), zero `@import` webfonts, zero `<script>`, and explicit `#0d1117` surfaces on dark plates so light text never vanishes in GitHub Light Mode.
- Masthead links must use only user-confirmed URLs: Portfolio (`https://sushil930.github.io`), LinkedIn (`https://www.linkedin.com/in/devsushil/`), Email (`mailto:sushilpatel5113@gmail.com`), GitHub (`https://github.com/sushil930`), Repositories (`https://github.com/sushil930?tab=repositories`).
- All 5 project cards (`Sushil.dev` as lead `01`, plus `AI-Career-Forge`, `House Price Intelligence System`, `dear-reader`, `PassKeyForge`) link directly to their verified GitHub repositories.
- `.gitignore` must ignore `refrences/`, `banner.mp4`, and `bg-color.png`; deleted `andromeda_ascii_16x9_animated.svg` must be staged/removed cleanly.

## Review Focus

1. **GitHub GraphQL missing/zero metrics (`update_stats.py`):** Zero contributions, `primaryLanguage: null`, empty `languages.edges`, or zero total language bytes must still produce valid `0` counters, `"No language data"` fallback, and a flat valid SVG sparkline without `ZeroDivisionError`.
2. **XML injection & upstream API errors (`update_stats.py`):** Special characters (`&`, `<`, `>`, `"`) in language names (e.g., `C++ & C#`) or repo titles must be XML-escaped, and HTTP/GraphQL errors must exit non-zero without overwriting an existing `assets/stats.svg`.
3. **GitHub Light Mode & Camo SVG safety (`assets/*.svg`):** Every SVG must parse as strict XML, contain zero `<script>` / `@import` / external URLs, and paint an explicit `#0d1117` surface `<rect>` on dark editorial plates (`masthead.svg`, `stack.svg`, `stats.svg`).
4. **Hero WebP quality, crop & Camo weight (`assets/banner.webp`):** Output must be animated multi-frame WebP with zero audio streams, height <= 290px (watermark fully cropped), and byte size `<= 3_000_000`.
5. **Broken local links, forbidden badges, or leaked scratch files (`README.md` + git):** Every `src="./..."` in `README.md` must exist on disk, zero `<video>` / `shields.io` / `github-readme-stats` / `readme-typing-svg` embeds may remain, and `git status` must not expose `refrences/`, `banner.mp4`, or `bg-color.png` as untracked.

---

### Task 1: Repo Hygiene & Hero Animated WebP (`assets/banner.webp`)

**Files:**
- Create: `.gitignore`
- Create: `assets/banner.webp`
- Remove: `andromeda_ascii_16x9_animated.svg` (stage deletion from working tree)

**Interfaces:**
- Produces: `assets/banner.webp` (`736×276` or `736×280` cropped animated WebP, `<= 3,000,000` bytes), `.gitignore`.

- [ ] **Step 1: Create `.gitignore` for local source/reference files**

Add `refrences/`, `banner.mp4`, and `bg-color.png` (one entry per line) to `.gitignore`.

- [ ] **Step 2: Verify `.gitignore` hides untracked source assets and stage deleted SVG**

Run: `git status --short`
Expected: `refrences/`, `banner.mp4`, and `bg-color.png` no longer appear under untracked `??`; ` D andromeda_ascii_16x9_animated.svg` is present.

- [ ] **Step 3: Transcode `banner.mp4` into cropped looping `assets/banner.webp`**

Run `ffmpeg` using `libwebp_anim` with `-an -loop 0`, cropping vertically (`crop=736:276:0:36` or similar upper-center cinema strip) to exclude the bottom `SUNSOUL BY CHRONO` watermark, sampling around `fps=15` (and trimming/tuning `-q:v` or compression if needed) so `assets/banner.webp` stays crisp and `<= 3,000,000` bytes.

- [ ] **Step 4: Run automated validation on `assets/banner.webp` (Review Focus #4)**

Run Python + `ffprobe` assertion checking:
- `os.path.getsize("assets/banner.webp") <= 3_000_000`
- `ffprobe` reports single video stream (`codec_name == "webp"`), zero audio streams, `height <= 290`, `width == 736`
- Pillow `Image.open("assets/banner.webp")` confirms `getattr(im, "is_animated", False) is True` and `im.n_frames > 10`
- Extract first, middle, and last frame PNGs to `/tmp` and inspect via `read_file` to verify zero watermark text remains and water/foliage framing is clean.

- [ ] **Step 5: Commit Task 1**

```bash
git add .gitignore assets/banner.webp && git rm -f --ignore-unmatch andromeda_ascii_16x9_animated.svg
git commit -m "chore: add gitignore and cropped animated webp hero banner"
```

---

### Task 2: Editorial SVG Asset System & `16:10` Storyboard Project Placeholders

**Files:**
- Create: `.github/scripts/build_assets.py` (deterministic generator for static editorial SVGs & `16:10` placeholder PNGs, keeping SVG geometry & palette DRY)
- Create: `assets/masthead.svg`
- Create: `assets/rule-projects.svg`
- Create: `assets/rule-stack.svg`
- Create: `assets/rule-stats.svg`
- Create: `assets/stack.svg`
- Create: `assets/projects/frame-01-lead.png`
- Create: `assets/projects/frame-02.png`
- Create: `assets/projects/frame-03.png`
- Create: `assets/projects/frame-04.png`
- Create: `assets/projects/frame-05.png`
- Test: `.github/scripts/test_build_assets.py`

**Interfaces:**
- Consumes: Palette & layout values from Global Constraints.
- Produces: Static editorial SVGs (`assets/masthead.svg`, `assets/rule-*.svg`, `assets/stack.svg`), 5 `16:10` PNG placeholder plates (`assets/projects/frame-01-lead.png` at `1200×750` and `frame-02.png`..`frame-05.png` at `800×500`), and `build_assets.py` helper module.

- [ ] **Step 1: Write failing asset validation tests in `.github/scripts/test_build_assets.py` (Review Focus #3)**

Assert that:
- All 5 SVG files (`assets/masthead.svg`, `assets/rule-projects.svg`, `assets/rule-stack.svg`, `assets/rule-stats.svg`, `assets/stack.svg`) exist and parse via `xml.etree.ElementTree.fromstring`.
- None contain `<script>`, `@import`, or `http://`/`https://` inside `<style>` or font attributes.
- `masthead.svg` and `stack.svg` contain an explicit `#0d1117` background `<rect>` and expected copy (`Sushil Patel`, `FRONTEND`, `BACKEND & DATA`, `DATA SCIENCE & AI`, `TOOLS`).
- `rule-projects.svg`, `rule-stack.svg`, and `rule-stats.svg` include indices `01`, `02`, `03` and `✦`.
- All 5 `assets/projects/*.png` files exist with exact `16:10` aspect ratio (`width * 10 == height * 16`).

- [ ] **Step 2: Run test to verify it fails**

Run: `python3 -m unittest .github/scripts/test_build_assets.py -v`
Expected: FAIL (`FileNotFoundError` / missing assets).

- [ ] **Step 3: Implement `.github/scripts/build_assets.py` and generate all static SVGs and `16:10` PNG frames**

Write focused helper functions:
- `render_masthead_svg() -> str` (`viewBox="0 0 880 116"`): `#0d1117` card plate, top/bottom `#21262d` hairline framing, Georgia serif `Sushil Patel`, monospace uppercase subtitle `FRONTEND-FOCUSED FULL-STACK DEVELOPER` with muted teal `✦` / index stamp.
- `render_rule_svg(index: str, label: str) -> str` (`viewBox="0 0 880 42"`): `#0d1117`-compatible transparent-safe pill/tag + mid-slate `#8b949e` uppercase monospace title (`01 / HIGHLIGHTED PROJECTS`, `02 / STACK`, `03 / GITHUB STATS`), `#30363d` hairline rule, and water-teal `✦` end mark.
- `render_stack_svg() -> str` (`viewBox="0 0 880 196"`): `#0d1117` plate with `#30363d` `1px` border and subtle corner index, 4 aligned rows (`FRONTEND`, `BACKEND & DATA`, `DATA SCIENCE & AI`, `TOOLS`) matching the exact verified tech lists from the spec.
- `generate_placeholder_png(path: str, size: tuple[int, int], frame_no: str, title: str, subtitle: str) -> None`: Uses Pillow (`Image`, `ImageDraw`, `ImageFont` using system fonts `LiberationSerif`/`LiberationMono`/`LiberationSans` or fallback) to render dark `#161b22` storyboard plates inside `#0d1117` with corner crop marks, `FRAME 0X` monospace badge, project title, and `16:10 · SCREENSHOT SLOT` label.
- Run `python3 .github/scripts/build_assets.py` to output all files.

- [ ] **Step 4: Run tests and visually inspect generated PNGs/SVGs**

Run: `python3 -m unittest .github/scripts/test_build_assets.py -v`
Expected: PASS.
Inspect `assets/projects/frame-01-lead.png` and `assets/projects/frame-02.png` via `read_file`, plus render SVGs in headless Firefox (`firefox --headless --screenshot` on a `#0d1117` HTML wrapper if functional in sandbox, or verify coordinates/clipping cleanly) to confirm no text clipping or overlap.

- [ ] **Step 5: Commit Task 2**

```bash
git add .github/scripts/build_assets.py .github/scripts/test_build_assets.py assets/masthead.svg assets/rule-*.svg assets/stack.svg assets/projects/*.png
git commit -m "feat: add editorial SVG system and 16:10 project frame placeholders"
```

---

### Task 3: Automated GitHub Stats Generator (`update_stats.py`) & Workflow

**Files:**
- Create: `.github/scripts/update_stats.py`
- Create: `.github/scripts/test_update_stats.py`
- Create: `.github/workflows/update-stats.yml`
- Create: `assets/stats.svg` (initial build from fallback/real data; verify workflow syntax)

**Interfaces:**
- Produces:
  - `StatsSnapshot` dataclass (`username: str`, `contributions_year: int`, `pull_requests: int`, `public_repos: int`, `total_stars: int`, `languages: list[tuple[str, int, str]]`, `weekly_counts: list[int]`)
  - `fetch_github_stats(username: str, token: str, transport: Callable[[bytes, dict[str, str]], dict] | None = None) -> StatsSnapshot`
  - `render_stats_svg(stats: StatsSnapshot) -> str`
  - `main(argv: list[str] | None = None) -> int`

- [ ] **Step 1: Write failing unit tests in `.github/scripts/test_update_stats.py` (Review Focus #1, #2, #3)**

Include test cases:
- `test_render_normal_snapshot`: Valid XML (`ET.fromstring`), `#0d1117` `<rect>`, zero `@import`/`<script>`, expected metrics (`Contributions`, `Pull Requests`, `Repositories`, `Stars`), top language labels + percentages summing cleanly, and non-empty sparkline `<path d="M ...">`.
- `test_zero_and_empty_fields` (Review Focus #1): `contributions_year=0`, `languages=[]`, `weekly_counts=[]` or all-zero weeks renders `"No language data"` and flat horizontal sparkline without raising `ZeroDivisionError`.
- `test_xml_escaping_special_chars` (Review Focus #2): Language name `"C++ & <Experimental>"` renders escaped `&amp;` / `&lt;` / `&gt;` and parses cleanly with `ET.fromstring`.
- `test_fetch_github_stats_aggregates_languages_and_stars`: Mock transport returning GraphQL JSON (including a repo with `primaryLanguage: null` and empty `languages.edges`) verifies exact sums for stars, repos, PRs, contributions, and weekly buckets.
- `test_api_error_fails_nonzero_without_overwriting_output` (Review Focus #2): Mock HTTP/GraphQL error causes `main(...)` to return non-zero and leave an existing output SVG untouched.

- [ ] **Step 2: Run tests to verify they fail**

Run: `python3 -m unittest .github/scripts/test_update_stats.py -v`
Expected: FAIL (`ModuleNotFoundError: No module named 'update_stats'`).

- [ ] **Step 3: Implement `.github/scripts/update_stats.py` and `.github/workflows/update-stats.yml`**

Implement `.github/scripts/update_stats.py` using Python 3 stdlib only:
- GraphQL query fetching `user(login: $login)` -> `contributionsCollection` (total commit/issue/PR/review contributions + `contributionCalendar.weeks` last 12 weeks), `pullRequests.totalCount`, and `repositories(first: 100, ownerAffiliations: OWNER, isFork: false, privacy: PUBLIC)` (`stargazerCount`, `languages(first: 8, orderBy: {field: SIZE, direction: DESC})`). Paginate or use `first: 100` cleanly.
- `render_stats_svg(stats: StatsSnapshot) -> str` (`viewBox="0 0 880 196"`): `#0d1117` plate with `#30363d` hairline border, 3 editorial columns (`OVERVIEW`, `LANGUAGES`, `12-WEEK RHYTHM` sparkline + subtle gradient fill), water-teal primary accent + muted slate palette for language segments.
- CLI supports `--username` (default `sushil930`), `--output` (default `assets/stats.svg`), and `--sample` (renders deterministic initial sample `assets/stats.svg` locally when offline/sandboxed without token so `README.md` works immediately before first Actions run, while normal CI mode requires token and exits non-zero on API failure).
- Create `.github/workflows/update-stats.yml` running on `schedule: [{cron: "0 0 * * *"}]`, `workflow_dispatch`, and `push` to `main` (`paths-ignore: ["assets/stats.svg"]`), `permissions: contents: write`, using `GH_STATS_TOKEN` if set else `GITHUB_TOKEN`, and committing `assets/stats.svg` only when changed (`git diff --quiet`).

- [ ] **Step 4: Run tests and generate initial `assets/stats.svg`**

Run: `python3 -m unittest .github/scripts/test_update_stats.py -v && python3 .github/scripts/update_stats.py --sample --output assets/stats.svg`
Expected: All 5+ unit tests PASS, `assets/stats.svg` created and valid XML.

- [ ] **Step 5: Commit Task 3**

```bash
git add .github/scripts/update_stats.py .github/scripts/test_update_stats.py .github/workflows/update-stats.yml assets/stats.svg
git commit -m "feat: add automated GitHub stats SVG generator and workflow"
```

---

### Task 4: Storyboard `README.md` Assembly & Full Verification

**Files:**
- Modify: `README.md` (full rewrite from scratch matching spec section order)
- Create: `.github/scripts/test_readme.py` (verifies links, asset paths, zero forbidden embeds, and exact structure)

**Interfaces:**
- Consumes: `assets/banner.webp`, `assets/masthead.svg`, `assets/rule-projects.svg`, `assets/rule-stack.svg`, `assets/rule-stats.svg`, `assets/stack.svg`, `assets/stats.svg`, `assets/projects/frame-01-lead.png`..`frame-05.png`.
- Produces: Final `README.md`.

- [ ] **Step 1: Write failing README verification test in `.github/scripts/test_readme.py` (Review Focus #5)**

Assert that `README.md`:
- Contains no `<video`, `.webm`, `shields.io`, `skillicons.dev`, `github-readme-stats`, `github-readme-streak-stats`, `github-readme-activity-graph`, `readme-typing-svg`, or `komarev`.
- References `assets/banner.webp`, `assets/masthead.svg`, `assets/rule-projects.svg`, `assets/rule-stack.svg`, `assets/rule-stats.svg`, `assets/stack.svg`, `assets/stats.svg`, and all 5 `assets/projects/frame-*.png` files, and **every** relative `src="./..."` / markdown image path exists on disk.
- Contains exact section order (`banner.webp` before `masthead.svg` before `rule-projects.svg` before `rule-stack.svg` before `rule-stats.svg`).
- Includes all 4 confirmed Masthead links (`https://sushil930.github.io`, `https://www.linkedin.com/in/devsushil/`, `mailto:sushilpatel5113@gmail.com`, `https://github.com/sushil930`) and all 5 verified project repo links.

- [ ] **Step 2: Run test to verify it fails**

Run: `python3 -m unittest .github/scripts/test_readme.py -v`
Expected: FAIL (current `README.md` still has old widgets and broken `andromeda_ascii_16x9_animated.svg`).

- [ ] **Step 3: Write `README.md`**

Structure cleanly in exact spec order:
1. `<div align="center"><img src="./assets/banner.webp" alt="Sunlit water and foliage motion banner" width="100%" /></div>`
2. `<img src="./assets/masthead.svg" alt="Sushil Patel — Frontend-focused Full-Stack Developer" width="100%" />` + concise 2-line editorial intro + single centered/left link bar (`Portfolio · LinkedIn · Email · GitHub · Repositories`).
3. `<img src="./assets/rule-projects.svg" alt="01 Highlighted Projects" width="100%" />`
   - Lead Frame `01` (**Sushil.dev**) in a full-width storyboard block (`<table>` single cell or crisp `<p>` block with `<a href="..."><img src="./assets/projects/frame-01-lead.png" ... width="100%" /></a>` + `01 — Sushil.dev` + 1–2 line story + `React · TypeScript · Tailwind CSS`).
   - `2×2` HTML `<table>` below with `<td width="50%" valign="top">` for:
     - `02` — **AI-Career-Forge** (`frame-02.png`)
     - `03` — **House Price Intelligence System** (`frame-03.png`)
     - `04` — **dear-reader** (`frame-04.png`)
     - `05` — **PassKeyForge** (`frame-05.png`)
   - Subtle `Browse all repositories →` link underneath.
4. `<img src="./assets/rule-stack.svg" alt="02 Stack" width="100%" />` + `<img src="./assets/stack.svg" alt="Tech Stack Index" width="100%" />`
5. `<img src="./assets/rule-stats.svg" alt="03 GitHub Stats" width="100%" />` + `<img src="./assets/stats.svg" alt="GitHub Telemetry" width="100%" />`

- [ ] **Step 4: Run full test suite and visual/git hygiene checks**

Run:
```bash
python3 -m unittest discover -s .github/scripts -p "test_*.py" -v && git status --short
```
Expected: All unit tests across Tasks 2, 3, and 4 PASS; `git status` shows only intended files (`refrences/`, `banner.mp4`, `bg-color.png` remain ignored). Also render an offline HTML preview on `#0d1117` using headless Firefox (`firefox --headless --screenshot`) if supported and visually inspect the rendered screenshot via `read_file` to verify alignment, spacing, and typography.

- [ ] **Step 5: Commit Task 4**

```bash
git add README.md .github/scripts/test_readme.py
git commit -m "feat: redesign GitHub profile README in editorial storyboard style"
```

---

## Self-Review Checklist (Completed)

- **Spec coverage:**
  - `.gitignore` + deleted SVG cleanup -> Task 1
  - Cropped looping `assets/banner.webp` -> Task 1
  - Masthead SVG + confirmed contact links (`Portfolio`, `LinkedIn`, `Email`, `GitHub`) -> Task 2 & Task 4
  - `rule-*.svg` + `stack.svg` + 5 `16:10` project placeholder plates -> Task 2
  - `update_stats.py` + `update-stats.yml` + `assets/stats.svg` -> Task 3
  - Editorial `README.md` assembly (`1 + 2×2` grid) -> Task 4
- **Review Focus coverage:** All 5 failure modes have explicit assertions in Tasks 1, 2, 3, and 4.
- **Type & name consistency:** `StatsSnapshot`, `fetch_github_stats`, `render_stats_svg`, `main`, and all `assets/` filenames match verbatim across Tasks 1–4.
