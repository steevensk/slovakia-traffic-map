Traffic map v29 - cleaned deployment package
Date: 2026-12-13

Runtime files only. Historical QA/debug/recovery files were intentionally removed from this deployment package; they remain preserved in earlier release archives.

Included country layers:
- Slovakia: SSC CSD 2022/2023, cycling-relevant road scope
- Hungary: Magyar Kozut 2024, cycling-relevant road scope
- Poland South: GPR 2025, validated geometry subset
- Czechia: CSD 2025, four-region validated preview
- Austria: Burgenland 2025 pilot, GIP 26.04 geometry/cycling

Cycling scope rule:
Motorways and expressways are excluded at source-normalization stage.

Austria/Burgenland status:
- Official 2025 B/L permanent-counter daily averages
- 73/74 counters matched to GIP kilometre references in pilot processing
- No heavy-vehicle counts in the currently used Burgenland publication, therefore no heavy-vehicle severity adjustment
- GIP cycling infrastructure shown separately from motor-traffic severity
- Two known QA cases remain: single-counter road extent and very closely spaced counters

Open index.html through the same hosting method used for prior releases. Local file:// use may be restricted by browser fetch/CORS rules.
