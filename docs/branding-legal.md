# Branding & legal notes

Rules and context for naming, labelling, and distributing this project. **Not legal advice** — when in doubt, ask before shipping publicly.

## The facts

| Item | Status |
| --- | --- |
| Upstream code (`omacom/omarchy`, `omacom/omarchy-iso`) | **MIT license** — forking, modifying, and redistributing is permitted, including commercially, with attribution |
| "Omarchy" name/logo | **Pending trademark** — "Omarchy is a pending trademark. All rights reserved." (<https://omarchy.org/brand/>) |
| Brand assets (wordmark, logo, OMA logo) | Published for use, but the trademark notice applies; no formal permissive license text published on the brand page |
| Partnership contact | <foundation@omarchy.org> |

## Our commitments (non-negotiable, per `AGENTS.md`)

1. **Always "unofficial".** ISO metadata, README, release notes, website copy, and boot menus must clearly describe this as an **unofficial community project** built on Omarchy. Never imply endorsement or affiliation.
2. **No upstream logos/wordmarks in our branding.** Don't ship the Omarchy wordmark/logo as *our* product identity, and don't use them in ISO metadata (e.g. `iso_publisher`). Plain-text reference like "Omarchy Live (unofficial)" is fine to describe what it is.
3. **Keep the name descriptive.** "Omarchy Live" is a descriptive working title for an unofficial live edition. If counsel/community feedback suggests confusion, be ready to rename (open question in `PLAN.md`; resolve before first public release).
4. **Preserve MIT attribution.** Ship upstream's `LICENSE`, note our modifications, and credit Omarchy, `omarchy-iso`, and Arch `archiso` in the README and ISO documentation.
5. **Don't strip provenance.** Keep upstream copyright headers in modified files; add ours alongside.
6. **Be a good citizen.** Support requests for our ISO go to *us*, not upstream; we don't file our bugs on upstream's tracker as though they were theirs.

## Concrete metadata guidance

Implemented in `configs/profiledef.sh` (live branch), 2026-09-27; a stock build keeps upstream's values.

| Field | Value (live builds) |
| --- | --- |
| `iso_name` | `omarchy` (upstream base); the release artifact is renamed to `…-live.iso` by `bin/omarchy-iso-make`, so the name is not doubled |
| `iso_label` | `OMARCHY_LIVE_YYYYMM` |
| `iso_publisher` | `Omarchy Live (unofficial community project)` |
| `iso_application` | `Omarchy Live (unofficial)` |
| README/title | "Omarchy Live" + prominent unofficial disclaimer (already in `README.md`) |
| Boot menu title | `Omarchy Live — Desktop` / `Omarchy Installer` |

## Distribution questions to settle before M6

- Where the ISO is hosted (GitHub Releases is fine; a project domain is nicer).
- Whether to sign releases (upstream signs via a 1Password-managed key; our policy is open — see `PLAN.md` Phase 4).
- A short FAQ line for "Is this official?" — answer: no, community project, here's the upstream links.
- If the project grows: a courtesy heads-up to the Omarchy foundation (they may be supportive or have requests; asking costs nothing and buys goodwill).

## Attribution template (for release notes / ISO docs)

> Omarchy Live is an unofficial, community-built live edition of Omarchy. Omarchy is created by DHH and contributors at <https://omarchy.org>; its ISO builder is <https://github.com/omacom/omarchy-iso>. This project is built on their MIT-licensed work with modifications. It is not affiliated with or endorsed by Omarchy or Omacom.
