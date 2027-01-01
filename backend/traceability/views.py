"""Crop traceability API.

Three access rules, all enforced in Django:

* **row scoping** - a farmer's queryset holds only their own lots, and an administrator's holds
  every lot (that is the oversight the app exists for). Somebody else's id is a 404, not a 403,
  so no endpoint confirms that a code or a lot exists;
* **the farmer workspace** - every write re-checks `services.can_work_batches` and answers with
  the `workspace_not_granted` envelope the AgriSathi client already understands. React hiding a
  button is decoration; this is what makes the refusal real;
* **the public surface** - `lookup/` and `public/{code}/` are `AllowAny` and take **no**
  credentials at all (`authentication_classes = []`), so a visitor's expired token cannot break
  a verification, and a scan can never be attributed to whoever happened to be signed in. They
  answer with `services.public_payload()` or nothing;
* **the passport's check** - `batches/{batch}/events/{event}/check/` is administrator-only, and
  the role gate answers before the row lookup so a farmer probing ids learns nothing.

The status machine, the code minting, the QR picture and every aggregate live in
`traceability/services.py`; these views read the body, call the service and re-serialize what it
returns.
"""
from django.http import HttpResponse
from django.db.models import Count, Q, Prefetch
from rest_framework import viewsets
from rest_framework.negotiation import DefaultContentNegotiation
from rest_framework.decorators import action
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView
from rest_framework.exceptions import PermissionDenied

from accounts.services import is_platform_admin
from core.exceptions import api_error_response
from traceability import services
from traceability.models import BatchEvent, ProduceBatch
from traceability.serializers import (BatchEventWriteSerializer, EventCheckSerializer,
                                      LookupResultSerializer,
                                      PrivateBatchEventSerializer, ProduceBatchSerializer,
                                      PublicBatchSerializer)

#: `?ordering=` may only name one of these; anything else falls back to the model default.
ORDERING_FIELDS = {"created_at", "updated_at", "harvest_date", "quantity_quintal", "status"}

#: One sentence for every dead code: it must not hint at *why* this code is dead, because
#: "that lot was withdrawn" is itself a leak about a farmer's private decision.
NOT_FOUND_MESSAGE = (
    "No published AgriSathi trace matches that code. A lot its farmer has never published, "
    "one taken off display, and a code that was never issued all read the same way here."
)

#: A lot id the caller cannot see is the same answer as a lot id that does not exist - the
#: check endpoint must not become a way to ask whether somebody else has a trace on file.
NOT_FOUND_BATCH_MESSAGE = "No traceable lot with that id is visible on your account."


def _text(value):
    return (value or "").strip()


def _multi(queryset, field, raw):
    """`?status=draft,published` - an unknown value simply matches no row, never a 500."""
    wanted = [part for part in (raw or "").split(",") if part]
    return queryset.filter(**{f"{field}__in": wanted}) if wanted else queryset


class PictureFormatNegotiation(DefaultContentNegotiation):
    """For the QR action only: here `?format=` names the *picture*, not a DRF renderer.

    DRF inspects `?format=` before the view runs and answers 404 for any value it does not
    recognise, which would make `qr/?format=svg` unreachable. This class keeps the parameter for
    the endpoint (an unsupported value then gets the honest 400 from `services.make_qr_image`)
    and negotiates on `Accept` alone. The picture is returned as a plain `HttpResponse`, so the
    selected renderer never renders anything.
    """

    def select_renderer(self, request, renderers, format_suffix=None):
        return super().select_renderer(request, renderers, "json")


class ProduceBatchViewSet(viewsets.ModelViewSet):
    """The farmer's own lots: CRUD, the publish machine, the journey and the QR picture."""

    serializer_class = ProduceBatchSerializer
    permission_classes = [IsAuthenticated]

    def get_queryset(self):
        user = self.request.user
        params = self.request.query_params
        qs = ProduceBatch.objects.select_related("farmer", "farm", "listing").annotate(
            _event_count=Count("events", distinct=True),
            _scan_count=Count("scans", distinct=True)).prefetch_related(
            # The journey the page renders under every lot, in the order the story reads,
            # so a page of lots costs one extra query instead of one per lot.
            Prefetch("events", queryset=BatchEvent.objects.select_related(
                "recorded_by", "verified_by").order_by("occurred_on", "id"), to_attr="_journey"))
        if not is_platform_admin(user):
            # Every other account sees its own lots and has nothing to find in anybody else's.
            qs = qs.filter(farmer=user)

        qs = _multi(qs, "status", params.get("status"))
        farm = _text(params.get("farm", ""))
        if farm.isdigit():
            qs = qs.filter(farm_id=int(farm))
        crop = _text(params.get("crop", ""))
        if crop:
            qs = qs.filter(crop_name__icontains=crop)
        code = services.normalize_code(params.get("code", ""))
        if code:
            qs = qs.filter(public_code__iexact=code)
        search = _text(params.get("search", ""))
        if search:
            qs = qs.filter(Q(crop_name__icontains=search) | Q(variety__icontains=search)
                           | Q(public_code__icontains=search))
        for token in _text(params.get("ordering", "")).split(","):
            if token.lstrip("-") in ORDERING_FIELDS:
                return qs.order_by(token)
        # Annotating can drop Meta ordering, so it is restated: a paged list without a stable
        # order can show a lot twice, or miss it.
        return qs.order_by("-created_at")

    def _workspace_guard(self, request, action_label):
        """The write gate. Returns a 403 response, or None when the caller may proceed."""
        if services.can_work_batches(request.user):
            return None
        return api_error_response(
            "workspace_not_granted",
            f"{services.WRITE_ROLE_MESSAGE} (attempted: {action_label})",
            errors={"workspace": "farmer"}, status_code=403)

    def get_content_negotiator(self):
        if getattr(self, "action", None) == "qr":
            return PictureFormatNegotiation()
        return super().get_content_negotiator()

    # ------------------------------------------------------------------ collection

    def create(self, request, *args, **kwargs):
        denied = self._workspace_guard(request, "record a crop trace")
        if denied is not None:
            return denied
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        batch = services.create_batch(actor=request.user, **serializer.validated_data)
        return Response(self.get_serializer(batch).data, status=201)

    def update(self, request, *args, **kwargs):
        denied = self._workspace_guard(request, "edit a crop trace")
        if denied is not None:
            return denied
        serializer = self.get_serializer(
            self.get_object(), data=request.data, partial=False)
        serializer.is_valid(raise_exception=True)
        batch = services.update_batch(batch_id=serializer.instance.pk, actor=request.user,
                                      changes=serializer.validated_data)
        return Response(self.get_serializer(batch).data)

    def partial_update(self, request, *args, **kwargs):
        denied = self._workspace_guard(request, "edit a crop trace")
        if denied is not None:
            return denied
        serializer = self.get_serializer(
            self.get_object(), data=request.data, partial=True)
        serializer.is_valid(raise_exception=True)
        batch = services.update_batch(batch_id=serializer.instance.pk, actor=request.user,
                                      changes=serializer.validated_data)
        return Response(self.get_serializer(batch).data)

    def destroy(self, request, *args, **kwargs):
        denied = self._workspace_guard(request, "delete a crop trace")
        if denied is not None:
            return denied
        batch = self.get_object()
        services.delete_batch(batch_id=batch.pk, actor=request.user)
        return Response(status=204)

    # ------------------------------------------------------------------ the machine

    @action(detail=True, methods=["post"])
    def publish(self, request, pk=None):
        """`draft|withdrawn -> published`. From here the code resolves for anybody."""
        return self._move(request, "publish")

    @action(detail=True, methods=["post"])
    def withdraw(self, request, pk=None):
        """`published -> withdrawn`. The same printed code now answers 'not found'."""
        return self._move(request, "withdraw")

    def _move(self, request, action_name):
        denied = self._workspace_guard(request, f"{action_name} a crop trace")
        if denied is not None:
            return denied
        batch = self.get_object()
        moved = getattr(services, f"{action_name}_batch")(batch_id=batch.pk, actor=request.user)
        return Response(self.get_serializer(moved).data)

    # ------------------------------------------------------------------ journey + QR

    @action(detail=True, methods=["get", "post"], url_path="events")
    def events(self, request, pk=None):
        """The journey, oldest first. `get_object()` already proved whose lot this is.

        The workspace gate runs *before* the row lookup on a write: an account with no farmer
        grant is told which workspace it lacks, rather than being shown a 404 that only tells it
        the id exists for somebody else.
        """
        if request.method == "POST":
            denied = self._workspace_guard(request, "record a crop trace stage")
            if denied is not None:
                return denied
        batch = self.get_object()
        if request.method == "POST":
            serializer = BatchEventWriteSerializer(data=request.data)
            serializer.is_valid(raise_exception=True)
            event = services.record_event(batch_id=batch.pk, actor=request.user,
                                          **serializer.validated_data)
            return Response(self._events_serializer(batch, [event]).data[0], status=201)
        return Response(self._events_serializer(batch, services.timeline(batch)).data)

    def _events_serializer(self, batch, events, *, many=True):
        """The journey, with the lot and the caller attached so provenance needs no extra query."""
        return PrivateBatchEventSerializer(
            events, many=many, context={**self.get_serializer_context(), "batch": batch})

    @action(detail=True, methods=["get"], url_path="qr")
    def qr(self, request, pk=None):
        """The verification URL for this lot, as a picture: `?format=svg` (default) or `png`.

        Served to the owner (or an administrator) only - the picture is the door, and a QR of a
        draft lot is a dead handle, so this is not a public endpoint. `?download=1` makes the
        browser save it instead of rendering it.
        """
        batch = self.get_object()
        payload, content_type, filename = services.make_qr_image(
            batch, request.query_params.get("format"))
        disposition = "attachment" if _text(request.query_params.get("download", "")) in (
            "1", "true", "yes") else "inline"
        response = HttpResponse(payload, content_type=content_type)
        response["Content-Disposition"] = f'{disposition}; filename="{filename}"'
        return response


class BatchEventCheckView(APIView):
    """`POST|DELETE /api/v1/traceability/batches/{batch}/events/{event}/check/`.

    The passport's only write, and the reason "checked" can appear on a public page at all: an
    AgriSathi administrator records that they compared this one entry with the records the lot
    already carries. Two rules keep it honest.

    * **the role gate runs before the row lookup.** A farmer - including the owner of the lot -
      is refused without revealing whether the ids exist, because a check a farmer makes on their
      own story is not a check;
    * **the entry must belong to the lot in the URL**, so no body can aim a check at somebody
      else's stage or move one between lots.

    `DELETE` takes the stamp off again. Neither verb edits the stage itself.
    """

    permission_classes = [IsAuthenticated]

    def _denied(self, request, action_label):
        if services.can_work_batches(request.user):
            return None
        return api_error_response(
            "workspace_not_granted",
            f"{services.WRITE_ROLE_MESSAGE} (attempted: {action_label})",
            errors={"workspace": "farmer"}, status_code=403)

    def post(self, request, batch_id, event_id):
        denied = self._denied(request, "check a crop trace stage")
        if denied is not None:
            return denied
        batch = self._batch(batch_id, request.user)
        if batch is None:
            return api_error_response("batch_not_found", NOT_FOUND_BATCH_MESSAGE,
                                      status_code=404)
        body = EventCheckSerializer(data=request.data or {})
        body.is_valid(raise_exception=True)
        try:
            event = services.verify_event(event_id=event_id, actor=request.user, batch=batch,
                                          note=body.validated_data.get("note", ""))
        except PermissionDenied:
            return api_error_response("verification_not_permitted",
                                      services.VERIFY_ROLE_MESSAGE, status_code=403)
        return Response(PrivateBatchEventSerializer(
            event, context={"batch": batch, "request": request}).data)

    def delete(self, request, batch_id, event_id):
        denied = self._denied(request, "remove a check from a crop trace stage")
        if denied is not None:
            return denied
        batch = self._batch(batch_id, request.user)
        if batch is None:
            return api_error_response("batch_not_found", NOT_FOUND_BATCH_MESSAGE,
                                      status_code=404)
        try:
            event = services.clear_event_check(event_id=event_id, actor=request.user,
                                               batch=batch)
        except PermissionDenied:
            return api_error_response("verification_not_permitted",
                                      services.VERIFY_ROLE_MESSAGE, status_code=403)
        return Response(PrivateBatchEventSerializer(
            event, context={"batch": batch, "request": request}).data)

    @staticmethod
    def _batch(batch_id, user):
        """The lot, only if this caller may see it at all - an administrator's oversight, else
        their own row. A miss is the same 404 the viewset gives, which names no reason."""
        qs = ProduceBatch.objects.select_related("farmer", "farm")
        row = qs.filter(pk=batch_id).first()
        if row is None:
            return None
        if not is_platform_admin(user) and row.farmer_id != user.pk:
            return None
        return row


class TraceLookupView(APIView):
    """`GET /api/v1/traceability/lookup/?code=` - does this code open a live trace?

    Public, credential-free and case-insensitive, and it accepts a whole verification URL
    because that is what a phone's scanner hands back. It answers for published lots only and
    never distinguishes a withdrawn code from one that never existed.
    """

    permission_classes = [AllowAny]
    authentication_classes = []

    def get(self, request):
        cleaned = services.normalize_code(request.query_params.get("code", ""))
        if not cleaned:
            return Response({
                "success": False,
                "code": "",
                "matched": 0,
                "results": [],
                "reason": "Type or paste the code from the label. It starts with AGT-.",
            })
        batch = services.find_published(cleaned)
        if batch is None:
            return Response({
                "success": False,
                "code": cleaned,
                "matched": 0,
                "results": [],
                "reason": NOT_FOUND_MESSAGE,
            })
        row = LookupResultSerializer({
            "public_code": batch.public_code,
            "crop_name": batch.crop_name,
            "variety": batch.variety,
            "grade": batch.grade,
            "grade_display": batch.get_grade_display(),
            "harvest_date": batch.harvest_date,
            "farmer_name": services.farmer_display_name(batch.farmer),
            "qr_target": services.qr_target(batch),
        }).data
        return Response({"success": True, "code": cleaned, "matched": 1, "results": [row],
                        "reason": None})


class PublicBatchView(APIView):
    """`GET /api/v1/traceability/public/{code}/` - the page a QR code points at.

    Counts one look-up on the way out (see `services.record_scan`: a batch id, a timestamp,
    nobody else) and returns `services.public_payload()`: the crop, the variety, the harvest
    date, the grade, a coarse quantity band, the display name the farmer chose, the journey
    stages, and village/contact text only if the farmer switched those two opt-ins on. A draft,
    a withdrawn lot and an unknown code are all one 404.
    """

    permission_classes = [AllowAny]
    authentication_classes = []

    def get(self, request, code):
        cleaned = services.normalize_code(code)
        if not cleaned:
            return api_error_response("code_required",
                                      "Paste the code from the label - it starts with AGT-.",
                                      status_code=400)
        batch = services.find_published(cleaned)
        if batch is None:
            return api_error_response("batch_not_found", NOT_FOUND_MESSAGE, status_code=404)
        services.record_scan(batch=batch)
        payload = PublicBatchSerializer(services.public_payload(batch)).data
        return Response({"success": True, **payload})


class TraceSummaryView(APIView):
    """`GET /api/v1/traceability/summary/` - the figures for the farmer dashboard strip.

    Every value is a live aggregate over the caller's own lots, and a ratio whose denominator
    is empty comes back `None` with the reason in `reason`, never as an invented zero.
    """

    permission_classes = [IsAuthenticated]

    def get(self, request):
        return Response({"success": True, **services.summary(request.user)})
