
#!/usr/bin/env python3
"""
Convert latest fragrance scraper CSV -> clean JSON for platform import.

Usage:
    python3 csv_to_json.py input.csv output.json

The converter:
- Handles the latest scraper columns
- Cleans whitespace/casing
- Preserves SIZE and UNIT
- Parses prices and discounts safely
- Detects testers
- Removes blank/broken rows
- Removes samples/minis/gift sets/refills by default
- Removes duplicate product variants
- Keeps commercially important full-size fragrances
- Prefers the cheapest valid standard variant
- Keeps tester products separately when available
"""

import pandas as pd
import json
import re
import sys


# ---------------------------------------------------------
# BASIC CLEANING
# ---------------------------------------------------------

def clean_text(value):
    if value is None:
        return ""

    value = str(value).strip()

    if value.lower() in {"nan", "none", "null"}:
        return ""

    # Normalize repeated whitespace
    value = re.sub(r"\s+", " ", value)

    return value.strip()


def money(value):
    value = clean_text(value)

    if not value:
        return None

    match = re.search(r"[\d,]+(?:\.\d+)?", value)

    if not match:
        return None

    try:
        return round(float(match.group().replace(",", "")), 2)
    except ValueError:
        return None


def pct(value):
    value = clean_text(value)

    if not value:
        return None

    match = re.search(r"(\d+(?:\.\d+)?)\s*%", value)

    if not match:
        return None

    try:
        return round(float(match.group(1)) / 100, 4)
    except ValueError:
        return None


def normalize_type(value):
    value = clean_text(value)

    if not value:
        return None

    normalized = value.lower()

    type_map = {
        "eau de parfum": "EDP",
        "eau de toilette": "EDT",
        "eau de cologne": "EDC",
        "parfum": "Parfum",
        "extrait": "Parfum",
    }

    return type_map.get(normalized, value)


# ---------------------------------------------------------
# SIZE
# ---------------------------------------------------------

def parse_size(value):
    value = clean_text(value)

    if not value:
        return None

    match = re.search(r"\d+(?:\.\d+)?", value)

    if not match:
        return None

    try:
        return float(match.group())
    except ValueError:
        return None


def normalize_unit(value):
    value = clean_text(value).lower()

    if not value:
        return None

    if value in {"oz", "ounce", "ounces"}:
        return "oz"

    if value in {"ml", "milliliter", "milliliters"}:
        return "ml"

    return value


# ---------------------------------------------------------
# PRODUCT CLASSIFICATION
# ---------------------------------------------------------

EXCLUDED_KEYWORDS = [
    "gift set",
    "gift set fragrances",
    "mini set",
    "mini set gift",
    "2pcs",
    "2 pcs",
    "3pcs",
    "3 pcs",
    "sample",
    "samples",
    "mini",
    "minis",
    "travel spray",
    "discovery set",
    "collection set",
    "refill",
]


def is_excluded_product(name):
    name_lower = name.lower()

    for keyword in EXCLUDED_KEYWORDS:
        if keyword in name_lower:
            return True

    return False


def is_sample_size(size, unit):
    if size is None:
        return False

    if unit == "oz" and size < 0.5:
        return True

    if unit == "ml" and size < 15:
        return True

    return False


def is_valid_product(brand, name, price):
    """
    Reject completely broken scraper rows.
    """

    if not brand:
        return False

    if not name:
        return False

    if price is None:
        return False

    return True


# ---------------------------------------------------------
# SKU
# ---------------------------------------------------------

def slugify(value, max_length=32):
    value = clean_text(value).upper()

    value = re.sub(r"[^A-Z0-9]+", "-", value)
    value = value.strip("-")

    return value[:max_length]


def make_sku(brand, name, size, unit, is_tester):
    brand_slug = slugify(brand, 8)
    name_slug = slugify(name, 28)

    size_part = ""

    if size is not None and unit:
        size_part = f"-{str(size).rstrip('0').rstrip('.')}{unit.upper()}"

    tester_part = "-T" if is_tester else "-S"

    return f"{brand_slug}-{name_slug}{size_part}{tester_part}"


# ---------------------------------------------------------
# NORMALIZED PRODUCT NAME
# ---------------------------------------------------------

def normalize_name(name):
    name = clean_text(name)

    # Remove accidental trailing product IDs from scraper
    name = re.sub(r"\s+\d{10,}$", "", name)

    # Normalize common capitalization
    replacements = {
        "ARMANI CODE": "Armani Code",
        "ACQUA DI GIO": "Acqua Di Gio",
        "ACQUA DI GIO PROFONDO": "Acqua Di Gio Profondo",
        "ACQUA DI GIO PARFUM": "Acqua Di Gio Parfum",
        "STRONGER WITH YOU": "Stronger With You",
    }

    upper_name = name.upper()

    for old, new in replacements.items():
        if upper_name == old:
            return new

    return name


# ---------------------------------------------------------
# PRODUCT KEY
# ---------------------------------------------------------

def product_key(brand, name, size, unit, is_tester):
    """
    Used to detect duplicate scraper listings.

    Example:
        Armani Code / 4.2 oz / Standard
    and
        Armani Code / 4.2 oz / Standard

    become one product.
    """

    return (
        clean_text(brand).lower(),
        clean_text(name).lower(),
        size,
        clean_text(unit).lower(),
        is_tester
    )


# ---------------------------------------------------------
# CONVERTER
# ---------------------------------------------------------

def convert(csv_path, json_path):

    # Read everything as strings so scraper formatting is preserved.
    df = pd.read_csv(
        csv_path,
        dtype=str,
        keep_default_na=False,
        skip_blank_lines=True
    )

    # Normalize column names
    df.columns = [
        clean_text(column).upper()
        for column in df.columns
    ]

    products = []
    seen = {}

    for _, row in df.iterrows():

        brand = clean_text(row.get("BRAND", ""))
        raw_name = clean_text(row.get("NAME", ""))

        name = normalize_name(raw_name)

        ptype = normalize_type(row.get("TYPE", ""))

        size = parse_size(row.get("SIZE", ""))
        unit = normalize_unit(row.get("UNIT", ""))

        retail_price = money(row.get("RETAIL_PRICE", ""))
        discount = pct(row.get("DISCOUNT", ""))
        sale_price = money(row.get("PRICE", ""))

        coupon_raw = clean_text(row.get("COUPON", ""))

        if not coupon_raw:
            coupon_raw = None

        price_after_coupon = money(
            row.get("PRICE_AFTER_COUPON", "")
        )

        is_tester = (
            clean_text(row.get("TESTER", "")).upper()
            == "TESTER"
        )

        # -------------------------------------------------
        # FINAL PRICE
        # -------------------------------------------------

        final_price = (
            price_after_coupon
            if price_after_coupon is not None
            else sale_price
        )

        # -------------------------------------------------
        # REMOVE BROKEN ROWS
        # -------------------------------------------------

        if not is_valid_product(
            brand,
            name,
            final_price
        ):
            continue

        # -------------------------------------------------
        # REMOVE UNIMPORTANT PRODUCTS
        # -------------------------------------------------

        if is_excluded_product(name):
            continue

        # Remove tiny samples / promotional minis
        if is_sample_size(size, unit):
            continue

        # -------------------------------------------------
        # DUPLICATES
        # -------------------------------------------------

        key = product_key(
            brand,
            name,
            size,
            unit,
            is_tester
        )

        product = {
            "sku": make_sku(
                brand,
                name,
                size,
                unit,
                is_tester
            ),

            "brand": brand,
            "name": name,

            "variant": (
                "Tester"
                if is_tester
                else "Standard"
            ),

            "type": ptype,

            "size": size,
            "unit": unit,

            "pricing": {
                "currency": "USD",
                "retail_price": retail_price,
                "discount_pct": discount,
                "sale_price": sale_price,
                "coupon": coupon_raw,
                "price_after_coupon": price_after_coupon,
                "final_price": final_price
            },

            "is_tester": is_tester
        }

        # -------------------------------------------------
        # KEEP BEST LISTING
        # -------------------------------------------------

        if key not in seen:
            seen[key] = product

        else:
            existing = seen[key]

            existing_price = (
                existing["pricing"]["final_price"]
            )

            new_price = (
                product["pricing"]["final_price"]
            )

            # Keep the cheaper valid listing
            if (
                new_price is not None
                and (
                    existing_price is None
                    or new_price < existing_price
                )
            ):
                seen[key] = product

    products = list(seen.values())

    # ---------------------------------------------------------
    # SORT
    # ---------------------------------------------------------

    # Standard products first, then testers.
    # Within each group, cheapest products first.
    products.sort(
        key=lambda p: (
            p["is_tester"],
            p["pricing"]["final_price"]
            if p["pricing"]["final_price"] is not None
            else float("inf")
        )
    )

    # ---------------------------------------------------------
    # OUTPUT
    # ---------------------------------------------------------

    output = {
        "count": len(products),
        "products": products
    }

    with open(
        json_path,
        "w",
        encoding="utf-8"
    ) as f:

        json.dump(
            output,
            f,
            indent=2,
            ensure_ascii=False
        )

    print(
        f"{len(products)} products written to {json_path}"
    )


# ---------------------------------------------------------
# CLI
# ---------------------------------------------------------

if __name__ == "__main__":

    if len(sys.argv) != 3:
        print(
            "Usage: python3 csv_to_json.py input.csv output.json"
        )
        sys.exit(1)

    convert(
        sys.argv[1],
        sys.argv[2]
    )

