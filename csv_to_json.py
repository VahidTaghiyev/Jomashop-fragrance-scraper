#!/usr/bin/env python3
"""
Convert raw scraper CSV -> clean JSON for platform import.
Usage: python3 csv_to_json.py input.csv output.json
"""
import pandas as pd
import json
import re
import sys

def money(s):
    if not s or not str(s).strip():
        return None
    m = re.search(r'[\d,]+\.?\d*', str(s))
    return float(m.group().replace(',', '')) if m else None

def pct(s):
    if not s:
        return None
    m = re.search(r'(\d+)\s*%', str(s))
    return int(m.group(1)) / 100 if m else None

def make_sku(brand, name, is_tester, idx):
    slug = ''.join(c for c in str(name).upper() if c.isalnum() or c == ' ').replace(' ', '-')[:20]
    b = ''.join(w[0] for w in str(brand).split())[:3]
    v = 'T' if is_tester else 'S'
    return f"{b}-{slug}-{v}"

def convert(csv_path, json_path):
    df = pd.read_csv(csv_path, dtype=str).fillna('')

    products = []
    for i, r in df.iterrows():
        brand = r.get('BRAND', '').strip()
        name = r.get('NAME', '').strip()
        ptype = r.get('TYPE', '').strip() or None
        retail = money(r.get('RETAIL_PRICE', ''))
        discount = pct(r.get('DISCOUNT', ''))
        price = money(r.get('PRICE', ''))
        coupon_raw = r.get('COUPON', '').strip() or None
        price_after_coupon = money(r.get('PRICE_AFTER_COUPON', ''))
        is_tester = r.get('TESTER', '').strip().upper() == 'TESTER'
        final_price = price_after_coupon if price_after_coupon is not None else price

        products.append({
            "sku": make_sku(brand, name, is_tester, i),
            "brand": brand,
            "name": name,
            "variant": "Tester" if is_tester else "Standard",
            "type": ptype,
            "pricing": {
                "currency": "USD",
                "retail_price": retail,
                "discount_pct": discount,
                "sale_price": price,
                "coupon": coupon_raw,
                "price_after_coupon": price_after_coupon,
                "final_price": final_price
            },
            "is_tester": is_tester
        })

    with open(json_path, 'w') as f:
        json.dump({"count": len(products), "products": products}, f, indent=2)

    print(f"{len(products)} products written to {json_path}")

if __name__ == "__main__":
    if len(sys.argv) != 3:
        print("Usage: python3 csv_to_json.py input.csv output.json")
        sys.exit(1)
    convert(sys.argv[1], sys.argv[2])
