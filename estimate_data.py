"""Planning-level budget for a new single-family home in Florida: land + construction.

Data
  Construction price per sq ft: U.S. Census Bureau, Characteristics of New Housing 2025,
    median contract price per square foot of new contractor-built single-family
    houses started, South region (excludes the value of the lot). Census publishes
    this by region only, so one value covers all of Florida.
  Cost split: NAHB, "Cost of Constructing a Home - 2024" (January 2025), national averages.
  Local land value: U.S. Census Bureau, ACS 2020-2024 5-year, table B25077
    (median value of owner-occupied homes) by ZIP code tabulation area,
    saved in data/fl_zip_home_values.csv.

Finish factors, lot-size factors, the low/high bands and the contingency rate are
planning assumptions, not survey data. The land value is a rough rule of thumb:
the national lot share of a new-home price (NAHB: 13.7%) applied to the ZIP's
median home value. It is not a price for any particular lot.
"""
import csv
import os

CONSTRUCTION_PSF = 157.30          # Census 2025, South region median
US_MEDIAN_PER_SQFT = 171.57

FINISH_LEVELS = {
    "basic": {"name": "Basic", "factor": 0.85},
    "standard": {"name": "Standard", "factor": 1.00},
    "premium": {"name": "Premium", "factor": 1.35},
}

LOT_SIZES = {
    "small": {"name": "Small lot", "factor": 0.7},
    "typical": {"name": "Typical lot", "factor": 1.0},
    "large": {"name": "Large lot", "factor": 1.8},
    "owned": {"name": "Own the land", "factor": 0.0},
}

LAND_SHARE = 0.137                 # NAHB 2024: finished lot cost share of sale price
LAND_LOW, LAND_HIGH = 0.6, 1.6     # land is very uncertain, so the band is wide
LOW_FACTOR = 0.85
HIGH_FACTOR = 1.20
CONTINGENCY_RATE = 0.10

# NAHB 2024: overhead 5.7% and profit 11.0% of sale price, construction 64.4%
BUILDER_SHARE = (5.7 + 11.0) / (64.4 + 5.7 + 11.0)

STAGES = [
    ("Site work, permits & design fees", 7.6),
    ("Foundations", 10.5),
    ("Framing (incl. roof structure)", 16.6),
    ("Exterior finishes (walls, roofing, windows)", 13.4),
    ("Plumbing, electrical & HVAC rough-in", 19.2),
    ("Interior finishes", 24.1),
    ("Landscaping, driveway & final steps", 6.5),
    ("Other", 2.1),
]

NOT_INCLUDED = [
    "Loan interest and closing costs",
    "Demolition of an existing building",
    "Well, septic or unusual utility connections",
    "Extra foundation work for poor soil, fill or flood zone",
    "Flood or wind insurance",
    "Furniture and moving costs",
]

MIN_AREA, MAX_AREA = 400, 10000
MIN_FLOORS, MAX_FLOORS = 1, 3
MIN_PSF, MAX_PSF = 50, 1500
FL_ZIP_MIN, FL_ZIP_MAX = 32003, 34997
TOP_CODED = 2_000_001   # ACS reports "$2,000,000 or more" as one value

_ZIP_VALUES = {}


def _load_zip_values():
    path = os.path.join(os.path.dirname(os.path.abspath(__file__)),
                        "data", "fl_zip_home_values.csv")
    with open(path, newline="", encoding="utf-8") as f:
        for row in csv.DictReader(f):
            _ZIP_VALUES[row["zip"]] = int(row["median_home_value"])


_load_zip_values()


def _number(value, label, low, high):
    try:
        number = float(value)
    except (TypeError, ValueError):
        raise ValueError(f"{label} is required.")
    if not (low <= number <= high):   # also rejects nan and inf
        raise ValueError(f"{label} must be between {low:,} and {high:,}.")
    return number


def lookup_zip(zip_code):
    """Return (median home value, exact?) for a Florida ZIP code."""
    z = str(zip_code or "").strip()
    if not (len(z) == 5 and z.isdigit()):
        raise ValueError("Enter a 5-digit Florida ZIP code.")
    if not FL_ZIP_MIN <= int(z) <= FL_ZIP_MAX:
        raise ValueError("This tool covers Florida ZIP codes only (32003-34997).")
    if z in _ZIP_VALUES:
        return _ZIP_VALUES[z], True
    near = [v for k, v in _ZIP_VALUES.items() if k[:3] == z[:3]]
    if not near:
        raise ValueError("No data for this ZIP code. Try a nearby ZIP code.")
    near.sort()
    return near[len(near) // 2], False


def estimate(zip_code, area, floors, finish, lot, custom_psf=None):
    if finish not in FINISH_LEVELS:
        raise ValueError("Unknown finish level.")
    if lot not in LOT_SIZES:
        raise ValueError("Unknown lot size.")
    area = _number(area, "Living area (sq ft)", MIN_AREA, MAX_AREA)
    floors = _number(floors, "Number of floors", MIN_FLOORS, MAX_FLOORS)
    if not floors.is_integer():
        raise ValueError("Number of floors must be a whole number.")
    zip_value, exact = lookup_zip(zip_code)

    custom = custom_psf not in (None, "")
    if custom:
        psf = _number(custom_psf, "Your price per sq ft", MIN_PSF, MAX_PSF)
    else:
        psf = CONSTRUCTION_PSF * FINISH_LEVELS[finish]["factor"]

    build_mid = area * psf
    builder = build_mid * BUILDER_SHARE
    hard = build_mid - builder
    breakdown = [{"name": n, "amount": round(hard * s / 100)} for n, s in STAGES]
    breakdown.append({"name": "Builder overhead & profit", "amount": round(builder)})

    land_mid = zip_value * LAND_SHARE * LOT_SIZES[lot]["factor"]
    contingency = build_mid * CONTINGENCY_RATE

    return {
        "zip": str(zip_code).strip(),
        "zip_exact": exact,
        "zip_median_value": zip_value,
        "zip_top_coded": zip_value >= TOP_CODED,
        "price_per_sqft": round(psf, 2),
        "custom_price": custom,
        "area": round(area),
        "floors": int(floors),
        "finish_name": FINISH_LEVELS[finish]["name"],
        "lot_name": LOT_SIZES[lot]["name"],
        "land": {"low": round(land_mid * LAND_LOW), "mid": round(land_mid),
                 "high": round(land_mid * LAND_HIGH)},
        "build": {"low": round(build_mid * LOW_FACTOR), "mid": round(build_mid),
                  "high": round(build_mid * HIGH_FACTOR)},
        "total": {
            "low": round(land_mid * LAND_LOW + build_mid * LOW_FACTOR),
            "mid": round(land_mid + build_mid),
            "high": round(land_mid * LAND_HIGH + build_mid * HIGH_FACTOR),
        },
        "contingency": round(contingency),
        "budget": round(land_mid + build_mid + contingency),
        "breakdown": breakdown,
        "not_included": NOT_INCLUDED,
    }
