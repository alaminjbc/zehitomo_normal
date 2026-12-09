# 00 — Known selectors (from zehitomo_combination.py + app)

            | Purpose | Selector |
            |---------|----------|
            | Hero entry (step 1) | `[class*='HomeRequestFormEntry_container']` → `button[class*='HomeRequestFormEntry_form-entry-button']` |
            | Hero button label | `[class*='form-entry-button-text']` or `img[alt]` |
            | Request modal root | `[data-test-id='request-form-modal']` |
            | Wizard form | `[data-test-id='request-form']` |
            | Wizard step title | `[class*='NewRequestFormHeader_title']` |
            | Wizard radio label | `[class*='RadioFieldRenderer_label']` |
            | Legacy modal title | `[class*='RequestFormEntry_title']` |
            | Open form CTA (fallback) | `button[class*='RequestFormCTA_button']` |
            | Postal input | `#map-search-box-search-input` |
            | Next | `button[data-test-id^='request-next']` |
            | Back | `button:has-text('戻る')` |
            | Email step marker | `button[data-test-id='request-email-step']` |
            | Chat scrape (JS) | See `CHAT_CONTENT_JS` in `app/services/browser.py` |

            Postal submit: click button containing **プロを見る** (discover run records actual `data-test-id` if present).

            Duplicate request: **新しく依頼を出す** → wait **60s** (`--gate-wait`, agent `wait_one_minute`).

            Contractor list: `[data-test-id='apply-list']` / `react-apply-list-item`.

            Pro profile side sheet (chat headline click → `activePage=proProfile`):

            - Root: `div.request-profile`
            - Location: `p[class*="ProProfileHeader-module__location"]`
            - Close: `a.close-button-icon` / `vm.handleChatClick()`

            Login gate (LINE + email): pause like `wait_for_manual_login` — not captcha.

            Chat scrape: `CHAT_CONTENT_JS` in `app/services/browser.py`.
            