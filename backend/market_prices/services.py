"""Live mandi price fetch from data.gov.in (Agmarknet).

Never fabricates data: when MARKET_DATA_API_KEY is not configured (or the
upstream feed fails) we raise ServiceUnavailableError so the API answers 503
and the UI shows an honest "live feed unavailable" state.
"""
import json
import logging
import urllib.error
import urllib.parse
import urllib.request
from datetime import datetime
from decimal import Decimal, InvalidOperation

from django.conf import settings
from django.db import transaction
from django.utils import timezone

from core.exceptions import ServiceUnavailableError
from market_prices.models import MarketPrice

logger = logging.getLogger(__name__)

# Agmarknet "Daily Mandi Price" resource on data.gov.in.
AGMARKNET_RESOURCE_ID = "3b01bcb8-0b14-4dcf-8d01-8330244f16ec"
AGMARKNET_ENDPOINT = f"https://api.data.gov.in/resource/{AGMARKNET_RESOURCE_ID}"
REQUEST_TIMEOUT_SECONDS = 15


def _pick(record, *keys, default=""):
    for key in keys:
        value = record.get(key)
        if value not in (None, ""):
            return str(value).strip()
    return default


def _to_decimal(value):
    try:
        return Decimal(str(value).replace(",", "").strip())
    except (InvalidOperation, ValueError, TypeError):
        return None


def _parse_record(record):
    """Map one data.gov.in agmarknet record to MarketPrice field values.

    Field naming on this resource has drifted over the years, so accept the
    documented variants and skip records we cannot parse honestly.
    """
    crop = _pick(record, "Commodity", "commodity")
    market = _pick(record, "Market", "market", "Mandi_Name", "mandi")
    state = _pick(record, "State", "State_Name", "state")
    district = _pick(record, "District", "District_Name", "district")
    date_raw = _pick(record, "Arrival_Date", "arriv_date", "Market_Date", "price_village_date")
    modal = _to_decimal(_pick(record, "Modal_Price", "modal_price"))
    minimum = _to_decimal(_pick(record, "Min_Price", "min_price"))
    maximum = _to_decimal(_pick(record, "Max_Price", "max_price"))
    if not crop or not market or modal is None or modal <= 0:
        return None
    obs_date = None
    for fmt in ("%d/%m/%Y", "%Y-%m-%d"):
        try:
            obs_date = datetime.strptime(date_raw, fmt).date()
            break
        except (ValueError, TypeError):
            continue
    if obs_date is None:
        return None
    minimum = minimum if minimum is not None and minimum > 0 else modal
    maximum = maximum if maximum is not None and maximum > 0 else modal
    return {
        "crop_name": crop,
        "market": market,
        "state": state,
        "district": district,
        "min_price": min(minimum, modal),
        "max_price": max(maximum, modal),
        "modal_price": modal,
        "unit": MarketPrice.Unit.QUINTAL,
        "obs_date": obs_date,
        "source": MarketPrice.SOURCE_AGMARKNET,
    }


def fetch_live_prices(crop, state=""):
    """Fetch current mandi prices for `crop` (optionally within `state`).

    Returns a list of MarketPrice rows upserted from the feed. Raises
    ServiceUnavailableError (HTTP 503) when no API key is configured or the
    upstream call fails - never returns invented data.
    """
    api_key = getattr(settings, "MARKET_DATA_API_KEY", "")
    if not api_key:
        raise ServiceUnavailableError(
            "Live mandi prices are unavailable: MARKET_DATA_API_KEY is not configured. "
            "Sample data is clearly labelled with is_sample_data=true."
        )
    if not crop:
        raise ServiceUnavailableError("A crop name is required for a live price fetch.")

    params = {
        "api-key": api_key,
        "format": "json",
        "limit": 1000,
        "filters[Commodity]": crop,
    }
    if state:
        params["filters[State]"] = state
    url = AGMARKNET_ENDPOINT + "?" + urllib.parse.urlencode(params)

    try:
        request = urllib.request.Request(url, headers={"Accept": "application/json"})
        with urllib.request.urlopen(request, timeout=REQUEST_TIMEOUT_SECONDS) as response:
            payload = json.loads(response.read().decode("utf-8"))
    except (urllib.error.URLError, urllib.error.HTTPError, TimeoutError, ValueError, OSError) as exc:
        logger.warning("agmarknet fetch failed: %s", exc)
        raise ServiceUnavailableError(
            "The live mandi price feed (data.gov.in agmarknet) could not be reached right now. "
            "Please try again later."
        ) from exc

    records = payload.get("records") or (payload.get("result") or {}).get("records") or []
    now = timezone.now()
    saved = []
    with transaction.atomic():
        for record in records:
            fields = _parse_record(record)
            if fields is None:
                continue
            obj, _created = MarketPrice.objects.update_or_create(
                crop_name=fields["crop_name"],
                market=fields["market"],
                unit=fields["unit"],
                obs_date=fields["obs_date"],
                defaults={**fields, "fetched_at": now},
            )
            saved.append(obj)
    return saved
