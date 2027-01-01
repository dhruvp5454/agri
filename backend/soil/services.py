"""Soil classification thresholds and general, clearly-labelled improvement advice.

SOIL_RANGES is the single documented source of thresholds used by the
serializer `rating` field and the guidance engine below.
"""
from decimal import Decimal

DISCLAIMER = "For precise recommendations, get a laboratory soil test."

# low  = value < low_max          -> "low"
# high = value > high_min         -> "high"
# otherwise      -> "medium"
SOIL_RANGES = {
    "ph": {
        "low_max": Decimal("5.5"), "high_min": Decimal("7.5"),
        "labels": {"low": "acidic", "medium": "neutral", "high": "alkaline"},
        "note": "Ideal crop range is roughly 5.5-7.5.",
    },
    "nitrogen": {"low_max": Decimal("40"), "high_min": Decimal("100"), "unit": "ppm"},
    "phosphorus": {"low_max": Decimal("10"), "high_min": Decimal("25"), "unit": "ppm"},
    "potassium": {"low_max": Decimal("100"), "high_min": Decimal("280"), "unit": "ppm"},
    "organic_carbon": {"low_max": Decimal("0.5"), "high_min": Decimal("0.75"), "unit": "%"},
    "sulfur": {"low_max": Decimal("10"), "high_min": Decimal("20"), "unit": "ppm"},
    "zinc": {"low_max": Decimal("0.6"), "high_min": Decimal("1.0"), "unit": "ppm"},
    "iron": {"low_max": Decimal("2.5"), "high_min": Decimal("4.5"), "unit": "ppm"},
    "ec": {
        "low_max": Decimal("2"), "high_min": Decimal("4"), "unit": "dS/m",
        "labels": {"low": "non-saline", "medium": "moderately saline", "high": "saline/sodic risk"},
    },
}

GUIDANCE_RULES = {
    "ph": {
        "low": "Soil is acidic. General practice: agricultural lime (or dolomite) worked in "
               "before the next season raises pH gradually.",
        "high": "Soil is alkaline. General practice: gypsum, organic matter and acidifying "
                "residues (e.g. composted farm waste) help lower pH over time.",
    },
    "ec": {
        "high": "Salinity/sodicity is high. General practice: gypsum for sodic soils plus "
                "good drainage and leaching irrigation; avoid fertiliser over-doses.",
        "medium": "Moderate salinity. General practice: keep soil moist, improve drainage and "
                  "reduce salty water/fertiliser inputs.",
    },
    "organic_carbon": {
        "low": "Organic carbon is low. General practice: add farmyard compost/green manure and "
               "retain crop residues; consider dhaincha or sunhemp as green manure.",
    },
    "nitrogen": {
        "low": "Available nitrogen is low. General practice: legume rotation or green manure, "
               "and split nitrogen application during the growing season.",
        "high": "Available nitrogen is high. General practice: skip nitrogen this season and "
                "grow a nitrogen-feeding legume.",
    },
    "phosphorus": {
        "low": "Available phosphorus is low. General practice: single super phosphate or DAP "
               "basal placement, and rock phosphate for acidic soils.",
        "high": "Available phosphorus is high. General practice: withhold P fertiliser and "
                "retest after one or two seasons.",
    },
    "potassium": {
        "low": "Available potassium is low. General practice: muriate of potash (MOP) as basal "
               "dose; consider poultry manure which is K-rich.",
        "high": "Available potassium is high. General practice: no K fertiliser needed; retest "
                "periodically.",
    },
    "sulfur": {
        "low": "Sulphur is low. General practice: gypsum or sulphur-bearing fertilisers.",
    },
    "zinc": {
        "low": "Zinc is low. General practice: zinc sulphate soil application or foliar spray "
               "in crop-specific deficiency stages.",
    },
    "iron": {
        "low": "Iron is low. General practice: chelated iron foliar application; iron chlorosis "
               "is common in high-pH soils, so address pH too.",
    },
}


def classify(field, value):
    """Return 'low' | 'medium' | 'high' for a soil parameter (None if value missing)."""
    if value is None:
        return None
    spec = SOIL_RANGES[field]
    value = Decimal(str(value))
    if value < spec["low_max"]:
        level = "low"
    elif value > spec["high_min"]:
        level = "high"
    else:
        level = "medium"
    return level


def rating_for(soil_test):
    """{field: level} dict for all non-null parameters of a SoilTest row."""
    ratings = {}
    for field in SOIL_RANGES:
        level = classify(field, getattr(soil_test, field, None))
        if level is not None:
            ratings[field] = level
    return ratings


def build_guidance(soil_test):
    """Clearly-labelled general advice derived from the measured values."""
    ratings = rating_for(soil_test)
    guidance = []

    ph_level = ratings.get("ph")
    if ph_level and ph_level in GUIDANCE_RULES["ph"]:
        guidance.append(GUIDANCE_RULES["ph"][ph_level])
    for field in ("ec", "organic_carbon", "nitrogen", "phosphorus", "potassium",
                  "sulfur", "zinc", "iron"):
        level = ratings.get(field)
        if not level:
            continue
        rule = GUIDANCE_RULES.get(field, {}).get(level)
        if rule:
            guidance.append(rule)

    if not guidance:
        guidance.append("All measured parameters are within medium ranges - maintain "
                        "balanced organic inputs and regular rotation.")
    guidance = [
        "[general guidance, not a lab prescription] " + text for text in guidance
    ]
    return {
        "soil_test": soil_test.id,
        "test_date": soil_test.test_date,
        "ratings": ratings,
        "guidance": guidance,
        "disclaimer": DISCLAIMER,
    }
