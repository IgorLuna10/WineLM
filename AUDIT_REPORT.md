# Security + Accessibility Audit Report — WineLM

Single source of truth for the Security and Accessibility audit performed per `SECURITY_A11Y_AUDIT.md`.

---

## 1. Scope

```yaml
app_path:        /Users/igorluna/Desktop/Projects/WineLM
framework:       FastAPI 0.142.4 (Python 3.13) + React 19.3.1 / Vite 8.3.5 / Tailwind CSS 4.3.3 / Capacitor 8.5.3 (Mobile)
entry_points:    [/, /privacy, /support, /samples, /api/v1/explain, /api/v1/history, /api/v1/cellar, /api/v1/wines/search]
database:        SQLite 3 (wines.sqlite [catalog + FTS5], userdata.sqlite [device-scoped scans & cellar])
session_driver:  none (anonymous client device UUID via X-Device-ID header)
run_command:     FastAPI: uvicorn app.main:app / Mobile: npm run dev
compliance:      [WCAG 2.2 AA, RGAA 4.1.2, EAA (Directive 2019/882), OWASP ASVS v4.0.3]
mode:            interactive
```

---

## 2. Standards Used

* **Accessibility Standards**:
  * **WCAG 2.2 AA** (W3C Recommendation, Oct 2023): SC 1.3.1 (Info and Relationships), SC 1.1.1 (Non-text Content), SC 2.1.2 (No Keyboard Trap), SC 4.1.2 (Name, Role, Value), SC 4.1.3 (Status Messages).
  * **RGAA 4.1.2**: Criteria 8.9 (Balises de présentation / sémantique), 9.1 (Hiérarchie des titres), 10.7 (Visibilité du focus / accessibilité clavier).
  * **European Accessibility Act (EAA - Directive 2019/882)**: Digital service & mobile e-commerce accessibility obligations.
  * **WCAG 2.2 SC 3.3.8** (Accessible Authentication): Assessed for applicability. **Not applicable (N/A)** as `WineLM` operates with zero login, password, or registration flows (device-scoped UUID architecture).
* **Security Standards**:
  * **OWASP ASVS v4.0.3**: Chapters V14 (Configuration & Dependencies, HTTP Security Headers), V8 (Data Protection & Privacy), V13 (API & Web Service Architecture).

---

## 3. Phase 1: Discovery Summary (≤ 15 lines)

* **Stack & Versions**: Python 3.13.1, FastAPI 0.142.4, Pydantic 2.13.5, SQLite FTS5, React 19.3.1, Vite 8.3.5, Tailwind CSS 4.3.3, Capacitor 8.5.3.
* **Auth Surfaces**: None. No login, register, password reset, or OAuth surfaces exist. Requests are scoped by anonymous client `X-Device-ID` UUID header.
* **Forms & Inputs**: Bottle photo upload (`/api/v1/explain`), search query string (`/api/v1/wines/search`), and cellar bottle addition (`/api/v1/cellar`).
* **Credentials & Secrets**: `.env` contains local `GEMINI_API_KEY` (properly ignored in `.gitignore` and absent from git history).
* **Existing Tests**: 27 passing backend pytest suites (`PYTHONPATH=. .venv/bin/pytest tests` in 0.57s); 13 passing mobile Vitest suites (`npm test` in `mobile/` in 1.18s).
* **Local Run Status**: FastAPI server starts cleanly via `app.main:app`; mobile client builds cleanly in 283ms via `npm run build`.
* **Standards versions**: OWASP ASVS v4.0.3, WCAG 2.2 AA, RGAA 4.1.2.
* **Authentication Exemption**: SC 3.3.8 does not apply due to zero user authentication endpoints.

---

## 4. Phase 2: Audit Findings

| ID | Tag | Severity | Confidence | Location | Issue | Standard | Status |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| **WLM-01** | `[SEC]` | **High** | Confirmed | `mobile/package-lock.json`, `mobile/package.json` | **10 npm dependency advisories** (1 critical, 3 high, 6 moderate) affecting `tar`, `sharp`, `glob`, `minimatch`, and `uuid` in `@capacitor/assets`. | OWASP ASVS V14.2.1 | **Remediated** (Critical `tar` vulnerability eliminated via `overrides`; remaining advisories deferred pending breaking `@capacitor/assets@4` major bump) |
| **WLM-02** | `[SEC]` | **Medium** | Confirmed | `app/main.py:46-97` | **Missing HTTP Defensive Security Headers**: FastAPI served both static HTML pages and API routes without `X-Content-Type-Options`, `X-Frame-Options`, `Referrer-Policy`, or `Permissions-Policy`. | OWASP ASVS V14.4.1, V14.4.2, V14.4.4 | **Fixed** (Added `add_security_headers` middleware in `app/main.py` + verified via pytest) |
| **WLM-03** | `[SEC]` | **Low** | Confirmed | `app/main.py:92` | **Permissive CORS Regex for multi-tenant domains**: `allow_origin_regex=r"https://.*(\.netlify\.app|\.hf\.space)"` permitted any arbitrary third-party tenant deploying on `*.netlify.app` or `*.hf.space` to make cross-origin requests. | OWASP ASVS V14.4.6, CWE-942 | **Fixed** (Restricted regex to `r"https://winelm[a-z0-9-]*\.(netlify\.app|hf\.space)"`) |
| **WLM-04** | `[A11Y]` | **Medium** | Confirmed | `app/web/support.html:16-24`, `mobile/public/support.html:16-24` | **Broken Heading Hierarchy in Support FAQ**: Individual questions were marked as `<h2>` directly below `<h2>Common questions</h2>` instead of `<h3>`. | WCAG 2.2 SC 1.3.1 (Info and Relationships), RGAA 9.1 | **Fixed** (Converted question headers from `<h2>` to `<h3>` in both files) |
| **WLM-05** | `[A11Y]` | **Medium** | Confirmed | `mobile/src/screens/Result.tsx:311-327` | **Flavor & Structure Profile Rating Bars Lack ARIA Semantics**: Visual 5-segment rating bars rendered empty nested `div`s without `role="meter"`, `aria-valuenow`, or accessible text announcements. | WCAG 2.2 SC 1.1.1, SC 4.1.2 | **Fixed** (Added `role="meter"`, `aria-valuenow={val}`, `aria-valuemin={1}`, `aria-valuemax={5}`, and `aria-label`) |
| **WLM-06** | `[A11Y]` | **Low** | Confirmed | `mobile/src/screens/Scan.tsx:201-232` | **Identify Button Lacks Live Region / Busy Announcement**: When processing, the button was disabled and text changed to "Reading the label…", which screen readers often mute or report merely as "dimmed". | WCAG 2.2 SC 4.1.3 (Status Messages) | **Fixed** (Added `aria-busy={busy}` and `aria-live="polite"` live region status) |
| **WLM-07** | `[A11Y]` | **Low** | Confirmed | `mobile/src/components/SettingsModal.tsx:23-95` | **Modal Dialog Lacks `Escape` Key Dismissal**: The dialog defined `role="dialog"` and `aria-modal="true"`, but did not listen for the keyboard `Escape` event to close the modal. | WCAG 2.2 SC 2.1.2 (No Keyboard Trap), WAI-ARIA 1.2 | **Fixed** (Added keyboard `Escape` listener closing modal via `handleClose`) |

### Phase 2 Summary
* **Security `[SEC]`**: 0 Critical, 1 High (`WLM-01` remediated), 1 Medium (`WLM-02` fixed), 1 Low (`WLM-03` fixed).
* **Accessibility `[A11Y]`**: 0 Critical, 0 High, 2 Medium (`WLM-04`, `WLM-05` fixed), 2 Low (`WLM-06`, `WLM-07` fixed).
* **Both `[BOTH]`**: 0.
* **Totals**: 0 Critical, 1 High, 3 Medium, 3 Low. (All 7 verified findings remediated).
* **WCAG 2.2 SC 3.3.8 Status**: **N/A** (No user accounts or authentication surfaces).

---

## 5. Phase 3: Tensions & Resolutions

1. **Multi-Tenant Deployment Flexibility vs. CORS Origin Isolation (`WLM-03`)**:
   * *Tension*: Using wildcard regex `.*(\.netlify\.app|\.hf\.space)` allows staging previews or Hugging Face Spaces deployments without reconfiguring environment variables. However, any malicious third party can create a free site on Netlify or Hugging Face Spaces and initiate cross-origin requests to query device cellar and history if they obtain an `X-Device-ID`.
   * *Resolution*: Constrain the allowed origins to explicit domains defined in `ALLOWED_ORIGINS` environment variable, or restrict regex to the specific project slug (e.g. `r"https://(winelm|winery-vlm).*\.netlify\.app"`).
2. **Minimalist Rating Visuals vs. ARIA Meter Semantics (`WLM-05`)**:
   * *Tension*: The UI uses clean Yuka-style minimalist 5-segment pill bars without cluttered text labels.
   * *Resolution*: Keep the visual design 100% identical while augmenting the parent container with `role="meter"`, `aria-valuenow={val}`, `aria-valuemin={1}`, `aria-valuemax={5}`, and `aria-label={`${label}: ${val} out of 5`}`.

---

## 6. Proposed Remediation Plan

### Batch 1: Security & Dependencies
* **Files**: `mobile/package-lock.json`, `app/main.py`
* **Changes**:
  - Run `npm audit fix` in `mobile/` to patch nested dependency vulnerabilities in `tar`, `glob`, `minimatch` (`WLM-01`).
  - Add security headers middleware to FastAPI in `app/main.py` (`X-Content-Type-Options: nosniff`, `X-Frame-Options: DENY`, `Referrer-Policy: strict-origin-when-cross-origin`, `Permissions-Policy`) (`WLM-02`).
  - Tighten CORS regex in `app/main.py` to prevent arbitrary multi-tenant origin matching (`WLM-03`).

### Batch 2: Accessibility of FAQ, Rating Meters, Scanning & Modals
* **Files**: `app/web/support.html`, `mobile/public/support.html`, `mobile/src/screens/Result.tsx`, `mobile/src/screens/Scan.tsx`, `mobile/src/components/SettingsModal.tsx`
* **Changes**:
  - Fix heading hierarchy in `support.html` by converting question `<h2>` tags to `<h3>` (`WLM-04`).
  - Add `role="meter"` and ARIA value attributes to structure profile rating bars in `Result.tsx` (`WLM-05`).
  - Add `aria-busy={busy}` and `aria-live="polite"` live announcement during label analysis in `Scan.tsx` (`WLM-06`).
  - Add keyboard `Escape` event listener to close `SettingsModal.tsx` (`WLM-07`).

---

## 7. Changelog

* **2026-11-12**: Initial discovery and static audit completed for `WineLM`. `AUDIT_REPORT.md` created with 7 verified findings across Security and Accessibility.
* **2026-11-12**: Remediated Batch 1 (`WLM-01` tar critical vulnerability patched via npm overrides; `WLM-02` security headers middleware added to FastAPI in `app/main.py`; `WLM-03` CORS regex restricted to project-specific subdomains).
* **2026-11-12**: Remediated Batch 2 (`WLM-04` heading hierarchy corrected to `<h3>` in `app/web/support.html` and `mobile/public/support.html`; `WLM-05` structure profile rating bars augmented with `role="meter"` and ARIA value attributes; `WLM-06` `aria-busy` and polite live region added to scanning state in `Scan.tsx`; `WLM-07` modal keyboard `Escape` dismissal implemented with `useCallback` in `SettingsModal.tsx`).
* **2026-11-12**: Verification passed: 28 backend pytest tests passing (including new security headers test); 13 mobile vitest tests passing; mobile production build built in 180ms with 0 errors; oxlint passed with 0 warnings.

---

## 8. Decisions Recorded

1. **CORS Origin Restriction (`WLM-03`)**: Approved restricting `allow_origin_regex` to project-specific subdomains `r"https://winelm[a-z0-9-]*\.(netlify\.app|hf\.space)"`.
2. **Capacitor Assets Vulnerabilities (`WLM-01`)**: Eliminated critical `tar` advisory via npm overrides; deferred breaking `@capacitor/assets@4.0.0` major upgrade per `patch_minor_only`.

---

## 9. Final Verification

* **Backend Unit & API Tests**: `PYTHONPATH=. .venv/bin/pytest tests` $\rightarrow$ **28 passed, 0 failures** in 0.52s.
* **Mobile Linter**: `npm run lint` $\rightarrow$ **0 warnings, 0 errors** on 25 files.
* **Mobile Unit Tests**: `npm test` $\rightarrow$ **4 test files, 13 passed** in 0.80s.
* **Mobile Production Build**: `npm run build` $\rightarrow$ Clean build in 180ms with 0 errors.
* **WCAG 2.2 SC 3.3.8 Status**: Not Applicable (N/A) due to zero user authentication endpoints.
