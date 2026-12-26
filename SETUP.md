# Publish this profile

This folder is ready to become the special profile repository
**`Alireza-Jahanbakhshi/Alireza-Jahanbakhshi`**. Its `README.md` is what GitHub
shows at the top of [github.com/Alireza-Jahanbakhshi](https://github.com/Alireza-Jahanbakhshi).

## 1. Push the repository (one time)

1. Create a new **public** repository named exactly `Alireza-Jahanbakhshi` at
   [github.com/new](https://github.com/new). Do **not** add a README, license or
   `.gitignore` there.
2. In this folder run:

   ```bash
   git remote add origin https://github.com/Alireza-Jahanbakhshi/Alireza-Jahanbakhshi.git
   git push -u origin main
   ```

   A local commit already exists. To rebuild it from scratch:
   `git init -b main && git add . && git commit -m "feat: redesign profile README"`.

## 2. How it stays dynamic

`.github/workflows/update-profile.yml` runs **every 3 hours**, on demand, and
whenever `profile.config.json` or `scripts/` changes. On each run it:

1. Redraws the animated **PCB contribution circuit** with
   [MatinBodaghi/github-profile-circuit](https://github.com/MatinBodaghi/github-profile-circuit)
   into `assets/circuit-dark.svg` / `assets/circuit-light.svg` (desktop/tablet).
2. Runs `scripts/generate.py`, which fetches live public GitHub data and rebuilds:
   - the hero banner, telemetry numbers and their compact **mobile variants**
     (`assets/*-mobile-*.svg`),
   - the compact mobile contribution pad-map (`assets/circuit-mobile-*.svg`),
   - one card per pinned project (`assets/work/*.svg`). Cards use a fixed pixel
     width (`392`) with GitHub's `max-width: 100%`, so they sit side-by-side on
     desktop and **stack full-width on phones** with readable text,
   - the README section between `<!-- WORK:START -->` and `<!-- WORK:END -->`.
   The README uses `<picture>` sources with `(max-width: 720px)` media queries, so
   phones get the mobile-optimized graphics automatically.
3. Commits `assets/`, `data/` and `README.md` only when something actually changed.

What that means in practice:

- **Add a new repository** → add it to `pinned` in `profile.config.json`; the
  workflow builds its card automatically.
- **Edit a repository description** → its pinned card picks up the new text on
  the next run (unless you set a manual `"desc"` override).
- **Stars, forks, followers** → refresh automatically.
- **Contributions** → the PCB pads update automatically.

### First-time setup on GitHub

1. Open the repository → **Settings → Actions → General**.
2. Under **Workflow permissions** select **Read and write permissions** and save.
3. Open the **Actions** tab, enable workflows if asked, and run
   **Refresh profile assets → Run workflow** once to confirm.

### Public data only (no private repositories)

The README, cards, telemetry, snapshot and PCB circuit use **public data only**:

- `scripts/generate.py` calls the public GitHub endpoints, which return public repositories only, and also filters out any repo flagged `private`.
- The workflow passes only the default `github.token` to the circuit action — no PAT or `PROFILE_TOKEN` secret — so private contributions are never counted or drawn.
- Do not add a personal access token to this repository's secrets if you want to keep private activity out of the graphics.

### Optional: show only the README on your profile page

GitHub decides what appears around the README (sidebar, pinned repos, contribution graph). The README itself cannot hide those sections. The only native switch is:

1. Go to [github.com/settings/profile](https://github.com/settings/profile).
2. Under **Contributions & Activity**, enable **Make profile private and hide activity**.
3. Click **Update preferences**.

With that enabled, your README, bio and profile picture stay public while GitHub hides
**Popular/Pinned repositories**, the contribution graph, activity overview, achievements,
followers and the other profile tabs. The profile page then shows just your README.
(Note: it is an account-wide privacy setting; visitors will no longer see your
native contribution graph or pinned repo list. It never exposes private
repositories — private repos stay hidden either way.)

## 3. Pick your pinned repositories

Edit `profile.config.json` → the `"pinned"` array. Order in the array is the
order on the page. Each entry supports:

| Field | Required | Notes |
| :-- | :-- | :-- |
| `repo` | yes | Exact GitHub repository name, e.g. `"COMedy"` |
| `category` | no | Category name, e.g. `Software`, `AI & Data`, `Firmware`, `Hardware`, `Docs`, `Website` |
| `stack` | no | Short stack label, e.g. `"Rust · egui"`; defaults to the repo language |
| `tag` | no | Accent label shown at the top of the card; defaults to `category · stack` (e.g. `SOFTWARE · RUST`, `AI · PYTHON`, `WEBSITE · LIVE`) |
| `accent` | no | `copper`, `blue`, `violet`, `green`, `gold` or `amber`; defaults from the category |
| `desc` | no | Overrides the live GitHub description (normally leave it out so edits on GitHub flow through) |
| `title` | no | Display name if different from the repo name |

Your own website or anything that is not a GitHub repo can be pinned too — use
`title`, `url`, `desc` instead of `repo`.

- **Reorder or remove entries** → pin a different set.
- **Leave `"pinned": []`** → the script automatically picks the top 6 non-fork
  repositories by stars.
- Only the repositories in `"pinned"` are shown on the README.
- Do not hand-edit the README between `<!-- WORK:START -->` and
  `<!-- WORK:END -->`; `scripts/generate.py` rewrites that block on every run.

## 4. Update the GitHub bio (recommended)

Go to [github.com/settings/profile](https://github.com/settings/profile) → **Bio**
and paste (limit is 160 characters):

```text
Embedded Engineer · Firmware · Software · AI · Networks — building reliable systems from hardware to application.
```

While you are there:

- **Website**: `https://ilda-co.com/`
- **Social accounts**: keep the LinkedIn link `in/alireza-jahanbakhshi`
- **(Optional) Pin repositories** to match the pinned list in
  `profile.config.json` so the profile page has no mismatched set below the README.

## 5. Rebuild or customize locally

```bash
python scripts/generate.py            # fetch live GitHub data, rebuild ./assets, README work block and ./data/snapshot.json
python scripts/generate.py --offline  # rebuild from the saved snapshot, no network
python scripts/generate.py --check    # exit 1 if committed assets are stale (writes nothing)
```

The generator uses **Python 3 standard library only** — no `pip install`, no
Node, no external image hosts. Palettes live near the top of
`scripts/generate.py`. The hero copy, link labels, `"coding_since"` year (shown
in the hero and telemetry strip) and pinned list live in
`profile.config.json`.

Note: the desktop `assets/circuit-dark.svg` / `circuit-light.svg` come from the
GitHub Action step, so the local script does not touch them (it draws the
`circuit-mobile-*.svg` variants itself from public contribution data). Run the
workflow on GitHub after changing the circuit settings (chip label, themes) in
`.github/workflows/update-profile.yml`.

README images are served from **GitHub Pages** (`https://<user>.github.io/<user>/assets/...`),
configured by `"asset_base"` in `profile.config.json`. This is deliberate:
`raw.githubusercontent.com` intermittently returns `503 Backend.max_conn reached`
when a profile loads a dozen SVG images at once, which made the circuit and cards
appear broken. Pages is enabled on branch `main`, folder `/` — the workflow's
pushes rebuild it automatically, and `.nojekyll` keeps the build static. If the
account or repository is renamed, update `"asset_base"` accordingly. If you
recreate the repo from scratch, enable **Settings → Pages → Deploy from a branch →
`main` / `(root)`** once.

## What is in this repo

| Path | Purpose |
| :-- | :-- |
| `README.md` | The profile page (hero, link pills, contribution circuit, telemetry, project cards; responsive `<picture>` sources) |
| `profile.config.json` | Editable copy, hero chips, **pinned repos list**, accents |
| `scripts/generate.py` | Draws the hero, pills, telemetry, project cards and mobile variants; rewrites the README work block |
| `assets/hero-*.svg`, `assets/hero-mobile-*.svg` | Desktop banner and compact mobile banner |
| `assets/circuit-*.svg` | Animated PCB contribution graph — desktop (circuit Action) and mobile pad-map (script) |
| `assets/telemetry-*.svg`, `assets/telemetry-mobile-*.svg` | Repos / stars / forks / followers / start year, desktop and mobile layouts |
| `assets/work/*.svg` | One card per pinned project (light + dark) — 2 columns on desktop, stacked on mobile |
| `assets/links/*.svg` | Website / LinkedIn / GitHub link pills |
| `data/snapshot.json` | Last fetched public GitHub data (offline fallback) |
| `.github/workflows/update-profile.yml` | 3-hour refresh, circuit Action, generator, auto-commit |
