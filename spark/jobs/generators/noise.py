"""
Each inject_* function mutates a fraction of a list of record dicts in-place
and returns the list (with some extra duplicate rows appended).

Issue coverage:
  1. Duplicate records          — same ID, slightly varied fields
  2. Null values                — missing emails, product names, order amounts
  3. Inconsistent city casing   — customers only
  4. Invalid order values       — negative total_amount; discount > total
  5. Orphan orders              — reference non-existent customer_ids
  6. Whitespace issues          — leading/trailing spaces in strings
  7. Mixed date formats         — registration_date / order_date
"""

import random
import copy

# ---------------------------------------------------------------------------
# Config: what fraction of records to corrupt for each issue type.
# ---------------------------------------------------------------------------
DUPLICATE_RATE   = 0.03
NULL_RATE        = 0.02
WHITESPACE_RATE  = 0.02
DATE_NOISE_RATE  = 0.04
CITY_CASE_RATE   = 0.05
INVALID_AMT_RATE = 0.02
ORPHAN_RATE      = 0.02

# Customer IDs outside the valid 1..100 000 range used for orphan injection.
ORPHAN_IDS = list(range(200_001, 200_101))


def _random_indices(records, rate):
    n = max(1, int(len(records) * rate))
    return random.sample(range(len(records)), n)


def _mixed_date(iso_date):
    """Return the same calendar date in a non-ISO format."""
    try:
        y, m, d = map(int, iso_date.split("-"))
        if random.randint(0, 1) == 0:
            return f"{m:02d}/{d:02d}/{y}"        # MM/DD/YYYY
        else:
            return f"{_month_abbr(m)} {d}, {y}" # Mon D, YYYY
    except Exception:
        return iso_date


def _month_abbr(m):
    return ["Jan", "Feb", "Mar", "Apr", "May", "Jun",
            "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"][m - 1]


def _add_whitespace(value):
    prefix = " " * random.randint(1, 3)
    suffix = " " * random.randint(0, 2)
    return f"{prefix}{value}{suffix}"


def inject_customers(records):
    # Duplicates are captured first, before any other mutations below.
    # This ensures the duplicate rows are captured before other noise is introduced.

    duplicates = []
    for i in _random_indices(records, DUPLICATE_RATE):
        dup = copy.deepcopy(records[i])
        dup["first_name"] = dup["first_name"] + " "  # (slight variation) trailing space - explains the duplicate row
        duplicates.append(dup)

    # Null out some email fields
    for i in _random_indices(records, NULL_RATE):
        records[i]["email"] = None

    # Inconsistent city casing
    for i in _random_indices(records, CITY_CASE_RATE):
        city = records[i]["city"]
        case_choice = random.randint(0, 2)
        if case_choice == 0:
            records[i]["city"] = city.lower()
        elif case_choice == 1:
            records[i]["city"] = city.upper()
        else:
            records[i]["city"] = city.title()

    # Add whitespace to first_name
    for i in _random_indices(records, WHITESPACE_RATE):
        records[i]["first_name"] = _add_whitespace(records[i]["first_name"])

    # Corrupt registration_date into a non-ISO format
    for i in _random_indices(records, DATE_NOISE_RATE):
        records[i]["registration_date"] = _mixed_date(records[i]["registration_date"])

    # Return the original (mutated) records with the duplicates appended at the end
    return records + duplicates


def inject_products(records):
    # Duplicates are captured first, before any other mutations below.
    # This ensures the duplicate rows are captured before other noise is introduced.
    duplicates = []
    for i in _random_indices(records, DUPLICATE_RATE):
        dup = copy.deepcopy(records[i])
        duplicates.append(dup)

    # Null out some product names
    for i in _random_indices(records, NULL_RATE):
        records[i]["product_name"] = None

    # Add whitespace to product_name or brand
    for i in _random_indices(records, WHITESPACE_RATE):
        field = random.choice(["product_name", "brand"])
        if records[i][field] is not None:
            records[i][field] = _add_whitespace(records[i][field])

    return records + duplicates


def inject_orders(records):
    # Duplicates are captured first, before any other mutations below.
    # This ensures the duplicate rows are captured before other noise is introduced.
    duplicates = []
    for i in _random_indices(records, DUPLICATE_RATE):
        dup = copy.deepcopy(records[i])
        duplicates.append(dup)

    # Null out some total_amount fields
    for i in _random_indices(records, NULL_RATE):
        records[i]["total_amount"] = None

    # Invalid amounts — either a negative total or a discount that exceeds the total
    for i in _random_indices(records, INVALID_AMT_RATE):
        if random.randint(0, 1) == 0:
            records[i]["total_amount"] = round(random.uniform(-500, -0.01), 2)
        else:
            total = records[i]["total_amount"] or 10.0
            records[i]["discount_amount"] = round(float(total) * random.uniform(1.1, 2.0), 2)

    # Orphan orders
    for i in _random_indices(records, ORPHAN_RATE):
        records[i]["customer_id"] = random.choice(ORPHAN_IDS)

    # Add whitespace to payment_method
    for i in _random_indices(records, WHITESPACE_RATE):
        records[i]["payment_method"] = _add_whitespace(records[i]["payment_method"])

    # Corrupt order_date into a non-ISO format
    for i in _random_indices(records, DATE_NOISE_RATE):
        records[i]["order_date"] = _mixed_date(records[i]["order_date"])

    return records + duplicates
