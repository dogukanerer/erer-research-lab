# Data & Content Licensing

This repository separates **source code & original prose** from **third-party datasets** and **archived historical publications** so every downstream user can verify rights cleanly.

## 1. Source Code & Original Prose — MIT License

All Python, JavaScript/ESM, Quarto (`.qmd`), CSS, GitHub Actions workflows, test suites, documentation, and original editorial prose in this repository — including the generated offline verifier `reproduce.py` inside Evidence Pack ZIP exports — are licensed under the **MIT License** (see [`LICENSE`](LICENSE)).

## 2. Third-Party Onchain & Token Supply Data — CC BY-NC 4.0 (Non-Commercial Only)

The following datasets and all derived views, tables, charts, CSV/JSON/PNG/SVG downloads, and Evidence Pack `inputs.json`/`observations.csv` files built from them are adapted from **Coin Metrics, Inc.** Community Data:

| Dataset | Source | Metrics & Scope | License |
|:--|:--|:--|:--|
| `data/latest.json` | [Coin Metrics Community API v4](https://community-api.coinmetrics.io/v4/timeseries/asset-metrics) | Daily UTC `TxCnt`, `AdrActCnt` for `btc`, `eth` (up to 1,095 complete UTC days) | [CC BY-NC 4.0](https://creativecommons.org/licenses/by-nc/4.0/) |
| `data/supply.json` | [Coin Metrics Community API v4](https://community-api.coinmetrics.io/v4/timeseries/asset-metrics) | Daily UTC end-of-interval `SplyCur` (native tokens) for `usdc_eth`, `usdt_eth` on Ethereum only (up to 1,095 complete UTC days) | [CC BY-NC 4.0](https://creativecommons.org/licenses/by-nc/4.0/) |
| `data/study.json` | [Coin Metrics Data Archive](https://github.com/coinmetrics/data/tree/f1a36afb962731c387bb03982758ab0103063da5/csv) | Fixed 7-day study (17–23 May 2026 UTC), SHA-256 `58dd3e0629a2389ddbb515e51ac26a562fda2796e8fb41aab1bf2bbb6d4cd8a3` | [CC BY-NC 4.0](https://creativecommons.org/licenses/by-nc/4.0/) |
| `data/history.json` | [Coin Metrics Data Archive](https://github.com/coinmetrics/data/tree/f1a36afb962731c387bb03982758ab0103063da5/csv) | 3,951-day pinned offline verification archive (2015-07-30 – 2026-05-23) | [CC BY-NC 4.0](https://creativecommons.org/licenses/by-nc/4.0/) |

### Mandatory CC BY-NC 4.0 Terms

- **Non-Commercial (NC) restriction:** Coin Metrics Community data may **only** be shared and adapted for **non-commercial** research, personal, and educational purposes. Reassess rights and obtain direct commercial authorization from Coin Metrics, Inc. before any commercial use.
- **Attribution & notice of changes:** Retain attribution to `Coin Metrics, Inc`, link to `https://creativecommons.org/licenses/by-nc/4.0/`, and preserve the change summary recorded in each file's `changes` metadata field.
- **No additional restrictions:** Erer Research Lab imposes no additional legal or technical restrictions beyond Coin Metrics' CC BY-NC 4.0 license.
- **API rate limit compliance:** Coin Metrics Community API permits up to **10 requests per 6 seconds** (sliding window) per IP. Collectors run server-side in GitHub Actions only (never in visitor browsers), paginate at `page_size=1000` with inter-page throttling (`0.7s`–`0.8s`), and skip upstream requests entirely when live verified data already covers yesterday UTC.

## 3. Fixed Historical Study (17–23 May 2026)

- Narrative and reproducible Python code (`research.qmd`, `lab.py`): **MIT License**.
- Pinned input dataset (`data/study.json`, SHA-256 `58dd3e0629a2389ddbb515e51ac26a562fda2796e8fb41aab1bf2bbb6d4cd8a3`): **Coin Metrics, Inc. — CC BY-NC 4.0 (Non-Commercial)**. Never spliced with mutable API snapshots.

## 4. NextMove Historical Archive (`archive/nextmove/`, 29 files)

- Preserved byte-for-byte in `archive/nextmove/` and verified on every build against `nextmove-hashes.json` (29/29 SHA-256 hashes).
- Original NextMove research HTML, figures, and manifest authored by Erer Research Lab: **MIT License**.
- Bundled static client libraries under `archive/nextmove/site_libs/` (Bootstrap, Bootstrap Icons, Clipboard.js, Popper, Tippy, Quarto client scripts, Fuse.js, Autocomplete) remain under their respective upstream permissive open-source licenses (MIT / Apache-2.0) embedded in those files.

## 5. Event Context Links (`events.mjs`)

Event annotations link directly to public primary announcements from the U.S. SEC (`www.sec.gov`) and the Ethereum Foundation (`blog.ethereum.org`). No third-party proprietary or paid API datasets are bundled.
