# Data sources and licensing

This page lists every dataset and service the map uses, what we know about its terms, and what is still to check.
Items marked **To check** have not been confirmed against the publisher's own terms. Do not treat them as cleared.

## Traffic counts

| Country | Publisher | Dataset | Year in map | Terms | Status |
|---|---|---|---|---|---|
| Slovakia | Slovenská správa ciest (SSC) | Celoštátne sčítanie dopravy, section shapefile `shp_su_intenzity` | 2022/2023 | Published openly by SSC | **To check**: written licence or reuse statement |
| Hungary | Magyar Közút Nonprofit Zrt. | Országos közúti keresztmetszeti forgalom (yearly PDF; 2025 edition published Oct 2026) | 2025 | Published openly | **To check**: reuse terms |
| Poland | GDDKiA | Generalny Pomiar Ruchu (GPR) 2025, xlsx and DK section shapefile (five voivodeships, Dolnośląskie since V29.15) | 2025 | Published openly | **To check**: reuse terms |
| Czechia | ŘSD ČR | Celostátní sčítání dopravy (CSD) 2025, V2 xlsx (all 13 regions in the workbook used) | 2025 | Published openly | **To check**: reuse terms |
| Czechia (section positions) | ŘSD ČR | Census map scitani.rsd.cz, 2020 section lines (simplified), used for section ends only | 2020 | Public web map; no reuse terms stated | Credit "ŘSD ČR"; **to check**: reuse terms |
| Austria (Lower Austria, busy roads without a counter) | EU Environmental Noise Directive data, major roads (Umweltbundesamt / BMK) | MajorRoadSource.gpkg, annual traffic flow | not stated | CC BY 4.0 via data.gv.at | Credit "Umweltbundesamt" (EU noise mapping) |
| Austria (Lower Austria) | Amt der NÖ Landesregierung, Abteilung Landesstraßenplanung | Permanent counters JDTV 2025 (xlsx) and 2016–2025 PDFs | 2025 | CC BY 4.0 on data.gv.at (dataset 25be09e4…, 2019 edition there; 2025 files assumed same terms) | Credit "Land Niederösterreich" |
| Austria (Burgenland) | Amt der Burgenländischen Landesregierung | Dauerzählstellen und Zählabschnitte, OGD list 2008–2023 (xlsx) | latest per section, mostly 2023 | CC BY 4.0 on data.gv.at (dataset 3869e9c2…) | Credit "Land Burgenland" |
| Austria (Salzburg) | Land Salzburg, Landesbaudirektion | Verkehrsstärken 2025 (PDF, September 2026) | 2025 | Published openly; the PDF states no licence | Credit "Land Salzburg"; **to check**: reuse terms |
| Austria (Carinthia, since V29.17) | Amt der Kärntner Landesregierung, Abteilung 9 | Verkehrsdaten 2024, Landesstraßen B and "L und LR" (two PDFs) | 2024 | Published openly; the sheet on handling the data (May 2023) names no licence and asks for careful interpretation | Credit "Land Kärnten"; **to ask** (Stefan decided on 29 December 2026 to go live before the answer): reuse on the map |
| Austria (Tyrol, since V29.17) | Land Tirol | Automatische Straßenverkehrszählung, Jahresbericht Tirol 2025 (PDF); hourly counts October 2025 to September 2026 (xlsx) for 9 counters | 2025 | Published openly; no terms stated | Credit "Land Tirol"; **to ask** (Stefan decided on 29 December 2026 to go live before the answer): reuse terms |
| Austria (Vorarlberg, parts of Upper Austria and Styria, since V29.17) | BMIMI (transport ministry) | Straßenverkehrszählung 2020, table part of the national report (xlsx) | 2020 | Site imprint: free non-commercial use of unchanged content with "BMIMI" as source; changed versions need written approval | Credit "BMIMI"; **to ask** (Stefan decided on 29 December 2026 to go live before the answer): whether drawing the values on a map needs approval |

The map credits each publisher by name in its attribution line and in the About panel. Keep that wording when data changes.

## Geometry

| Source | Used for | Licence | Obligations |
|---|---|---|---|
| OpenStreetMap contributors | Road lines in HU, PL (regional roads), CZ; cycling routes and their surface (since V29.13); the estimate "Probably not busy" with its lines, SK and CZ (since V29.16), AT and PL (since V29.17) | ODbL 1.0 | Show "© OpenStreetMap contributors" with a link; derived databases stay under ODbL |
| GIP.at (Graphenintegrations-Plattform) | Road lines in Austria; Austrian cycling routes and their surface (since V29.13) | CC BY 4.0 | Credit "GIP.at" |
| Land Salzburg, KM-Tafeln Landesstraßen (data.gv.at) | Positions of the Salzburg counters and road lines | Open data on data.gv.at; the catalogue record names no licence (**to check**) | Credit "Land Salzburg" |
| SSC shapefile | Road lines in Slovakia | As SSC above | As SSC above |
| GDDKiA DK shapefile `2025_DK_OdcPom_Web` | Road lines for Polish national roads | As GDDKiA above | As GDDKiA above |

Because parts of the five GeoJSON files are derived from OpenStreetMap, the files themselves fall under ODbL. Keep the attribution in the map and in any download of the data.

## Services called from the browser

| Service | Use | Policy to respect |
|---|---|---|
| OpenStreetMap tile servers / chosen base map provider | Background tiles | Tile usage policy: attribution, no heavy or bulk use. A busy public site should move to a commercial or self-hosted tile provider. |
| Nominatim (nominatim.openstreetmap.org) | Town search | Max 1 request per second, no autocomplete-as-you-type, valid referer. The map only searches on submit. |
| Leaflet 1.9.4 | Map library | BSD-2-Clause, bundled under `vendor/leaflet/` with its LICENSE |

## What we do not do

- No Overpass API calls from the map or the build scripts.
- No attributes are invented. A section without a published count is hidden, not estimated.
