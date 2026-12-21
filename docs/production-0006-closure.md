# Production closure for revision 0006

Production serves the analyzer release at commit `30c8b9ecd5fcd7155e0fc0a7a8ea95404f3bd3a6`. The Render backend and Cloudflare Pages frontend both deployed this exact commit. The public application uses Local Evidence Mode.

- [Production site](https://impacttrace-ai.pages.dev/)
- [Backend readiness](https://impacttrace-ai.onrender.com/ready)
- [Production commit CI](https://github.com/sasipaidala/ImpactTrace-AI/actions/runs/50723303348)

## Migration and recovery

The operator verified the direct Neon owner connection with certificate and hostname validation. Neon recorded a manual production snapshot on December 20, 2026 at 20:18:41 UTC. The Windows-account-encrypted logical backup captured at 20:20:20 UTC restored on isolated PostgreSQL with matching row counts across all 20 existing tables. The restored database also passed the rehearsed `0005` to `0006` migration and effective grant checks.

During the approved API maintenance window, the migration guard detected normal expiration of three demo accounts. A comparison with the isolated restored backup confirmed that all non-demo users, repositories, snapshots, source-file identities, and reports were still present. The reconciled migration preserved all 20 existing table counts and applied only the documented consent and quota table grants. Production was independently read back at `0006` with zero orphan snapshots, orphan sources, or unvalidated foreign keys.

The application rollback checkpoint remains `6ec52d5af92dfe61cf8b7fccfba9093290098112` on `fix/production-github-rate-limit`. Its startup requires revision `0005`. Keep `0006` in service during a forward repair. An in-place production restore or downgrade requires separate approval and a fresh recovery review. [Neon restore procedure](https://neon.com/docs/postgres/backup-restore/branch-restore)

## Hosted acceptance

| Repository | Pinned revision | Files | Components | Relationships |
| --- | --- | ---: | ---: | ---: |
| HireTrack AI | `5ac3dfe90214ffc591fa5ba11e697245af20b198` | 47 | 386 | 615 |
| QR Code and Digital Business Card Generator | `6a99e4a9f13ceba64fc60ce76e0d5439610e2aab` | 69 | 469 | 930 |
| TaskFlow | `90534213e8d6f1ed7881a2f758a3baf0e3a021a1` | 22 | 81 | 74 |

The three fresh analyses matched staging, persisted, and returned the same snapshot on repeat import. HireTrack exposed both application routes and cited import and call evidence at the correct source lines. QR's impact analysis found 27 direct and 25 indirect dependents. Its architecture PDF downloaded and remained available after reload. Production logs recorded authenticated GitHub traffic and no unexpected errors during this test window.

The landing page and readiness returned `200`. The direct protected backend route returned `403`. Anonymous same-origin repository and AI requests returned `401`. An isolated public demo session entered, loaded the fixture, refreshed securely, signed out, and rejected the revoked session. An existing developer session also refreshed. Fresh developer password sign-in and complete production email recovery are separate acceptance checks.

## Disabling Gemini

In the affected Render backend service, open Environment and set `ENABLE_AI=false` and `GEMINI_SEMANTIC_VERIFIED=false`. Apply the settings to the exact live approved commit. Verify readiness and the Gemini access panel's Local Evidence Mode, then test a static workspace and the public demo. Leave the database, snapshots, and GitHub settings intact. If the key is compromised, revoke the affected key in AI Studio and follow the rotation procedure before reactivation.

Production approval applies to a restricted pilot after staged acceptance, provider eligibility, and explicit account consent. The account allowlist and country filter remain server-only. [Gemini rollout and model policy](gemini-runtime.md)

