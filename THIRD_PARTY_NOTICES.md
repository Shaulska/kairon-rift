# Third-Party Notices

## Caveman concise-response skill

- Project: [JuliusBrussee/caveman](https://github.com/JuliusBrussee/caveman)
- Source revision: [41d4d9afb04a62a4ced3285326998b44895493b1](https://github.com/JuliusBrussee/caveman/commit/41d4d9afb04a62a4ced3285326998b44895493b1)
- Retrieved: 2026-11-30
- Imported source file: `skills/caveman/SKILL.md`
- Repository location: [.agents/skills/caveman/SKILL.md](.agents/skills/caveman/SKILL.md)
- Upstream skill content: unchanged.
- Copyright: 2026 Julius Brussee.
- License: [Apache License 2.0](.agents/skills/caveman/LICENSE). Upstream [NOTICE](.agents/skills/caveman/NOTICE) and the retained [legacy MIT notice](.agents/skills/caveman/LICENSE-MIT) accompany this copy.

Only the concise-response skill and its license notices are included. The upstream desktop app, installer, proxy, runtime compression, model routing, hooks, and other skills are not included in this setup. The upstream NOTICE describes that larger distribution; those runtime components are not dependencies of Kairon Rift.

The skill explicitly preserves code and persisted artifacts. It is not evidence that input context was compressed or project costs were reduced. Those effects require separate measurements.

These notices apply to the identified third-party files. First-party Kairon Rift source code is licensed under the GNU Affero General Public License v3.0 (`AGPL-3.0-only`); see [LICENSE](LICENSE) and [NOTICE](NOTICE) (copyright `Mykola Shaulskyi`). No license to restricted match data, private team materials, game assets, or third-party trademarks is implied.

## Local web typography

The web client bundles self-hosted fonts for Kairon Rift Visual System v1.1 at build time:

- **Kairon Rift Heading** (`frontend/src/design/v1.1/KaironRift-Heading-Bold.woff2`, `KaironRift-Heading-Medium.woff2`): First-party owner-authored display typeface (`Copyright (c) 2026-2027 Mykola Shaulskyi`), cleared by the owner for bundling and public release with Kairon Rift.
- **Plus Jakarta Sans** (`@fontsource-variable/plus-jakarta-sans` `5.3.1`, Latin and Latin Extended variable subsets): Licensed under SIL Open Font License 1.1. [Plus Jakarta Sans](frontend/public/licenses/plus-jakarta-sans.txt)
- **IBM Plex Mono** (`@fontsource/ibm-plex-mono` `5.3.0`, Latin Regular 400 and Medium 500 subsets): Licensed under SIL Open Font License 1.1. [IBM Plex Mono](frontend/public/licenses/ibm-plex-mono.txt)

Package integrity values are pinned in the frontend lockfile, and each Fontsource package's complete copyright and license text accompanies the distribution. Legacy Tactical Clarity v0.4 Google Font packages (`Poppins`, `Space Grotesk`, `Inter`) were removed in the v1.1 visual system upgrade.

## First-party brand marks and custom icon set

- **Kairon Rift mark & 46 custom SVG/React icons** (`frontend/public/brand/v1.1/kairon-rift-mark.svg`, `frontend/src/components/icons/`): First-party owner-authored Visual System v1.1 vector assets (`Copyright (c) 2026-2027 Mykola Shaulskyi`). Source code is licensed under `AGPL-3.0-only`; trademarks, brand names, and visual marks remain reserved by the owner (see [NOTICE](NOTICE)).

## Riot Data Dragon

Champion names and portraits in the preparation catalog come from Riot Games' versioned, base-game Data Dragon service. The client serves the locally cached art with the application legal notice. Product registration/audit, event permission and public-demo clearance remain unverified. The repository omits downloaded art collections. [Data Dragon documentation](https://developer.riotgames.com/docs/lol#data-dragon) · [Riot general policies](https://developer.riotgames.com/policies/general)
