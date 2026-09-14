#!/usr/bin/env python3
# coding: utf-8
# Jomashop fragrance scraper
# Updated: bottle size / unit + size-aware duplicate handling

from selenium.common.exceptions import (
    NoSuchElementException,
    TimeoutException,
    StaleElementReferenceException
)
from selenium.webdriver.support import expected_conditions as EC
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.common.keys import Keys
from selenium.webdriver.common.by import By
from selenium import webdriver

import pandas as pd
import regex
import time


# ============================================================
# SETTINGS
# ============================================================

WEBSITE = "https://www.jomashop.com/giorgio-armani-fragrances.html"

# True  = scrape only the first page (good for testing)
# False = scrape all pages
TEST_MODE = False

# Seconds to wait between pages
PAGE_DELAY = 2


# ============================================================
# START CHROME
# ============================================================

chrome_options = webdriver.ChromeOptions()

# Uncomment this if you want Chrome to run invisibly:
# chrome_options.add_argument("--headless=new")

chrome_options.add_argument("--window-size=1280,1440")

# Selenium Manager automatically handles ChromeDriver.
driver = webdriver.Chrome(options=chrome_options)


# ============================================================
# DATA STORAGE
# ============================================================

frag_brand = []
frag_name = []
frag_type = []

# NEW: bottle size
frag_size = []
frag_unit = []

frag_price = []
frag_retail_price = []
frag_discount = []
frag_coupon = []
frag_price_after_coupon = []
frag_top_notes = []
frag_heart_notes = []
frag_base_notes = []
frag_tester = []


# Used to prevent duplicate products
seen_frags = set()


# ============================================================
# REGEX PATTERNS
# ============================================================

name_pattern = regex.compile(
    r"^(?:(Men's|Ladies|Unisex)\s+)?"
    r"(?:-\s*)?"
    r"([^/]+?)"
    r"(?=\s?Spray\s?|\s*/|\s+by|\s+\(|\s+\d+(?:\.\d+)?\s*(?:oz|fl\.?\s*oz|ml|mL|milliliters?|ounces?)|"
    r"\s+(?:Eau De Parfum|Eau De Cologne|Eau De Toilette|"
    r"Extrait De Parfum|EDP|EDT|EDC|Cologne)|$)|"
    r"\((m|u|w)\)",
    regex.IGNORECASE
)

type_pattern = regex.compile(
    r"(Eau De Parfum|Eau De Cologne|Eau De Toilette|"
    r"Extrait De Parfum|EDP|EDT|EDC|Cologne)",
    regex.IGNORECASE
)


# NEW: bottle size pattern
size_pattern = regex.compile(
    r"(\d+(?:\.\d+)?)\s*(oz|fl\.?\s*oz|ml|mL|milliliters?|ounces?)",
    regex.IGNORECASE
)


# ============================================================
# HELPER: GET TEXT SAFELY
# ============================================================

def get_element_text(element, xpath, default=""):

    try:

        found_element = element.find_element(
            By.XPATH,
            xpath
        )

        if found_element:

            return found_element.text.strip()

        return default

    except (
        NoSuchElementException,
        StaleElementReferenceException
    ):

        return default


# ============================================================
# SCROLL PAGE
# ============================================================

def scroll_page(driver):

    scroll_count = 6

    last_height = driver.execute_script(
        "return document.body.scrollHeight"
    )

    scroll_increment = max(
        last_height // scroll_count,
        500
    )

    for _ in range(scroll_count):

        driver.execute_script(
            f"window.scrollBy(0, {scroll_increment});"
        )

        time.sleep(1)

        new_height = driver.execute_script(
            "return document.body.scrollHeight"
        )

        if new_height == last_height:

            break

        last_height = new_height


# ============================================================
# SCRAPE NOTES
# ============================================================

def scrape_notes(driver):

    top_notes = ""
    heart_notes = ""
    base_notes = ""

    try:

        show_more_btn = WebDriverWait(
            driver,
            5
        ).until(
            EC.visibility_of_element_located(
                (
                    By.XPATH,
                    '//button[contains(@class, "btn-show-more")]'
                )
            )
        )

        show_more_btn.click()

        notes = driver.find_elements(
            By.XPATH,
            '//h4[contains(@class, "more-label")]'
        )

        for note in notes:

            try:

                label = note.text.strip()

                value = note.find_element(
                    By.XPATH,
                    './following-sibling::span[contains(@class, "more-value")]'
                ).text.strip()

                if label == "Top Notes":

                    top_notes = value

                elif label == "Heart Notes":

                    heart_notes = value

                elif label == "Base Notes":

                    base_notes = value

            except (
                NoSuchElementException,
                StaleElementReferenceException
            ):

                continue

    except (
        NoSuchElementException,
        TimeoutException,
        StaleElementReferenceException
    ):

        pass

    return top_notes, heart_notes, base_notes


# ============================================================
# FIND NEXT BUTTON
# ============================================================

def find_next_button(driver):

    next_xpaths = [

        # Original Jomashop pagination
        "//li[contains(@class, 'pagination-next')]//a",

        # Links containing Next
        "//a[contains(normalize-space(.), 'Next')]",

        # Buttons containing Next
        "//button[contains(normalize-space(.), 'Next')]",

        # aria-label
        "//a[contains(translate(@aria-label, "
        "'ABCDEFGHIJKLMNOPQRSTUVWXYZ', "
        "'abcdefghijklmnopqrstuvwxyz'), 'next')]",

        "//button[contains(translate(@aria-label, "
        "'ABCDEFGHIJKLMNOPQRSTUVWXYZ', "
        "'abcdefghijklmnopqrstuvwxyz'), 'next')]",

        # title
        "//a[contains(translate(@title, "
        "'ABCDEFGHIJKLMNOPQRSTUVWXYZ', "
        "'abcdefghijklmnopqrstuvwxyz'), 'next')]",

        "//button[contains(translate(@title, "
        "'ABCDEFGHIJKLMNOPQRSTUVWXYZ', "
        "'abcdefghijklmnopqrstuvwxyz'), 'next')]"
    ]

    for xpath in next_xpaths:

        try:

            elements = driver.find_elements(
                By.XPATH,
                xpath
            )

            for element in elements:

                try:

                    if element.is_displayed():

                        return element

                except StaleElementReferenceException:

                    continue

        except Exception:

            continue

    return None


# ============================================================
# CHECK IF NEXT BUTTON IS DISABLED
# ============================================================

def is_next_disabled(next_button):

    try:

        disabled = next_button.get_attribute(
            "disabled"
        )

        aria_disabled = next_button.get_attribute(
            "aria-disabled"
        )

        classes = next_button.get_attribute(
            "class"
        ) or ""

        if disabled is not None:

            return True

        if aria_disabled == "true":

            return True

        if "disabled" in classes.lower():

            return True

        # Check parent element too
        try:

            parent = next_button.find_element(
                By.XPATH,
                ".."
            )

            parent_class = parent.get_attribute(
                "class"
            ) or ""

            if "disabled" in parent_class.lower():

                return True

        except Exception:

            pass

    except StaleElementReferenceException:

        return True

    return False


# ============================================================
# SAVE DATA
# ============================================================

def save_csv():

    # Make sure all columns have the same length

    max_length = max(
        len(frag_brand),
        len(frag_name),
        len(frag_type),
        len(frag_size),
        len(frag_unit),
        len(frag_retail_price),
        len(frag_discount),
        len(frag_price),
        len(frag_coupon),
        len(frag_price_after_coupon),
        len(frag_tester)
    )

    columns = [
        frag_brand,
        frag_name,
        frag_type,
        frag_size,
        frag_unit,
        frag_retail_price,
        frag_discount,
        frag_price,
        frag_coupon,
        frag_price_after_coupon,
        frag_tester
    ]

    for column in columns:

        while len(column) < max_length:

            column.append("")

    df = pd.DataFrame({

        "BRAND": frag_brand,
        "NAME": frag_name,
        "TYPE": frag_type,
        "SIZE": frag_size,
        "UNIT": frag_unit,
        "RETAIL_PRICE": frag_retail_price,
        "DISCOUNT": frag_discount,
        "PRICE": frag_price,
        "COUPON": frag_coupon,
        "PRICE_AFTER_COUPON": frag_price_after_coupon,
        "TESTER": frag_tester

    })

    df.to_csv(
        "frags.csv",
        index=False,
        encoding="utf-8-sig"
    )

    return df


# ============================================================
# SCRAPE CURRENT PAGE
# ============================================================

def scrape_current_page(driver, page_number):

    print()
    print("=" * 60)
    print(f"SCRAPING PAGE {page_number}")
    print("=" * 60)

    # Scroll to make sure dynamically loaded products appear
    scroll_page(driver)

    try:

        frag_element_list = WebDriverWait(
            driver,
            10
        ).until(
            EC.visibility_of_all_elements_located(
                (
                    By.XPATH,
                    '//li[contains(@class, "productItem")]'
                )
            )
        )

    except TimeoutException:

        print("ERROR: No products found on this page.")

        return 0


    frags_on_page = []

    for frag in frag_element_list:

        try:

            classes = (
                frag.get_attribute("class") or ""
            ).split()

            if "banner" not in classes:

                frags_on_page.append(frag)

        except StaleElementReferenceException:

            continue


    print(
        f"Products detected on page: {len(frags_on_page)}"
    )


    added_count = 0
    duplicate_count = 0


    # ========================================================
    # PROCESS PRODUCTS
    # ========================================================

    for frag in frags_on_page:

        try:

            brand = get_element_text(
                frag,
                './/span[contains(@class, "brand-name")]'
            )

            original_name = get_element_text(
                frag,
                './/span[contains(@class, "name-out-brand")]'
            )

            retail_price = get_element_text(
                frag,
                './/div[contains(@class, "was-wrapper")]'
            )

            discount = get_element_text(
                frag,
                './/span[contains(@class, "tag-item discount-label")]'
            )

            current_price = get_element_text(
                frag,
                './/div[contains(@class, "now-price")]'
            )

            coupon = get_element_text(
                frag,
                './/div[contains(@class, "coupon-tag")]'
            )

            price_after_coupon = get_element_text(
                frag,
                './/div[contains(@class, "after-price")]'
            )

            tester = get_element_text(
                frag,
                './/span[contains(@class, "tester-label")]'
            )


            # =================================================
            # EXTRACT BOTTLE SIZE
            # =================================================

            size_match = regex.search(
                size_pattern,
                original_name
            )

            if size_match:

                size = size_match.group(1).strip()

                unit = (
                    size_match.group(2)
                    .strip()
                    .lower()
                )

                # Normalize units
                if unit in [
                    "ml",
                    "milliliter",
                    "milliliters"
                ]:

                    unit = "ml"

                elif unit in [
                    "oz",
                    "fl oz",
                    "fl. oz",
                    "ounce",
                    "ounces"
                ]:

                    unit = "oz"

            else:

                size = ""
                unit = ""


            # =================================================
            # DUPLICATE CHECK
            # =================================================

            # Size is now part of the unique key.
            #
            # Example:
            #
            # Acqua di Gio 2.5 oz
            # Acqua di Gio 4.2 oz
            #
            # will be treated as different products.

            unique_id = (
                f"{brand}|{original_name}|{size}|{unit}"
            ).strip().lower()

            if not unique_id or unique_id == "|":

                continue

            if unique_id in seen_frags:

                duplicate_count += 1

                continue

            seen_frags.add(unique_id)


            # =================================================
            # CLEAN NAME
            # =================================================

            name_match = regex.match(
                name_pattern,
                original_name
            )

            if name_match:

                cleaned_name = (
                    name_match.group(2).strip()
                )

            else:

                cleaned_name = original_name


            # =================================================
            # DETERMINE TYPE
            # =================================================

            type_match = regex.search(
                type_pattern,
                original_name
            )

            if "parfum" in cleaned_name.lower():

                fragrance_type = "Parfum"

            elif type_match:

                fragrance_type = (
                    type_match.group(1)
                )

            else:

                fragrance_type = ""


            # =================================================
            # STORE
            # =================================================

            frag_brand.append(brand)
            frag_name.append(cleaned_name)
            frag_type.append(fragrance_type)

            # NEW
            frag_size.append(size)
            frag_unit.append(unit)

            frag_retail_price.append(retail_price)
            frag_discount.append(discount)
            frag_price.append(current_price)
            frag_coupon.append(coupon)
            frag_price_after_coupon.append(
                price_after_coupon
            )
            frag_tester.append(tester)

            added_count += 1


        except StaleElementReferenceException:

            continue

        except Exception as e:

            print(
                f"Error processing product: {e}"
            )

            continue


    print(
        f"New products added: {added_count}"
    )

    if duplicate_count:

        print(
            f"Duplicates skipped: {duplicate_count}"
        )

    return added_count


# ============================================================
# MAIN SCRAPER
# ============================================================

def find_frags(driver):

    page_counter = 1

    while True:

        # ====================================================
        # SCRAPE CURRENT PAGE
        # ====================================================

        scrape_current_page(
            driver,
            page_counter
        )


        # ====================================================
        # SAVE AFTER EVERY PAGE
        # ====================================================

        df = save_csv()

        print(
            f"Total unique products saved: {len(df)}"
        )


        # ====================================================
        # TEST MODE
        # ====================================================

        if TEST_MODE:

            print()
            print(
                "TEST_MODE = True"
            )
            print(
                "Stopping after the first page."
            )

            return df


        # ====================================================
        # FIND NEXT BUTTON
        # ====================================================

        print(
            "Looking for the Next page button..."
        )

        next_button = find_next_button(
            driver
        )


        if next_button is None:

            print()
            print(
                "No Next button found."
            )
            print(
                "Assuming this is the last page."
            )

            break


        # ====================================================
        # CHECK DISABLED
        # ====================================================

        if is_next_disabled(
            next_button
        ):

            print()
            print(
                "Next button is disabled."
            )
            print(
                "Last page reached."
            )

            break


        # ====================================================
        # REMEMBER CURRENT PAGE STATE
        # ====================================================

        old_url = driver.current_url

        old_first_product = ""

        try:

            old_first_product = driver.find_element(
                By.XPATH,
                '//li[contains(@class, "productItem")]'
            ).text

        except Exception:

            pass


        # ====================================================
        # CLICK NEXT
        # ====================================================

        try:

            driver.execute_script(
                """
                arguments[0].scrollIntoView({
                    block: 'center'
                });
                """,
                next_button
            )

            time.sleep(1)

            driver.execute_script(
                "arguments[0].click();",
                next_button
            )

        except Exception as e:

            print()
            print(
                f"Could not click Next: {e}"
            )

            break


        # ====================================================
        # WAIT FOR NEXT PAGE
        # ====================================================

        print(
            "Waiting for next page..."
        )

        try:

            WebDriverWait(
                driver,
                15
            ).until(
                lambda d: (
                    d.current_url != old_url
                    or
                    (
                        old_first_product
                        and
                        len(
                            d.find_elements(
                                By.XPATH,
                                '//li[contains(@class, "productItem")]'
                            )
                        ) > 0
                        and
                        d.find_element(
                            By.XPATH,
                            '//li[contains(@class, "productItem")]'
                        ).text != old_first_product
                    )
                )
            )

        except TimeoutException:

            print()
            print(
                "Next page did not appear to load."
            )

            # Sometimes the URL does not change even though
            # the products did. Check one more time.

            try:

                new_first_product = driver.find_element(
                    By.XPATH,
                    '//li[contains(@class, "productItem")]'
                ).text

                if (
                    old_first_product
                    and
                    new_first_product == old_first_product
                ):

                    print(
                        "Page appears unchanged."
                    )

                    break

            except Exception:

                pass


        time.sleep(PAGE_DELAY)

        page_counter += 1

        print()
        print(
            f"Moving to page {page_counter}..."
        )


    # ========================================================
    # FINAL SAVE
    # ========================================================

    final_df = save_csv()

    print()
    print("=" * 60)
    print("SCRAPING COMPLETE")
    print("=" * 60)
    print(
        f"Total unique products: {len(final_df)}"
    )
    print(
        "Saved to: frags.csv"
    )

    return final_df


# ============================================================
# RUN
# ============================================================

try:

    print()
    print("=" * 60)
    print("JOMASHOP FRAGRANCE SCRAPER")
    print("=" * 60)

    print(
        f"Website: {WEBSITE}"
    )

    print(
        f"Test mode: {TEST_MODE}"
    )

    driver.get(WEBSITE)


    # ========================================================
    # INITIAL POPUP
    # ========================================================

    print(
        "Waiting for page to load..."
    )

    time.sleep(4)

    try:

        driver.find_element(
            By.XPATH,
            "//body"
        ).send_keys(
            Keys.ESCAPE
        )

    except NoSuchElementException:

        pass

    time.sleep(2)


    # ========================================================
    # START
    # ========================================================

    df_frags_full = find_frags(
        driver
    )


finally:

    print()
    print(
        "Closing Chrome..."
    )

    driver.quit()

    print(
        "Done."
    )