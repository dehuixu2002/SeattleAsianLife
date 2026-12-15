# SeattleAsianLife local deployment

Give your coding assistant the extracted archive directory and the instructions below.

Deploy dehuixu2002/SeattleAsianLife locally. Use the Git revision in REVISION.txt when supplied, or a checkout with support for sal-runtime-v1. Preserve local changes and any existing data. Use a fresh checkout if needed.

1. Copy the extracted data/processed/live directory to the same relative path under the repository root. Keep its contents together. Alternatively, set SEATTLEASIANLIFE_LIVE_BUNDLE to the absolute path of the extracted live directory.
2. Activate a Python 3.12 virtual environment and use Node 22. From the repository root, run the following commands, adapting the environment variable syntax for your shell.

```sh
python -m pip install -e '.[api]'
npm --prefix frontend ci
VITE_USE_MOCK_API=false VITE_API_BASE_URL='' npm --prefix frontend run build
python -m SeattleAsianLife.cli validate --require-ready
python -m SeattleAsianLife.cli coverage
python -m SeattleAsianLife.cli serve --port 8000
```

3. Stop on validation failure. Check the revision and re-extract the original archive before retrying. Choose a free local port if 8000 is already in use.
4. Open http://127.0.0.1:8000/ and verify /api/v1/ready and /api/v1/data-status. Confirm all eight sources loaded. Compare place and facility counts with report.json. Menu examples expire after 90 days, so compare current coverage with the build date before investigating a lower count.
5. Try “Vietnamese food between U District and UW”, select a place, check inspection history and nearby facilities. Report the revision, URL, counts and any failed checks.

Keep the bundle out of Git. Review DATA_SOURCES.md before sharing. The original curation and review files stay with the data maintainer. Local search works without credentials. Online classification requires separate server configuration and confirmation for each question.
