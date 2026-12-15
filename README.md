# Erer Research Lab — Evidence Desk (V7.1)

Independent, non-commercial onchain research publication and reproducible analysis workbench.

- **Live site:** [https://dogukanerer.github.io/erer-research-lab/](https://dogukanerer.github.io/erer-research-lab/)
- **Source repository:** [https://github.com/dogukanerer/erer-research-lab](https://github.com/dogukanerer/erer-research-lab)
- **Code & original prose license:** [MIT License](LICENSE)
- **Third-party dataset license:** Coin Metrics, Inc. Community Data — [CC BY-NC 4.0 (Non-Commercial)](DATA_LICENSE.md)
- **Security & CSP policy:** [SECURITY.md](SECURITY.md)

## Features (Evidence Desk V7.1)

1. **Research Questions** — Six entry prompts wired directly to canonical URL states.
2. **Period Compare** — Paired complete UTC window comparisons (`7`, `30`, `90`, `365` days or custom non-overlapping A/B ranges) across network activity and Ethereum token supply.
3. **Chart Library** — Eight preset analytical views with full keyboard inspection, dark/light themes, and URL state synchronization.
4. **Offline Evidence Pack ZIP + `reproduce.py`** — Client-side zero-dependency ZIP export containing `inputs.json`, `observations.csv`, `analysis.json`, `figure.svg`, `methodology.md`, `README.md`, `manifest.json` (SHA-256), and standalone stdlib `reproduce.py` (Python 3.11+).
5. **Metric Dictionary** — Canonical method and caveat definitions (`notes.html#dictionary`) synced with UI method links and command palette (`Ctrl/Cmd+K` or `/`).
6. **Saved Views** — Local browser-only view bookmarks (`erer.evidence.views.v1`) with rolling or fixed-date capture, rename, update, and delete.

## Immutable Research Preserved

- **Field Study 001 (17–23 May 2026 UTC):** `data/study.json` (SHA-256 `58dd3e0629a2389ddbb515e51ac26a562fda2796e8fb41aab1bf2bbb6d4cd8a3`) verified on every build via `python lab.py study`.
- **NextMove Archive:** 29 static files stored directly in `archive/nextmove/` and verified byte-for-byte on every build against `nextmove-hashes.json` (zero dependency on external Git branches).

## Automation, Idempotency & Staleness

- **Daily schedule:** GitHub Actions runs at `14:37 UTC` (`17:37 TRT`) via `.github/workflows/pages.yml`.
- **Idempotency (0 unnecessary API calls):** On `push` and default `workflow_dispatch`, if the live verified `release.json` + snapshots already cover `yesterday` UTC, `feed.py` and `supply.py` make **0** calls to Coin Metrics Community API and preserve the verified live snapshots. Set `force_refresh: true` in `workflow_dispatch` (or pass `--force`) to force an upstream check.
- **Fail-closed recovery & cold start:** Both `feed.py` and `supply.py` verify live `release.json` and snapshot SHA-256 hashes before publishing. On transient `5xx`/timeout/tamper errors, deployment halts fail-closed rather than rolling back to older git seeds. Controlled seed bootstrap is permitted **only** on HTTP `404` for `release.json` during an initial cold-start deployment.
- **Staleness clock:** Both `explorer.js` and `supply.mjs` compute staleness strictly from `sourceAsOf` (`end` UTC day) rather than fetch time (`checked`), flagging `Stale` at `end + 66h` (`18:00 UTC` the following day — a ~3h 20m safety buffer after the `14:37 UTC` daily cron) and flagging `Clock mismatch` on negative age or future `checked` timestamps.

## Local Verification

```bash
python3 -m unittest -v
python3 lab.py study
for module in *.js *.mjs; do node --check "$module"; done
node test_stats.mjs
node test_context.mjs
```

Full production builds additionally run `ruff check .`, `ruff format --check .`, `quarto render` (Quarto 1.11.9), `python release.py`, and Playwright + `axe-core` 4.11.1 browser acceptance (`python browser.py`).

## Licensing Boundary

- **Code (`*.py`, `*.js`, `*.mjs`, `*.qmd`, `*.css`, `reproduce.py`) & original text:** MIT License (`LICENSE`).
- **Coin Metrics Community Data (`TxCnt`, `AdrActCnt`, `SplyCur`):** **CC BY-NC 4.0 (Non-Commercial)** (`DATA_LICENSE.md`). Reassess rights and secure permission from Coin Metrics, Inc. before any commercial use.
- **Zero restricted third-party datasets:** No DefiLlama, CoinGecko, or Glassnode data is fetched or distributed.
