# AGENTS.md — mradio-web

Permanent rules for working in this project. Changes rarely — this is not where
current status lives (see `STATUS.md`), where research findings live (see
`findings.md`), or where per-provider AI strategy lives (see `AI.md`).

Read `GOVERNANCE.md` and `USER.md` from their working copy (the operator's private
`governance` repository; see `GOVERNANCE.md`'s "The two fixed, universal files" section) at
the start of any session in this project; they hold the operator's cross-project defaults.
This file governs when those two disagree on a project-specific fact; general defaults yield
to this project's own documented specifics, except cross-cutting principles (secrets
handling, destructive-action caution, and the like), which still apply everywhere regardless
of project.

If a rule from `USER.md` seems relevant, follow it; do not restate it here.

## Project-specific files and backups

- **`AI.md` is this project's seventh file** (GOVERNANCE.md allows one where there is a real
  need; decided 2026-09-10): the adopted strategy per AI provider, one section each,
  rewritten in place as strategy changes. `findings.md` stays the evidence feed those
  decisions come from.
- **Docs mirror:** once per calendar day the operator works here (at most once, near the
  end of the session), copy the six governance files plus `AI.md` to the operator's notes
  vault, plain overwrite, no archive. Where and how: the operator's private landscape repo.
  The repo stays authoritative: never read docs back from the vault.

## Verification discipline

**Never declare a UI/CSS change complete based on `npm run build` or lint passing
alone.** Neither renders the page. Actually launch the app (local dev server or the
real deployment) and look at the rendered result — Playwright screenshot against a
real running instance is the default method, or ask the operator to look — before
reporting a visual change as done. This applies to anything touching JSX/CSS/layout:
new components, buttons, badges, spacing, box-model changes. A passing TypeScript
build has shipped visually broken UI to production before in this project; treat
that as the standing proof this step is required, not optional.

If no screenshot MCP tool is available, check for a local fallback before falling
back to hand-computed guesses about layout: `chromium`/`google-chrome` on PATH, an
installed `Google Chrome.app`, or `npx playwright --version`. If any resolve, build
a small static HTML fixture that links the real CSS/component source with realistic
sample content and screenshot it. `boundingBox()` on real rendered elements gives
exact pixel measurements — more reliable than computing box heights from design
tokens by hand. Clean up any throwaway fixture/script afterward; it's scratch
tooling for the session, not something to commit.

## Internationalization (16 languages)

This app supports 16 languages:
`frontend/src/i18n/{en,es,fr,it,pt,de,nl,sv,nb,da,tr,ru,el,he,ja}.ts`. **Any change
that adds or changes user-facing text must update all of them, not just `en.ts`.**
TypeScript's `Dict` type (derived from `en.ts` via `Widen<T>` in `i18n/index.ts`)
will fail the build if a non-English file is missing a key — treat that build
failure as the correctness net it is.

Checklist for adding a new (17th+) language:
1. New `frontend/src/i18n/<code>.ts`, `Dict`-typed, mirroring `en.ts`'s key shape.
2. `frontend/src/i18n/index.ts` — add to the `Language` union, `LANGUAGES` array
   (flag + label), and the `DICTS` record.
3. `frontend/src/api/types.ts` — add the code to `Config.language`'s union.
4. `backend/app/routers/config.py` — add the code to `_VALID_LANGUAGES`.
5. `backend/app/enricher.py` — add a `_LANGUAGE_INSTRUCTIONS` entry (one line
   asking the LLM to write "trivia" in that language; keep `"wiki"` always-English,
   matching the existing entries' wording pattern).
6. `Dashboard.tsx`'s language-fallback logic validates against `LANGUAGES`
   generically already — it should not need editing for new languages. If it does,
   that's a regression, not a place to add another special case.
7. If the new language is right-to-left (Arabic, Persian, Urdu, etc.), set
   `rtl: true` on its `LANGUAGES` entry — `applyDirection(lang)` already handles the
   rest automatically.

The AI trivia cache (`cache.py`, `provider::language::raw_title` key) generalizes
per-language with zero code changes — confirmed repeatedly, no action needed there.

## README vs. KB.md: what each is for

`README.md` is the pitch — what greets someone landing on the repo. Its job is
to entice: make the project look worth trying. It is curated by editorial
judgment, not an obligation to enumerate every feature, config option, or
curated-data list exhaustively. If a feature has many sub-items (e.g. station
genres, supported AI providers), README can name a representative few or just
the category — it doesn't need the full list.

`KB.md` is the complete reference. Everything belongs there, rigidly and
exhaustively — every genre, every config option, every setup step. When in
doubt about whether something is "documentation-worthy," it goes in KB, not
necessarily in README.

## README ↔ KB.md cross-linking

`README.md` must stay cross-linked to `KB.md`, not just contain one bare link,
and not just links at the top and bottom — deep links belong wherever a README
bullet touches something KB documents in depth, woven into that sentence
**organically** (fits the sentence's own logic, doesn't read as a bolted-on
"see KB.md" tacked at the end of an unrelated clause). Pattern to maintain: a
top-of-file nav line, an early "full detail lives in KB.md" pointer, deep
links to specific `KB.md#section-slug` anchors next to (or woven into) the
feature bullet they explain, a full section-by-section link list under
"Getting started," and a closing call-to-action link back to the KB. Whenever
a feature gets its own `KB.md` section, add or update the matching
`README.md` link in the same change — don't let the two drift apart. GitHub's
heading-anchor slugging (lowercase, strip periods/parens, spaces→hyphens) is
the rule to follow when writing new deep links; spot-check unusual
punctuation after pushing.

## Every committed doc must stay generic — including STATUS.md

All six governance files are committed to this public repo, `STATUS.md` included —
it is not private, and must not carry real infra details even though it reads as
internal dev history rather than a setup guide. No personal infra nicknames or
hostnames, no real LAN or VPN IPs, no real domains, no real people's names or
usernames (use "Alex" in examples), no personal container/stack names, anywhere in
any committed file, commit messages and release notes included. Use placeholders:
"the server," "your Unraid instance," `192.168.1.10`, `radio.example.com`, "an
existing Ollama/NIM setup you already run." Before committing on the operator's Mac,
check the changed files against the operator's list of real values:
`grep -n -i -w -F -f ~/src/governance/.personal-values <files>`; the project's own
name, the public account name and third-party product names are expected hits,
anything else is a leak.
Real deployment specifics belong in the operator's private notes (outside this
repo), never in anything committed here — this was tightened 2026-09-09 after
`STATUS.md`'s accumulated history was found carrying a real domain and box nickname
that predated this rule; that history was scrubbed, and this rule now covers every
committed file, not just `KB.md`/`README.md`. The details crept back anyway, so on
2026-11-28 the whole history was rewritten (`findings.md`, "Sanitization pass").

## Architecture decisions worth knowing (and why)

- **No self-update mechanism.** A container has no business self-modifying its own
  image; `git pull && docker compose build` is the update path. GitHub Releases are
  decorative here — nothing in the app reads them.
- **No mpv, no server-side audio.** Playback is the browser's own `<audio>` element;
  ICY "now playing" metadata is parsed directly out of proxied stream bytes
  (`backend/app/icy.py`).
- **Every station goes through `GET /api/stream`, not just HTTP-only ones** — one
  code path instead of per-station branching, since browsers block HTTP audio from
  an HTTPS page. Carries an SSRF guard (`backend/app/routers/stream.py`): the proxy
  fetches user-supplied URLs server-side, so it refuses private/loopback/link-local
  targets.
- **Multi-user with real accounts** — SQLite, PBKDF2 password hashing, server-side
  sessions (not JWT, chosen specifically so a session can be revoked outright), and
  per-user JSON files for favorites/config under `/data/users/<id>/`.
- **AI provider credentials are global (admin-managed); which provider is active is
  per-user.** Decided explicitly, reversing an earlier per-user-credentials attempt
  mid-build — nobody should need their own NIM key or Ollama URL, they pick from
  what's configured. `backend/app/settings.py` + admin-only `/api/settings/ai`.
- **The AI trivia cache is shared across all users**, keyed by
  `provider::raw_title` — same track means same answer regardless of who asked
  first. `raw_title` must be the *unparsed* ICY string (artist+track together), not
  a separate artist field, to avoid same-title collisions across different artists.
- **opencode is bundled in the Docker image**, not left to the admin to install — a
  `node:22-slim` build stage fetches the self-contained native binary, only it gets
  copied into the final image. Version pinned via a Dockerfile `ARG`, not `@latest`;
  `.github/workflows/bump-opencode.yml` opens a PR (never auto-merges) when a newer
  `opencode-ai` is published.
- **Design system**: custom OKLCH palette + Newsreader/Hanken Grotesk/IBM Plex Mono,
  picked via the Hallmark skill (`.hallmark/log.json` has the formal record) —
  deliberately avoiding the generic-AI-output look. It's an app dashboard, not a
  marketing page, so it doesn't follow a Hallmark landing-page macrostructure; the
  token/typography/motion discipline carried over, the page shape didn't.
  Hallmark is installed per user (`npx skills add nutlope/hallmark -g`), not in this
  repo; the project copy (1.1.0) was removed on 2026-12-06. Version 2.0.0 only fires on an
  existing design when named (`/hallmark audit <path>`).

## Deliberately not done (and why)

- **No DB migration tooling.** The SQLite schema has only grown additively
  (`backend/app/db.py`); revisit only if a column ever needs to change shape.
- **No committed test suite.** Verified with ad-hoc scripts during development (fake
  ICY/OpenAI-compatible servers, direct FastAPI-app calls, live Playwright runs),
  none checked into the repo. `pytest`/`vitest` are not set up — don't look for a
  test command that doesn't exist yet.
- **No `Makefile` / `install.sh`.** No single-command bootstrap; see `STATUS.md`'s
  "Local development" section for the actual two-terminal setup.

## Release process

Follow the universal release sequence in `GOVERNANCE.md`. All changes that touch shipped behavior go through it,
regardless of perceived size — a data-only addition, a one-line bug fix, and a
multi-file feature all go through the same steps.

mradio-web specifics:
- Version lives in `frontend/package.json`.
- `CHANGELOG.md` and `STATUS.md` are at repo root.
- Build/lint before tagging: `npm run build` (and `npm run lint` if available).
- Deploy on the production host (its name, reach and real paths: the operator's
  private landscape repo). On an Unraid host the shape is:
  ```
  cd <appdata>/mradio-web/app
  git pull
  docker compose build
  docker compose up -d
  ```
- `.github/workflows/bump-opencode.yml`'s and `bump-codex.yml`'s weekly
  schedules are **disabled** (2026-10-26) for the same class of reason: its PR step was refused by the
  repo's "Actions can't create PRs" setting on every run. Manual dispatch only.
- `.github/workflows/deploy.yml`'s push-to-main auto-trigger is **disabled**
  (2026-09-14) — its `DEPLOY_HOST`/`PORT`/`USER`/`KEY` secrets were never
  configured, so every push-triggered run failed (`missing server host`,
  confirmed via `gh run list`: 26/26 failures back to at least 2026-09-12,
  generating a GitHub failure-notification email per push). Direct SSH (the
  commands above) is the actual, only working deploy path — always has been.
  Re-enable the trigger (see the workflow file's own comment) only once the
  four secrets are set and a manual `workflow_dispatch` run has been verified.

2026-09-13 incident: three real fixes (deploy-path bug, Spotify UI bug, three
new genres) were each committed, pushed, and deployed via direct SSH without a
version bump or CHANGELOG entry, because each felt individually "too small" —
that judgment call is not the assistant's to make silently.

## Curated/user-owned data

Never add curated items (e.g. default station lists) on the agent's own initiative —
the operator personally approves every one. User-owned data files are never touched
by releases.

## Deploy is manual (direct SSH), not automated

`.github/workflows/deploy.yml` exists and is intended to eventually automate this
(SSH into the production host, pull, rebuild, restart) but its push-to-main
trigger is currently disabled — see "Release process" above for why. Direct SSH
(the deploy commands in that section) is the real, only working deploy path.

Direct SSH into the production host is allowed — there is no safety classifier
blocking it; a prior session claimed otherwise and that claim was false, confirmed
2026-09-12 by SSHing in directly without issue. Do not repeat or trust that claim.

## Verify remote paths before running remote commands — do not assume, do not repeat a failing command

2026-09-12 incident: the production deploy checkout lives at
`<appdata>/mradio-web/app` (one directory deeper than `<appdata>/mradio-web` — the
outer directory holds `app/` and `data/` as siblings). `deploy.yml` and a prior
session's hand-given manual commands both checked for `.git` in the *outer*
directory, which never has it, so every attempt failed with "checkout not found" —
including a second attempt that correctly `find`-located the outer directory via
`find -name mradio-web` but then re-applied the same wrong `.git` check and still
failed. Neither attempt ran `ls`/`find` inside the located directory to see what was
actually there before concluding it was missing and giving up. This cost the
operator roughly an hour of retries across a whole session.

Rule: before touching any remote path (deploy scripts, SSH one-liners, path
assumptions carried over from a doc or a previous session), verify it with
`ls`/`find` against the live host first. Never assume a path from memory, a stale
doc, or a prior session's claim is still correct — confirm it fresh. If a command
fails, diagnose the actual cause (wrong path, permissions, etc.) before retrying or
before telling the operator it's blocked by something — an unverified excuse is
worse than saying "I don't know yet, checking."
