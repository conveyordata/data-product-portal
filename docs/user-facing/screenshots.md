# Docs screenshots

Each screenshot of a portal page in the docs and the root README shows it with the sample data (`backend/sample_data.sql`), opened as John without OIDC, at 1280×720 with a device scale of 2. When you change one of these pages, take its screenshot again and replace the image. The `screenshot` skill takes full-page shots at scale 1, so write a short Playwright script as its "States the URL cannot reach" section describes, with that viewport, scale, crop and clicks.

| Image | Page | What to show |
| --- | --- | --- |
| `images/homepage.png` | `/` | Full screen |
| `docs/user-facing/docs/user-guide/img/create-data-product.png` | `/studio/new` | Content area without the sidebar |
| `docs/user-facing/docs/user-guide/img/data-product-detail.png` | `/studio/138d83af-7a12-4037-85e7-fab3383593f2` | Full screen |
| `docs/user-facing/docs/user-guide/img/technical-asset-modal.png` | `/studio/da9e4ef1-48d5-4f3d-9094-100d3abc64b5/technical-assets/new` | Content area without the sidebar |
| `docs/user-facing/docs/user-guide/img/output-port-modal.png` | `/studio/da9e4ef1-48d5-4f3d-9094-100d3abc64b5?tab=outputs` | Click Add Output Port, only the dialog |
| `docs/user-facing/docs/user-guide/img/linking-assets-to-output-ports.png` | `/studio/da9e4ef1-48d5-4f3d-9094-100d3abc64b5?tab=outputs` | At 1600×900, click Link Technical Assets on the Access mode example card, full screen |
| `docs/user-facing/docs/user-guide/img/linking-output-input-port.png` | `/studio/b976c1af-2199-420b-8e70-76b7ea4119ad?tab=inputs` | Full screen |
| `docs/user-facing/docs/concepts/img/data-product.png` | `/studio/86b74246-734f-4cea-a984-3dd0d27fc565` | Only the header with name, status and description |
| `docs/user-facing/docs/concepts/img/explorer-view.png` | `/studio/138d83af-7a12-4037-85e7-fab3383593f2?tab=explorer` | Only the graph |
| `docs/user-facing/docs/concepts/img/exploration.png` | `/studio/exploration/de0b6035-83b8-4fc5-8334-d8f66e742281` | Only the header |
| `docs/user-facing/docs/concepts/img/output-port.png` | `/marketplace/138d83af-7a12-4037-85e7-fab3383593f2/datasets/811cd818-3b0d-437a-96bd-f29cbb3449d2` | Only the header |
| `docs/user-facing/docs/developer-guide/img/usage.png` | `/studio/86b74246-734f-4cea-a984-3dd0d27fc565/output-port/3d27da13-0534-4bf0-a2a1-54679ed01180?tab=usage` | Scrolled to the tabs and both charts, without the sidebar and the empty right side |
| `docs/user-facing/docs/developer-guide/img/data-quality-status.png` | `/marketplace/86b74246-734f-4cea-a984-3dd0d27fc565/datasets/3d27da13-0534-4bf0-a2a1-54679ed01180` | Full screen |
| `docs/user-facing/docs/developer-guide/img/rbac.png` | `/settings?tab=roles` | As admin, the Data Product roles tab, full screen, not scrolled |
