# Security & Isolation Policy

## Browser & Network Boundaries

- **Zero third-party browser requests:** Every page loads only same-origin assets under `https://dogukanerer.github.io/erer-research-lab/`. All upstream Coin Metrics Community API calls execute server-side in GitHub Actions only.
- **Content Security Policy & Referrer Policy:** Every Quarto-rendered HTML page embeds:
  - `<meta name="referrer" content="no-referrer">`
  - `<meta http-equiv="Content-Security-Policy" content="default-src 'self'; script-src 'self' 'unsafe-inline'; style-src 'self' 'unsafe-inline'; img-src 'self' data: blob:; font-src 'self'; connect-src 'self'; object-src 'none'; base-uri 'self'; form-action 'self'">`
- **GitHub Pages `frame-ancestors` limitation:** GitHub Pages static hosting does not support custom HTTP response headers, and per the W3C CSP specification `frame-ancestors` is ignored inside `<meta http-equiv="Content-Security-Policy">`. Consequently, clickjacking protection via `frame-ancestors` cannot be enforced on GitHub Pages without a reverse proxy/CDN; the site holds no user authentication, sessions, or sensitive account actions.
- **Immutable NextMove archive (`archive/nextmove/`):** The 29 archived HTML/asset files are preserved byte-for-byte against `nextmove-hashes.json` (zero external CDN or font requests).

## Same-Origin (`dogukanerer.github.io`) `localStorage` Isolation

Multiple independent projects share the `https://dogukanerer.github.io` origin. Erer Research Lab strictly isolates its storage keys:

- Theme preference: `erer.research-lab.appearance.v1` (one-way safe read migration from legacy `appearance` if present; never writes back to `appearance`).
- Saved views: `erer.evidence.views.v1` (JSON schema validated, capped at 20 views / 20 KB).
- `localStorage.clear()` is **never** called anywhere in the codebase.

## Export & CI Supply-Chain Defenses

- **CSV formula injection mitigation:** Both table CSV exports (`explorer.js`, `supply.mjs`) and Evidence Pack ZIP `observations.csv` (`pack.mjs`) neutralize string cells starting with `=`, `+`, `-`, `@`, `\t`, or `\r` with a leading single quote (`'`).
- **SHA-pinned CI & artifacts:** All GitHub Actions are pinned to full 40-character commit SHAs with least-privilege `permissions`, `persist-credentials: false`, wheel-only pinned Python dependencies, and SHA-256 verification of Quarto and `axe-core` tarballs.
- **Manifest integrity:** Every release publishes `release.json` containing SHA-256 hashes for all served files, verified on build and on subsequent production refreshes.
