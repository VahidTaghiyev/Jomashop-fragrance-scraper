#!/usr/bin/env python3
# coding: utf-8
#This version takes hover image url 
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

WEBSITE = "https://www.jomashop.com/fragrances.html"

# True  = scrape only first page
# False = scrape all pages
TEST_MODE = False

# Delay between pages
PAGE_DELAY = 2


# ============================================================
# START CHROME
# ============================================================

chrome_options = webdriver.ChromeOptions()

# Uncomment if you want Chrome to run invisibly:
# chrome_options.add_argument("--headless=new")

chrome_options.add_argument("--window-size=1280,1440")

# Modern Selenium automatically manages ChromeDriver
driver = webdriver.Chrome(options=chrome_options)


# ============================================================
# DATA STORAGE
# ============================================================

frag_brand = []
frag_name = []
frag_type = []

frag_retail_price = []
frag_discount = []
frag_price = []
frag_coupon = []
frag_price_after_coupon = []

frag_tester = []

frag_image_url = []
frag_product_url = []

# Used to prevent duplicates
seen_frags = set()


# ============================================================
# REGEX PATTERNS
# ============================================================

name_pattern = regex.compile(
    r"^(?:(Men's|Ladies|Unisex)\s+)?"
    r"(?:-\s*)?"
    r"([^/]+?)"
    r"(?=\s?Spray\s?|\s*/|\s+by|\s+\(|\s+\d+\.\d+|"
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


# ============================================================
# GET TEXT SAFELY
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
# GET IMAGE URL
# ============================================================

def get_image_url(element):

    try:

        # Target the default (pre-hover) image specifically
        img = None

        # Primary: match on the "first" image class Jomashop uses
        try:
            img = element.find_element(
                By.XPATH,
                './/span[contains(@class, "productImageRatio")]'
                '//img[contains(@class, "firstProductImg")]'
            )
        except NoSuchElementException:
            pass

        # Fallback: match on id ending in "-first"
        if img is None:
            try:
                img = element.find_element(
                    By.XPATH,
                    './/img[contains(@id, "-first")]'
                )
            except NoSuchElementException:
                pass

        # Last resort: just grab the first <img> in the card
        if img is None:
            img = element.find_element(By.XPATH, ".//img")

        attributes = [
            "src",
            "data-src",
            "data-original",
            "data-lazy-src",
            "data-image",
            "data-image-url"
        ]

        for attribute in attributes:

            url = img.get_attribute(attribute)

            if url and not url.startswith("data:"):
                return url.strip()

        srcset = img.get_attribute("srcset")

        if srcset:
            sources = srcset.split(",")
            if sources:
                largest_source = sources[-1].strip()
                url = largest_source.split(" ")[0]
                if url:
                    return url.strip()

    except (NoSuchElementException, StaleElementReferenceException):
        pass

    return ""

# ============================================================
# GET PRODUCT URL
# ============================================================

def get_product_url(element):

    try:

        # Find links inside the product card
        links = element.find_elements(
            By.XPATH,
            ".//a[@href]"
        )

        for link in links:

            href = link.get_attribute("href")

            if href:

                href = href.strip()

                # Ignore non-product links
                if (
                    href.startswith("http://")
                    or href.startswith("https://")
                ):

                    return href

    except (
        NoSuchElementException,
        StaleElementReferenceException
    ):

        pass

    return ""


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
# FIND NEXT BUTTON
# ============================================================

def find_next_button(driver):

    next_xpaths = [

        # Original pagination
        "//li[contains(@class, 'pagination-next')]//a",

        # Text
        "//a[contains(normalize-space(.), 'Next')]",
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

        # Check parent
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
# SAVE CSV
# ============================================================

def save_csv():

    max_length = max(
        len(frag_brand),
        len(frag_name),
        len(frag_type),
        len(frag_retail_price),
        len(frag_discount),
        len(frag_price),
        len(frag_coupon),
        len(frag_price_after_coupon),
        len(frag_tester),
        len(frag_image_url),
        len(frag_product_url)
    )

    columns = [
        frag_brand,
        frag_name,
        frag_type,
        frag_retail_price,
        frag_discount,
        frag_price,
        frag_coupon,
        frag_price_after_coupon,
        frag_tester,
        frag_image_url,
        frag_product_url
    ]

    for column in columns:

        while len(column) < max_length:

            column.append("")


    df = pd.DataFrame({

        "BRAND": frag_brand,

        "NAME": frag_name,

        "TYPE": frag_type,

        "RETAIL_PRICE": frag_retail_price,

        "DISCOUNT": frag_discount,

        "PRICE": frag_price,

        "COUPON": frag_coupon,

        "PRICE_AFTER_COUPON": frag_price_after_coupon,

        "TESTER": frag_tester,

        "IMAGE_URL": frag_image_url,

        "PRODUCT_URL": frag_product_url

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


    # --------------------------------------------------------
    # Scroll
    # --------------------------------------------------------

    scroll_page(driver)


    # --------------------------------------------------------
    # Find products
    # --------------------------------------------------------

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

        print(
            "ERROR: No products found on this page."
        )

        return 0


    # Remove banner elements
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
        f"Products detected: {len(frags_on_page)}"
    )


    added_count = 0
    duplicate_count = 0


    # ========================================================
    # PROCESS EACH PRODUCT
    # ========================================================

    for frag in frags_on_page:

        try:

            # ------------------------------------------------
            # BASIC PRODUCT INFORMATION
            # ------------------------------------------------

            brand = get_element_text(
                frag,
                './/span[contains(@class, "brand-name")]'
            )

            original_name = get_element_text(
                frag,
                './/span[contains(@class, "name-out-brand")]'
            )


            # ------------------------------------------------
            # PRICES
            # ------------------------------------------------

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


            # ------------------------------------------------
            # TESTER
            # ------------------------------------------------

            tester = get_element_text(
                frag,
                './/span[contains(@class, "tester-label")]'
            )


            # ------------------------------------------------
            # IMAGE
            # ------------------------------------------------

            image_url = get_image_url(
                frag
            )


            # ------------------------------------------------
            # PRODUCT URL
            # ------------------------------------------------

            product_url = get_product_url(
                frag
            )


            # ------------------------------------------------
            # DUPLICATE CHECK
            # ------------------------------------------------

            unique_id = (
                f"{brand}|{original_name}"
            ).strip().lower()


            if not unique_id or unique_id == "|":

                continue


            if unique_id in seen_frags:

                duplicate_count += 1

                continue


            seen_frags.add(
                unique_id
            )


            # ------------------------------------------------
            # CLEAN NAME
            # ------------------------------------------------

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


            # ------------------------------------------------
            # DETERMINE TYPE
            # ------------------------------------------------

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


            # ------------------------------------------------
            # ADD TO LISTS
            # ------------------------------------------------

            frag_brand.append(
                brand
            )

            frag_name.append(
                cleaned_name
            )

            frag_type.append(
                fragrance_type
            )

            frag_retail_price.append(
                retail_price
            )

            frag_discount.append(
                discount
            )

            frag_price.append(
                current_price
            )

            frag_coupon.append(
                coupon
            )

            frag_price_after_coupon.append(
                price_after_coupon
            )

            frag_tester.append(
                tester
            )

            frag_image_url.append(
                image_url
            )

            frag_product_url.append(
                product_url
            )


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

        # ----------------------------------------------------
        # SCRAPE PAGE
        # ----------------------------------------------------

        scrape_current_page(
            driver,
            page_counter
        )


        # ----------------------------------------------------
        # SAVE DATA
        # ----------------------------------------------------

        df = save_csv()


        print(
            f"Total products saved: {len(df)}"
        )


        # ----------------------------------------------------
        # TEST MODE
        # ----------------------------------------------------

        if TEST_MODE:

            print()
            print(
                "TEST_MODE = True"
            )

            print(
                "Stopping after first page."
            )

            return df


        # ----------------------------------------------------
        # FIND NEXT
        # ----------------------------------------------------

        print(
            "Looking for Next button..."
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
                "Assuming last page."
            )

            break


        # ----------------------------------------------------
        # CHECK DISABLED
        # ----------------------------------------------------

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


        # ----------------------------------------------------
        # REMEMBER CURRENT PAGE
        # ----------------------------------------------------

        old_url = driver.current_url

        old_first_product = ""


        try:

            old_first_product = driver.find_element(
                By.XPATH,
                '//li[contains(@class, "productItem")]'
            ).text

        except Exception:

            pass


        # ----------------------------------------------------
        # CLICK NEXT
        # ----------------------------------------------------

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


        # ----------------------------------------------------
        # WAIT FOR NEXT PAGE
        # ----------------------------------------------------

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

            break


        time.sleep(
            PAGE_DELAY
        )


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


    # --------------------------------------------------------
    # OPEN WEBSITE
    # --------------------------------------------------------

    driver.get(
        WEBSITE
    )


    print(
        "Waiting for page to load..."
    )

    time.sleep(6)


    # --------------------------------------------------------
    # CLOSE POPUP
    # --------------------------------------------------------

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


    # --------------------------------------------------------
    # START SCRAPER
    # --------------------------------------------------------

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