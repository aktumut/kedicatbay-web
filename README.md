# kedicatbay-web

The static site for Kedi Cat Bay at kedicatbay.net: a landing page, the privacy policy (`/privacy`), the support page (`/support`) and a 404 page. Plain HTML and one CSS sheet, no JavaScript, no external requests, no build step.

## Layout

| Path | What |
|---|---|
| `site/` | everything that is served (pages, `assets/`, `_headers`, `robots.txt`) |
| `tests/approved/` | the approved privacy and support text, frozen (KCB-116); `/privacy` and `/support` must equal it exactly |
| `tools/` | `check_site.py` (the oracle), `page_text.py`, `live_check.py`, `check_fonts.py` |
| `tests/` | unittest suite proving each check goes red on a mutation |

## Deploy

Cloudflare Pages, production branch `main`, build command none, **build output directory `site`**. `404.html` is required: without it Pages answers unknown paths with the landing page and status 200.

## noindex until launch

Every page carries `<meta name="robots" content="noindex">`. `robots.txt` allows crawling so that crawlers can read the tag. At production launch, remove it in one pass over the pages, and relax `tools/check_site.py` (the `noindex` rule in `page_problems`) and its test in the same commit:

```sh
sed -i '' '/<meta name="robots" content="noindex">/d' site/*.html   # GNU sed: sed -i
```

## Checks

Python 3, standard library only.

```sh
python3 tools/check_site.py              # exit 0 = green; writes tools/out/check_site.json
python3 -m unittest discover -s tests -v # mutation tests for every check
python3 tools/live_check.py https://kedicatbay.net   # after a deploy; writes tools/out/live_check.json
```

On a python.org Python whose `Install Certificates.command` was never run, `live_check.py` fails every request with
`CERTIFICATE_VERIFY_FAILED … unable to get local issuer certificate`. That is the Mac's Python, not the site. Run it as
`SSL_CERT_FILE=/etc/ssl/cert.pem python3 tools/live_check.py https://kedicatbay.net`; certificate verification stays on.

`tools/check_fonts.py` verifies that every character on every page is in the font subset that draws it; it needs fonttools (`python3 -m venv v && v/bin/pip install fonttools brotli`) and is not run in CI.

CI (`.github/workflows/check.yml`) runs the first two on every pull request and every push to `main`.

## Assets

- Fonts: Baloo 2 and Nunito, SIL OFL (licences beside them in `site/assets/fonts/`), woff2 subsets of Basic Latin, Latin-1 Supplement, Latin Extended-A and General Punctuation.
- `promenade-786.jpg` and `promenade-393.jpg`: a crop of a capture of the game, top 110 px removed, JPEG quality 82; the 393 px copy is the 786 px one resized.
- `og-1200x630.jpg`: the link-preview picture. A 786 x 413 band cut from the same KCB-94 capture as the promenade frame (top 110 px removed, then rows 814 to 1227, so the cat is in the middle), scaled to 1200 x 630 with Lanczos, JPEG quality 85. The capture is only 786 px wide, so this is a 1.53x upscale; a wider capture would be sharper.
- `favicon-32.png` and `apple-touch-icon-180.png`: the app icon's paw (KCB-132 A2, `design/assets/Title/app-icon-1024.png` in the game repo) scaled down with Lanczos, nothing else. The 180 px one keeps the paper background, no alpha.
- The landing's link preview and its "Play it early" line are pinned by `tests/approved/index.approved.txt` and `tools/site_head.py`.
