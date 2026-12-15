# CLAUDE.md — kedicatbay-web

Static site for kedicatbay.net (landing, `/privacy`, `/support`, 404). Served files live in `site/`; tools in `tools/`; tests in `tests/`. Tickets are KCB ids from the Notion Backlog.

## Rules
- **The approved copy is frozen** (KCB-116). `tests/approved/privacy.approved.txt` and `support.approved.txt` are the text of `/privacy` and `/support`, character for character. Change them only through a new approved version, never by editing a page.
- **No JavaScript, no external requests**: no `<script>`, no `on*=` or `style=` attributes, no external `src`, `<link>` or CSS `url()`. The CSP in `site/_headers` enforces it in the browser.
- **noindex until launch**: every page carries `<meta name="robots" content="noindex">`; the flip is in the README.
- **Studio name only where approved.** Amended by KCB-198 on Umut's ruling of 14 Dec 2026 (design book D10): "Lean Software Studio" may appear only in the approved texts' contact and controller lines and in the footer ("© 2026 Lean Software Studio"); anywhere else it is red (`tools/site_rules.py`, `check_site.py` `page_rules`). The email address is fine.
- **No street address, ever.** No street, house number or postcode on any page, CSS or text file (`no_street_address` check). A seller address the App Store shows comes from App Store Connect, not this site.
- **No hardcoded values in CSS**: every colour, size, space and radius is a custom property in the one `:root` block of `site/assets/site.css`. Colours come from the game's `design/tokens.css`.
- **Files stay at 250 lines or fewer.**
- Python 3 standard library only; fonttools is only for `tools/check_fonts.py`.

## Workflow
- Before every PR: `python3 tools/check_site.py && python3 -m unittest discover -s tests -v` both green. A check is never loosened to pass; if a mutation test stops going red, fix the check.
- Conventional Commits with the KCB id in the subject (`feat(site): KCB-123 ...`); scopes `site`, `tools`, `ci`, `repo`.
- Feature branch `kcb-<n>/<slug>` and a pull request; never commit to `main`.
- Large or generated images are never retouched: the promenade frame is a crop of a game capture, nothing else.
