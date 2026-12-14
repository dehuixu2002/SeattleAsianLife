# AI assistance disclosure

## PR #37 web foundation reviews and remediations

OpenAI Codex and Antigravity AI assisted with implementing, reviewing, and remediating `feature/web-foundation` ([PR #37](https://github.com/dehuixu2002/SeattleAsianLife/pull/37)). AI tools inspected React and REST/Python contracts, verified GitHub Actions CI and pull-request history via GitHub CLI, implemented explicit-`null` JSON validation compatibility, input validation/debounce hardening, Vite proxy and isolated headless Chrome verification against a controlled temporary HTTP server, and updated tests and handoff documentation. Representative serialized outputs from `src/SeattleAsianLife/` and synthetic fixtures in `tests/fixtures/` were used to verify contract parity.

The project owner directed requirements, workstream boundaries, and final review decisions. Automated checks, Vitest, Pytest, Ruff, Vite dev/preview proxy checks, and isolated headless Chrome runs exercised synthetic data and a controlled HTTP server rather than live production endpoints. Human PR review, `feature/api` FastAPI integration, Parking V2 data fusion, and formal four-member confirmation of Architecture V2 (`TASK-ARCH-01`) remain separate required steps.

## Integrated guide and course materials

ChatGPT helped prepare the synthetic technology comparison, its reference data
and presentation drafts. Codex recovered the project archive, formatted the runner
and reran all three implementations against the expected CSV. Coding agents also
assisted with public-source review, curation rules, API validation, privacy changes,
the React interface, regression tests, English search screenshots and final slides.
The recorded comparison concerns fixture correctness only. Real inspection links
require establishment evidence independent of the model.

A visitor can use the guide without an AI provider. Supported two-start questions
are parsed in the browser. The optional online classifier requires confirmation
and can supply only an allowed category or cuisine. Results and distances come
from local records and deterministic calculations.
