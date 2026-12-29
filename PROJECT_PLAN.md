# Project Plan – Smart Mirror AI Virtual Trial Room

## Product

A portrait touchscreen kiosk for clothing stores, showrooms and tailors:
1. The customer takes one full-body photo.
2. They choose a garment, then its colour or design, and optionally a fabric from the store's real swatches.
3. A real AI virtual try-on model generates a photo of **that customer** wearing it.
4. They compare it with the original, try more looks, and take results home via an expiring QR link.

Store staff manage the catalogue, fabrics, branding and kiosk settings in an admin panel.

This replaces the earlier 3D-avatar prototype, which was terminated on 2026-12-21 and archived in
`archive/legacy-3d-avatar-2026-12-21/`. Do not reintroduce a 3D-avatar-first approach.

## Scope

| In scope (prototype) | Out of scope (later) |
|---|---|
| 8-screen kiosk flow, camera and upload | Payments, POS or inventory integration |
| Real AI inference (local Leffa; FASHN optional) | Multi-store tenancy UI (the data model has `store_id`) |
| Fabric re-texturing before inference | Fine-tuned ethnic-wear model |
| QR sharing with expiry, revocation and self-delete | Customer accounts, email or SMS delivery |
| Admin: categories, garments, variants, fabrics, branding, health | Analytics dashboards |
| SQLite (PostgreSQL-ready) | Cloud deployment and HTTPS termination |

## Stages

| # | Stage | Status |
|---|---|---|
| 1 | Audit, backup, termination of the 3D implementation | Done |
| 2 | Backend foundation: config, DB, sessions, storage, security | Done |
| 3 | Customer kiosk: all 8 screens, camera, catalogue, fabric | Done |
| 4 | AI integration: model evaluation, adapter layer, Leffa worker, real inference | See TASK_TRACKER.md |
| 5 | Results and sharing: compare, QR, secure retrieval | Done |
| 6 | Store administration | Done |
| 7 | Testing and documentation | See TEST_REPORT.md |

Status details and evidence: TASK_TRACKER.md and TEST_REPORT.md.
