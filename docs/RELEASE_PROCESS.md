# Release process

How a change gets from an idea to the live map.

## Rules

- The live map is the repository root (production V29.17 since 29 Dec 2026; the previous V29.16 is kept in the project folder as `releases/prod_v29_16.zip`). It is not changed without Stefan's explicit go-ahead.
- Every change is built as a test folder first, for example `V29.9-candidate/`, reachable at `https://steevensk.github.io/slovakia-traffic-map/V29.9-candidate/`.
- The five traffic data files change only when a data change has been asked for.
- Colour bands, colours and the heavy-vehicle adjustment change only with Stefan's approval.
- The changelog records a version only after Stefan accepts it.

## Steps

1. **Build** the candidate in its own folder.
2. **Test automatically**, in the candidate folder:
   - `python3 tools/check_data.py` (data checksums match the manifest)
   - `python3 tools/check_geometry.py` (road lines match their official length)
   - `node tests/ratings_test.mjs` (ratings agree with production logic)
   - `python3 tests/smoke_test.py` (browser checks)
   - `python3 tests/loading_test.py` (loading, links, errors, security policy; since V29.6)
   - `node tests/languages_test.mjs` (every text exists in all languages; since V29.10)
   - `python3 tests/readability_test.py` (contrast, text size, keyboard, labels that fit; since V29.10)
   - `python3 tests/routes_test.py` (cycling routes; since V29.13)
   - `python3 tests/estimates_test.py` (roads that are probably not busy; since V29.16)
   The GitHub workflow "Test and publish map" runs the same for production and the candidate on every pull request and every push to `main`. It publishes the site only if all tests pass. This needs Settings > Pages > Source set to "GitHub Actions"; with "Deploy from a branch" GitHub publishes without waiting for the tests.
   For a new candidate, change the folder name in the workflow (test list and public files).
3. **Push** the folder to the repository (only with Stefan's approval).
4. **Review** by Stefan on desktop and phone.
5. **Promote** after Stefan accepts:
   - Copy the candidate's files to the repository root, replacing the old ones. Put `og-image.png` at the root.
   - Copy the previous root into `releases/` in the project folder as the rollback copy.
   - Add the version to the changelog.
   - Check the Blogger embed still loads.
6. **Roll back** if needed by restoring the previous release folder to the root.
