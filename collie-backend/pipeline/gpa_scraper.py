"""Read a college's average GPA from its CollegeData page.

Used only by the offline GPA job (pipeline/gpas.py), never during a student's
request. One browser is opened for the whole run and reused for every page.
"""

from __future__ import annotations

import re
import time

from selenium import webdriver
from selenium.webdriver.chrome.options import Options
from selenium.webdriver.common.by import By

PAGE_SETTLE_SECONDS = 3


def make_driver() -> webdriver.Chrome:
    options = Options()
    options.add_argument("--headless")
    options.add_argument("--disable-gpu")
    options.add_argument("--no-sandbox")
    options.add_argument("--disable-dev-shm-usage")
    options.add_argument("--window-size=1920,1080")
    driver = webdriver.Chrome(options=options)
    driver.set_page_load_timeout(30)
    return driver


def extract_gpa_number(text: str) -> float | None:
    """First number in the text that looks like a GPA (0–5), else None."""
    for match in re.finditer(r"\d+(?:\.\d{1,2})?", text):
        value = float(match.group())
        if 0 < value <= 5:
            return value
    return None


def read_gpa(driver: webdriver.Chrome, url: str) -> float | None:
    """Open a CollegeData college page and return its average GPA, or None."""
    driver.get(url)
    try:
        driver.find_element(By.ID, "onetrust-accept-btn-handler").click()
    except Exception:  # cookie banner not shown
        pass
    time.sleep(PAGE_SETTLE_SECONDS)

    titles = driver.find_elements(By.CLASS_NAME, "TitleValue_title__2-afK")
    values = driver.find_elements(By.CLASS_NAME, "TitleValue_value__1JT0d")
    for title, value in zip(titles, values):
        if "average gpa" in title.text.lower():
            gpa = extract_gpa_number(value.text)
            if gpa is not None:
                return gpa

    labels = driver.find_elements(By.CLASS_NAME, "cd-table__cell-label")
    values = driver.find_elements(By.CLASS_NAME, "cd-table__cell-value")
    for label, value in zip(labels, values):
        if "GPA" in label.text:
            gpa = extract_gpa_number(value.text)
            if gpa is not None:
                return gpa
    return None
