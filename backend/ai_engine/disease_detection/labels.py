"""The 38 PlantVillage-style classes a disease classifier can output.

Names are the canonical PlantVillage folder labels (`Crop___Disease`) so any model
trained on that public dataset maps onto this list without renaming. Each label also
carries the crop, a human-readable disease name, a `healthy` flag, and a short
management note that the API surfaces alongside the prediction.

NOTICE: the notes are general guidance for a farmer-facing app, not a lab diagnosis.
Confirmatory diagnosis should come from a local agriculture officer / lab.
"""
from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class DiseaseLabel:
    id: str          # canonical PlantVillage class name
    crop: str
    disease: str     # human readable
    healthy: bool
    advice: str


def _l(label_id: str, crop: str, disease: str, advice: str, healthy: bool = False) -> DiseaseLabel:
    return DiseaseLabel(id=label_id, crop=crop, disease=disease, healthy=healthy, advice=advice)


LABELS: list[DiseaseLabel] = [
    # --- Apple
    _l("Apple___Apple_scab", "Apple", "Apple scab",
       "Remove and destroy fallen leaves; prune for airflow; apply protectant fungicide at green-tip."),
    _l("Apple___Black_rot", "Apple", "Black rot",
       "Prune out cankers 15 cm below the lesion, disinfect tools between cuts; fungicide at leaf emergence."),
    _l("Apple___Cedar_apple_rust", "Apple", "Cedar apple rust",
       "Rust needs juniper hosts nearby - remove them or plant resistant cultivars; spray at pink-bud."),
    _l("Apple___healthy", "Apple", "Healthy", "No symptoms detected. Keep scouting weekly.", healthy=True),
    # --- Blueberry
    _l("Blueberry___healthy", "Blueberry", "Healthy", "No symptoms detected.", healthy=True),
    # --- Cherry
    _l("Cherry_(including_sour)___Powdery_mildew", "Cherry", "Powdery mildew",
       "Open the canopy, avoid late-N fertiliser; sulphur or myclobutanil sprays at first signs."),
    _l("Cherry_(including_sour)___healthy", "Cherry", "Healthy", "No symptoms detected.", healthy=True),
    # --- Corn
    _l("Corn___Cercospora_leaf_spot Gray_leaf_mold", "Corn", "Grey leaf spot",
       "Rotate away from residue-borne inoculum, bury residue; choose tolerant hybrids next season."),
    _l("Corn___Common_rust", "Corn", "Common rust",
       "Usually tolerable on field corn; monitor pustules and scout the whorl stage weekly."),
    _l("Corn___Northern_Leaf_Blight", "Corn", "Northern leaf blight",
       "Resistant hybrids plus rotation; fungicide if lesions reach the ear leaf before pollination."),
    _l("Corn___healthy", "Corn", "Healthy", "No symptoms detected.", healthy=True),
    # --- Grape
    _l("Grape___Black_rot", "Grape", "Grape black rot",
       "Remove mummified berries, improve airflow; protectant sprays from bunch closure onwards."),
    _l("Grape___Esca_(Black_Measles)", "Grape", "Esca (black measles)",
       "Trunk disease: cut back to healthy wood and disinfect wounds; no curative spray exists."),
    _l("Grape___Leaf_blight_(Isariopsis_Leaf_Spot)", "Grape", "Grape leaf blight",
       "Clear leaf litter, balanced nutrition; copper sprays during wet spells."),
    _l("Grape___healthy", "Grape", "Healthy", "No symptoms detected.", healthy=True),
    # --- Orange
    _l("Orange___Haunglongbing_(Citrus_greening)", "Orange", "Huanglongbing / citrus greening",
       "PSGLD-vector managed: control citrus psyllid, remove infected trees, use certified budwood."),
    # --- Peach
    _l("Peach___Bacterial_spot", "Peach", "Bacterial spot",
       "Use resistant rootstock/cultivar; copper + bactericide at dormancy and petal fall."),
    _l("Peach___healthy", "Peach", "Healthy", "No symptoms detected.", healthy=True),
    # --- Bell pepper
    _l("Pepper,_bell___Bacterial_spot", "Bell pepper", "Bacterial spot",
       "Plant certified seed, avoid wetting foliage, copper bactericide plus 2-3 year rotation."),
    _l("Pepper,_bell___healthy", "Bell pepper", "Healthy", "No symptoms detected.", healthy=True),
    # --- Potato
    _l("Potato___Early_blight", "Potato", "Early blight",
       "Remove infected lower leaves, adequate potash, mancozeb protectant at 10-14 day intervals."),
    _l("Potato___Late_blight", "Potato", "Late blight",
       "Urgent: destroy infected plants, apply systemic fungicide, hill-up tubers, scout daily."),
    _l("Potato___healthy", "Potato", "Healthy", "No symptoms detected.", healthy=True),
    # --- Others
    _l("Raspberry___healthy", "Raspberry", "Healthy", "No symptoms detected.", healthy=True),
    _l("Soybean___healthy", "Soybean", "Healthy", "No symptoms detected.", healthy=True),
    _l("Squash___Powdery_mildew", "Squash", "Powdery mildew",
       "Spread plantings for airflow, avoid overhead irrigation at dusk; sulphur or potassium bicarbonate."),
    _l("Strawberry___Leaf_scorch", "Strawberry", "Leaf scorch",
       "Remove scorched leaves after harvest, replant with runners from disease-free stock."),
    _l("Strawberry___healthy", "Strawberry", "Healthy", "No symptoms detected.", healthy=True),
    # --- Tomato (10 classes)
    _l("Tomato___Bacterial_spot", "Tomato", "Bacterial spot",
       "Certified seed, copper bactericide early, keep foliage dry, no tomato-on-tomato rotation."),
    _l("Tomato___Early_blight", "Tomato", "Tomato early blight",
       "Mulch and stake, remove lower leaves, chlorothalonil protectant from first spots."),
    _l("Tomato___Late_blight", "Tomato", "Tomato late blight",
       "Urgent: rogue plants fast, systemic fungicide, avoid evening irrigation; report to your agri officer."),
    _l("Tomato___Leaf_Mold", "Tomato", "Leaf mold",
       "Lower humidity in the tunnel, vent promptly, remove infected leaves, resistant cultivars."),
    _l("Tomato___Septoria_leaf_spot", "Tomato", "Septoria leaf spot",
       "Strip soil-contact leaves, rotate 2+ years, copper sprays every 7-10 days in humid weather."),
    _l("Tomato___Spider_mites Two-spotted_spider_mite", "Tomato", "Two-spotted spider mites",
       "Rise humidity, release predatory mites, insecticidal soap on leaf undersides (miticide, not insecticide)."),
    _l("Tomato___Target_Spot", "Tomato", "Target spot",
       "Improve spacing and airflow, remove infected fruit/leaves, protectant fungicide in wet season."),
    _l("Tomato___Tomato_Yellow_Leaf_Curl_Virus", "Tomato", "Tomato yellow leaf curl virus",
       "Whitefly control (yellow sticky traps, nets) and TYLCV-tolerant hybrids; rogue infected plants."),
    _l("Tomato___Tomato_mosaic_virus", "Tomato", "Tomato mosaic virus",
       "Sterilise tools/hands, use resistant seed; no chemical cure - remove infected plants."),
    _l("Tomato___healthy", "Tomato", "Healthy", "No symptoms detected.", healthy=True),
]

LABEL_IDS: list[str] = [label.id for label in LABELS]
LABEL_BY_ID: dict[str, DiseaseLabel] = {label.id: label for label in LABELS}
NUM_CLASSES = len(LABELS)

#: Folder names as they appear in the public PlantVillage `data.zip` (mohanty/PlantVillage)
#: that differ from the catalog ids above. Mapping them onto one catalog id keeps the
#: trainer, the model card and the API agreeing on a single label per class.
DATASET_ALIASES: dict[str, str] = {
    "Corn_(maize)___Cercospora_leaf_spot Gray_leaf_spot": "Corn___Cercospora_leaf_spot Gray_leaf_mold",
    "Corn_(maize)___Common_rust_": "Corn___Common_rust",
    "Corn_(maize)___Northern_Leaf_Blight": "Corn___Northern_Leaf_Blight",
    "Corn_(maize)___healthy": "Corn___healthy",
}

#: Label sets used when the farmer gives a crop hint (re-ranking only, never invention).
CROP_ALIASES: dict[str, str] = {
    "apple": "Apple", "cherry": "Cherry", "corn": "Corn", "maize": "Corn",
    "grape": "Grape", "orange": "Orange", "citrus": "Orange", "mosambi": "Orange",
    "peach": "Peach", "capsicum": "Bell pepper", "bellpepper": "Bell pepper",
    "bell pepper": "Bell pepper", "potato": "Potato", "aloo": "Potato",
    "raspberry": "Raspberry", "soybean": "Soybean", "soyabean": "Soybean",
    "squash": "Squash", "pumpkin": "Squash", "strawberry": "Strawberry",
    "tomato": "Tomato", "tamatar": "Tomato", "blueberry": "Blueberry",
}


def normalize(value: str) -> str:
    """Loose key used for lookups across naming variants (`Tomato - Late Blight`)."""
    return "".join(ch for ch in (value or "").lower() if ch.isalnum())


def get_label(label_id: str) -> DiseaseLabel | None:
    """Exact PlantVillage id first, then a known dataset alias, then a tolerant match."""
    if label_id in LABEL_BY_ID:
        return LABEL_BY_ID[label_id]
    alias = DATASET_ALIASES.get(label_id)
    if alias is not None:
        return LABEL_BY_ID.get(alias)
    wanted = normalize(label_id)
    for label in LABELS:
        if wanted in (normalize(label.id), normalize(label.disease), normalize(label.crop)):
            return label
    return None


def canonical_id(value: str) -> str | None:
    """Catalog id for a PlantVillage dataset folder name (or a catalog id itself).

    Returns None for names outside the catalog, so callers can report them instead of
    silently inventing a class.
    """
    if value in LABEL_BY_ID:
        return value
    alias = DATASET_ALIASES.get(value)
    if alias in LABEL_BY_ID:
        return alias
    label = get_label(value)
    return label.id if label else None


def is_known_label(label_id: str) -> bool:
    return get_label(label_id) is not None


def pretty_name(label_id: str) -> str:
    label = get_label(label_id)
    return label.disease if label else (label_id or "unknown")


def advice_for(label_id: str) -> str:
    label = get_label(label_id)
    return label.advice if label else ""


def is_healthy(label_id: str) -> bool:
    label = get_label(label_id)
    return bool(label and label.healthy)


def labels_for_crop(crop_hint: str) -> list[DiseaseLabel]:
    """Subset of classes belonging to a hinted crop ([] when the crop is not in the list)."""
    crop = CROP_ALIASES.get(normalize(crop_hint)) or CROP_ALIASES.get((crop_hint or "").strip().lower())
    if crop is None:
        # tolerant: match any label whose crop starts with the hint
        hint = normalize(crop_hint)
        return [label for label in LABELS if hint and normalize(label.crop).startswith(hint)]
    return [label for label in LABELS if label.crop == crop]


def validate_label_set(candidate_ids: list[str]) -> dict:
    """Compare a model's own label list against this catalog (used at load time)."""
    known = {normalize(label.id) for label in LABELS}
    missing = [c for c in candidate_ids if normalize(c) not in known]
    extra = [id_ for id_ in LABEL_IDS if normalize(id_) not in {normalize(c) for c in candidate_ids}]
    return {
        "expected_classes": NUM_CLASSES,
        "model_classes": len(candidate_ids),
        "unmapped_model_labels": missing,
        "catalog_labels_absent_from_model": extra,
    }
