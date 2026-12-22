# Release process

How a change gets from an idea to the live map.

## Rules

- The live map is the repository root (production V29.3 since 22 Dec 2026; the previous V29.1 is kept in the project folder under `releases/prod_v29_1/`). It is not changed without Stefan's explicit go-ahead.
- Every change is built as a test folder first, for example `V29.3-candidate/`, reachable at `https://steevensk.github.io/slovakia-traffic-map/V29.3-candidate/`.
- The five traffic data files change only when a data change has been asked for.
- Colour bands, colours and the heavy-vehicle adjustment change only with Stefan's approval.
- The changelog records a version only after Stefan accepts it.

## Steps

1. **Build** the candidate in its own folder.
2. **Test automatically.** For the V29.3 layout:
   - `python3 tools/check_data.py` (data checksums match the manifest)
   - `node tests/ratings_test.mjs` (ratings agree with production logic)
   - `python3 tests/smoke_test.py` (69 browser checks)
   The GitHub workflow "Test map candidate" runs the same on every push that touches the folder.
3. **Push** the folder to the repository (only with Stefan's approval).
4. **Review** by Stefan on desktop and phone.
5. **Promote** after Stefan accepts:
   - Copy the candidate's files to the repository root, replacing the old ones. Put `og-image.png` at the root.
   - Copy the previous root into `releases/` in the project folder as the rollback copy.
   - Add the version to the changelog.
   - Check the Blogger embed still loads.
6. **Roll back** if needed by restoring the previous release folder to the root.
