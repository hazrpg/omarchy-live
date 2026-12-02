# Branding & legal notes

Rules and context for naming, labelling, distributing, and (eventually) funding this project. **Not legal advice** — when in doubt, ask before shipping publicly. Facts below were checked 2026-12-02 against the sources cited.

## The facts

| Item | Status |
| --- | --- |
| Upstream code (`omacom/omarchy`, `omacom/omarchy-iso`) | **MIT license** — forking, modifying, and redistributing is permitted, including commercially, with attribution |
| "Omarchy" name | **Registered US trademark** — `OMARCHY`, US Reg. No. **8250209** (serial 99322411; filed 2025-08-06; registered **2026-05-12**), International Class 9 (downloadable operating-system software). Original registrant **37signals LLC**; **assignment to the Omacom Foundation recorded 2026-10-28**, which is now owner of record. Madrid international registration **IR 1879867** designates Canada, the EU, and the **UK**. Source: <https://tsdr.uspto.gov/statusview/sn99322411> |
| Brand page wording | <https://omarchy.org/brand/> still says "pending trademark". **That wording is stale** — the registration issued 2026-05-12. Treat the mark as **registered**. |
| Trademark owner | **Omacom Foundation** (assignment recorded 2026-10-28; originally filed and registered to 37signals LLC). <https://omarchy.org/foundation/> describes the Foundation as the nonprofit funding Omarchy's development and points partnership enquiries at <foundation@omarchy.org>. Name the Foundation as owner and 37signals as incubator/original registrant when crediting. |
| Brand assets (wordmark, logo, OMA logo) | Published for download, but the trademark notice applies; no permissive license text is published. We do **not** ship them (see commitments). |
| Merchandise | **Reserved.** Official merch is sold by 37signals at <https://supply.37signals.com/collections/omarchy>. Don't make or sell merch under the name. |
| Written naming guidance | <https://omarchy.org/meetups/> is the only published guidance: use the name responsibly; community-run; no profiteering; disclose sponsors; "Omarchy Copenhagen" is fine; don't imply you are Omarchy, the Omacom Foundation, or an authorised representative. |
| Closest precedent | DHH's **Ruby on Rails trademark policy** (<https://rubyonrails.org/trademarks>): using the mark **as part of a project name** is allowed when it doesn't imply endorsement, **provided a disclaimer appears on the project's primary homepage**. Merchandise, and logo-on-cover use, need permission. Permission requests go to the foundation. |
| Enforcement history | One known case — `omarchy.net`, an impersonating fan clone — was taken down. Disclaimed community projects using the name in names/domains have **not** been challenged; two community projects (the plugin marketplace and the "aether" theming tool) were **adopted into the official GitHub org** rather than shut down. |
| Contacts | Partnerships/legal: <foundation@omarchy.org>. Foundation patron/funding: <david@omarchy.org>. |

## Our commitments (non-negotiable, per `AGENTS.md`)

1. **Always "unofficial".** ISO metadata, README, release notes, website copy, and boot menus must clearly describe this as an **unofficial community project** built on Omarchy. Never imply endorsement or affiliation.
2. **No upstream logos/wordmarks in our branding.** Don't ship the Omarchy wordmark/logo as *our* product identity, and don't use them in ISO metadata (e.g. `iso_publisher`). Plain-text reference like "Omarchy Live (unofficial)" is fine to describe what it is.
3. **Keep the name descriptive.** "Omarchy Live" is a descriptive working title ("a live edition of Omarchy"), the same tolerant pattern as the many community `omarchy-<name>` plugins. If counsel or community feedback suggests confusion, be ready to rename (open question in `PLAN.md`; resolve before first public release).
4. **Preserve MIT attribution.** Ship upstream's `LICENSE`, note our modifications, and credit Omarchy/DHH, the Omacom Foundation, 37signals LLC, `omarchy-iso`, and Arch `archiso` in the README and ISO documentation.
5. **Don't strip provenance.** Keep upstream copyright headers in modified files; add ours alongside.
6. **Be a good citizen.** Support requests for our ISO go to *us*, not upstream; we don't file our bugs on upstream's tracker as though they were theirs.
7. **Carry the disclaimer everywhere it matters.** Every primary surface (README, project site, release notes, ISO docs) includes the identification-only disclaimer in the template below — this is the Rails-policy pattern that keeps descriptive use safe.
8. **No merchandise.** The mark covers Class 9 software and merch is explicitly reserved. No stickers, shirts, or mugs under the name.
9. **Funding stays donation-only.** Sponsorship/donations fund **our** labour and infrastructure (build disk, hosting, CI) — never a paywall. The ISO is always free to download. We never imply funds go to Omarchy, the Omacom Foundation, or 37signals, and we **disclose sponsors**. See "Funding posture" below.

## Concrete metadata guidance

Implemented in `configs/profiledef.sh` (live branch), 2026-09-27; a stock build keeps upstream's values.

| Field | Value (live builds) |
| --- | --- |
| `iso_name` | `omarchy` (upstream base); the release artifact is renamed to `…-live.iso` by `bin/omarchy-iso-make`, so the name is not doubled |
| `iso_label` | `OMARCHY_LIVE_YYYYMM` |
| `iso_publisher` | `Omarchy Live (unofficial community project)` |
| `iso_application` | `Omarchy Live (unofficial)` |
| README/title | "Omarchy Live" + prominent unofficial disclaimer (already in `README.md`; see note below) |
| Boot menu title | `Omarchy Live — Desktop` / `Omarchy Installer` |

> **Checked 2026-12-02:** the register shows the assignment to the Omacom Foundation; the brand page has not caught up. `README.md` now carries the registered-mark disclaimer, and `AGENTS.md` has no stale "pending" wording.

## Funding posture

If the project takes donations (GitHub Sponsors, Open Collective, Ko-fi, etc.), these rules apply:

- **Donations, not sales.** Support is for *maintaining an unofficial community build*. Nothing is sold; the ISO is never paywalled or gated behind a tier.
- **Scope of the ask.** Funds cover our own costs — build hardware/disk, hosting/bandwidth for the ISO, CI. Say so plainly.
- **No implied upstream funding.** Copy must not suggest that money reaches Omarchy, the Omacom Foundation, or 37signals. Point people who want to fund *Omarchy* at <https://omarchy.org/foundation/> instead.
- **Disclose sponsors.** Per the meetups guidance, any corporate sponsorship is disclosed and must not turn the project into a sales pitch.
- **No merch, no logo.** Funding tiers may offer recognition (name in credits, early builds) but not trademarked merchandise.

The registered mark, the reserved merch, the Rails precedent, and the "no profiteering" meetup rule all point the same way: **keep it free, keep it disclaimed, keep it clearly ours.**

## Distribution & release questions to settle before M6

- **Hosting.** GitHub Releases **cannot** carry the ISO — the per-file limit is 2 GiB and our image is ~6.2–8 GB. Releases host notes and `SHA256SUMS` only; the ISO itself needs an external host (project domain / object storage) plus a torrent or mirror. `stevepresley/omarchy-advanced-iso` and `28allday/omarchy-deck-iso` are precedents (the latter hosts at `iso.no-signal.uk`).
- **Signing.** Whether to sign releases (upstream signs via a 1Password-managed key; our policy is open — see `PLAN.md` Phase 4).
- **"Is this official?" FAQ line.** Answer: no — an unofficial community project; see the upstream links.
- **Courtesy heads-up.** Before the first public release, and again **before enabling any sponsorship**, send the Foundation a short note (they may be supportive or have naming/funding requests; asking costs nothing and buys goodwill). Address: <foundation@omarchy.org>.

## Templates

### Attribution (release notes / ISO docs)

> Omarchy Live is an unofficial, community-built live edition of Omarchy. Omarchy is created by DHH and contributors at <https://omarchy.org>; its ISO builder is <https://github.com/omacom/omarchy-iso>. This project is built on their MIT-licensed work with modifications. It is not affiliated with or endorsed by Omarchy, the Omacom Foundation, or 37signals.

### Required disclaimer (README footer / project homepage / release pages)

> Omarchy is a registered trademark of the Omacom Foundation (US Reg. No. 8250209, registered 2026-05-12, assigned from 37signals LLC on 2026-10-28). "Omarchy" is used here for identification purposes only and does not imply endorsement by or affiliation with the Omacom Foundation, 37signals LLC, or David Heinemeier Hansson. Omarchy Live is an unofficial, community-built live edition of Omarchy. The official project is <https://omarchy.org>.
