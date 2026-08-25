# J Scraper — Jomashop Fragrance Scraper

A Selenium-based scraper that pulls fragrance listings from Jomashop
category/collection pages (brand, name, type, pricing, discount, coupon,
and tester status) and saves them to CSV. A companion script converts
that CSV into a cleaned-up, structured JSON catalog.

## 1. Project contents

| File | What it is |
|---|---|
| `scraper.py` | Original scraper. Scrolls + paginates through a Jomashop listing page and scrapes pricing/name/brand/type fields. |
| `scraper01.py` | Same scraping logic as `scraper.py`, plus product image URL and product page URL extraction (`IMAGE_URL`, `PRODUCT_URL` columns). |
| `scraperTest.py` | Near-identical copy of `scraper.py`, pointed at a single test collection ("French Avenue Fragrances") instead of the full fragrances catalog, with a shorter initial page-load wait. Used for quick smoke-testing changes. |
| `csv_to_json.py` | Converts a scraper CSV into a structured JSON catalog: parses money/percent strings into numbers, generates a SKU per product, and picks a `final_price` (coupon price if present, else sale price). |
| `frags.csv` | Sample scraper output (86 products, French Avenue brand) from a past run. |
| `catalog.json` | Sample output of `csv_to_json.py` run against `frags.csv`. |

## 2. Requirements

- Python 3.9+
- Google Chrome installed locally (the scraper drives real Chrome via
  Selenium; it does not bundle a browser)
- Python packages:

```bash
python3 -m pip install selenium pandas regex
```

Selenium 4.6+ includes **Selenium Manager**, which automatically
downloads and manages the matching ChromeDriver binary for the Chrome
version installed on your machine — no manual driver download needed.

> Note: `regex` here is the third-party [`regex`](https://pypi.org/project/regex/)
> package (used for the name/type-cleaning patterns), not Python's built-in
> `re` module. Both are imported by name as `regex` in the scripts, so make
> sure you `pip install regex`, not just rely on the standard library.

## 3. Which scraper do I run?

All three scripts scrape the same product fields and write to the same
`frags.csv` file in the current directory. Pick based on what you need:

- **`scraper.py`** — default choice. Scrapes the full Jomashop fragrances
  page (`https://www.jomashop.com/fragrances.html`), paginating until no
  "Next" button is found.
- **`scraper01.py`** — use this if you also want each product's **image
  URL** and **product page URL** (handles lazy-loaded images via
  `data-src`/`srcset` fallbacks). Same pagination behavior as `scraper.py`.
- **`scraperTest.py`** — use this to quickly sanity-check the scraper
  against a small, known collection page (French Avenue brand) instead of
  the full multi-hundred-product catalog. Useful when you've just edited
  selectors and want a fast feedback loop.

Run any of them the same way:

```bash
python scraper.py
# or
python scraper01.py
# or
python scraperTest.py
```

A visible Chrome window will open (headless mode is available but
commented out — see [Configuration](#4-configuration) below) and you'll
see console output like:

```
============================================================
JOMASHOP FRAGRANCE SCRAPER
============================================================
Website: https://www.jomashop.com/fragrances.html
Test mode: False
Waiting for page to load...

============================================================
SCRAPING PAGE 1
============================================================
Products detected on page: 32
New products added: 32
Total unique products saved: 32
Looking for the Next page button...

Moving to page 2...
```

The CSV is re-saved after every page, so a run that gets interrupted
partway through still leaves you with everything scraped so far.

## 4. Configuration

Each script has a small settings block near the top you can edit directly
(there's no command-line flag interface):

```python
WEBSITE = "https://www.jomashop.com/fragrances.html"  # page to scrape

TEST_MODE = False   # True = scrape only the first page, then stop
PAGE_DELAY = 2       # seconds to wait between pages
```

To point a scraper at a different Jomashop category/collection page
(the way `scraperTest.py` points at French Avenue), just change `WEBSITE`
to that page's URL.

To run Chrome headless (no visible window), uncomment this line near the
top of the script:

```python
# chrome_options.add_argument("--headless=new")
```

## 5. Output — `frags.csv`

Every run overwrites `frags.csv` in the current directory. Columns:

| Column | Meaning |
|---|---|
| `BRAND` | Brand name, e.g. `FRENCH AVENUE` |
| `NAME` | Cleaned product name (gender prefix, size, and fragrance-type suffix stripped out by regex) |
| `TYPE` | Fragrance concentration — `EDP`, `EDT`, `EDC`, `Cologne`, `Extrait de Parfum`, or `Parfum` |
| `RETAIL_PRICE` | List/"was" price, if shown |
| `DISCOUNT` | Discount label, e.g. `68% OFF` |
| `PRICE` | Current sale price |
| `COUPON` | Coupon label text, if any |
| `PRICE_AFTER_COUPON` | Price after coupon is applied, if shown |
| `TESTER` | Set if the listing is marked as a tester |
| `IMAGE_URL`* | Product image URL |
| `PRODUCT_URL`* | Link to the product page |

\* `IMAGE_URL` and `PRODUCT_URL` are only present when you run
`scraper01.py`.

Products are de-duplicated within a run by `brand + name`.

## 6. Converting CSV to JSON

`csv_to_json.py` turns a scraper CSV into a cleaner JSON catalog —
useful if you need to hand the data to something downstream (an import
script, a database seed, etc.) instead of a flat CSV.

```bash
python3 csv_to_json.py frags.csv catalog.json
```

What it does to each row:

- Parses `RETAIL_PRICE`, `PRICE`, and `PRICE_AFTER_COUPON` out of currency
  strings (`"$39.99"` → `39.99`)
- Parses `DISCOUNT` out of a percent string into a 0–1 fraction
  (`"68% OFF"` → `0.68`)
- Generates a `sku` from the brand initials + a slug of the product name
  + a `S`/`T` suffix for standard vs. tester
- Sets `final_price` to `price_after_coupon` when present, otherwise
  falls back to `sale_price`
- Wraps everything in `{"count": <n>, "products": [...]}`

Example output entry:

```json
{
  "sku": "FA-FRENCH-AVENUE-LIQUID-S",
  "brand": "FRENCH AVENUE",
  "name": "French Avenue Liquid Brun",
  "variant": "Standard",
  "type": "EDP",
  "pricing": {
    "currency": "USD",
    "retail_price": 80.0,
    "discount_pct": 0.68,
    "sale_price": 35.99,
    "coupon": "$10.00 coupon",
    "price_after_coupon": 25.99,
    "final_price": 25.99
  },
  "is_tester": false
}
```

`frags.csv` and `catalog.json` in this repo are a matched sample
input/output pair from a prior run, useful as a reference for the
expected shape of both files.

## 7. If it stops finding products (selector drift)

Jomashop's HTML/class names change periodically. If a run prints:

```
ERROR: No products found on this page.
```

do this:

1. Comment the headless line back out (or make sure it's already
   commented out) so you get a visible browser, and set `TEST_MODE = True`
   so it stops after one page.
2. Run the script and watch the page load.
3. Open the same page in your own browser, right-click a product card →
   **Inspect**, and note the class names wrapping the product card
   (`li` with a class containing `productItem`) and its brand, name,
   price, discount, coupon, and tester elements.
4. In the script, the per-product XPath selectors live in
   `scrape_current_page()` (each call to `get_element_text(frag, xpath)`)
   — update the class-name fragments there to match what you saw in dev
   tools.
5. Re-run.

The "Next" button lookup (`find_next_button`) already tries several
strategies (pagination class, link/button text, `aria-label`, `title`),
so pagination breaking is less likely than the product-card selector
going stale — but if pagination stops advancing, that function is where
to look.

## 8. Being a good citizen about it

- Keep runs reasonable; the scripts already wait between pages
  (`PAGE_DELAY`) and scroll gradually rather than jumping straight to the
  bottom.
- Check `https://www.jomashop.com/robots.txt` and Jomashop's Terms of Use
  before scraping at any real scale or frequency.
- If you start seeing CAPTCHAs or blocked pages, that's the site pushing
  back — slow down rather than trying to force through it.
- This scrapes publicly displayed catalog data only (brand, name, price,
  discount, image, link) — no login, no account data, no checkout flow.

## 9. Known limitations

- **Fragrance notes are not actually captured.** `scraper.py` and
  `scraperTest.py` both define a `scrape_notes()` function (and
  `frag_top_notes` / `frag_heart_notes` / `frag_base_notes` lists) meant
  to expand a product's "Show more" panel and read off top/heart/base
  notes — but the function is never called, and those columns aren't
  written to `frags.csv`. It's dead code left over from an earlier
  iteration; wire it into `scrape_current_page()` if you need notes data.
- Selectors are a best-effort match to Jomashop's markup at the time this
  was written, not guaranteed to hold — see [Section 7](#7-if-it-stops-finding-products-selector-drift).
- No retry/backoff logic — a network hiccup or a slow-loading page
  mid-run can cause a page to be skipped or the run to error out.
- No proxy rotation — fine for occasional manual runs, would need adding
  for frequent/scheduled scraping.
- The scripts have no CLI arguments; every setting (target URL, test
  mode, page delay, headless toggle) is edited directly in the file.
- `scraper01.py`'s `get_product_url()` returns the *first* `http(s)` link
  found inside a product card, which is usually the product link but
  isn't guaranteed if Jomashop adds other links (e.g. a brand link)
  inside the card markup.
