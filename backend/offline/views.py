"""Offline sync API.

Every endpoint here is available to *any signed-in user* - a farmer off-grid is still a
farmer, and the ledger is theirs. What Django enforces, rather than React, is ownership: a
batch's queryset is filtered to the requesting user, so another farmer's batch id is a 404,
never a 403 that would confirm it exists. Views read the body, call `offline/services.py`
and re-serialize what it returns; nothing here touches the ORM for a mutation.

The change feed is strictly read-only: it never writes, never reads another user's rows,
and never surfaces a stored payload.
"""
from rest_framework import mixins, viewsets
from rest_framework.decorators import action
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from core.exceptions import api_error_response
from offline import services
from offline.models import SyncBatch
from offline.serializers import (
    BatchRegistrationSerializer,
    SyncBatchDetailSerializer,
    SyncBatchSerializer,
    SyncMutationSerializer,
)


def _not_found(exc):
    return api_error_response("not_found", str(exc), status_code=404)


class BatchViewSet(mixins.CreateModelMixin, mixins.ListModelMixin,
                   mixins.RetrieveModelMixin, viewsets.GenericViewSet):
    """Register a device queue (idempotent), list one's own batches, finalise a batch."""

    permission_classes = [IsAuthenticated]
    serializer_class = SyncBatchSerializer

    def get_queryset(self):
        return (SyncBatch.objects.filter(user=self.request.user)
                .prefetch_related("mutations"))

    def get_serializer_class(self):
        if self.action == "retrieve":
            return SyncBatchDetailSerializer
        return super().get_serializer_class()

    def get_serializer_context(self):
        # Serializers need the request for `is_mine` / `can_manage`, matching ownership here.
        return {**super().get_serializer_context(), "request": self.request}

    def create(self, request, *args, **kwargs):
        serializer = BatchRegistrationSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data

        already_present = SyncBatch.objects.filter(
            user=request.user, client_batch_id=data["client_batch_id"]).exists()
        batch, applied, pending = services.register_batch(
            user=request.user,
            client_batch_id=data["client_batch_id"],
            device_label=data.get("device_label", ""),
            mutations=data.get("mutations", []),
        )
        body = {
            "batch": SyncBatchSerializer(batch, context=self.get_serializer_context()).data,
            "already_applied": applied,
            "pending": pending,
        }
        return Response(body, status=200 if already_present else 201)

    @action(detail=True, methods=["post"], url_path="complete")
    def complete(self, request, pk=None):
        """Finalise a batch from the results already recorded. Answers 404 if not yours."""
        batch = self.get_object()
        finished = services.complete_batch(user=request.user, batch_id=batch.pk)
        return Response(SyncBatchSerializer(
            finished, context=self.get_serializer_context()).data)


class SyncResultView(APIView):
    """`POST /api/v1/offline/batches/{id}/mutations/{client_mutation_id}/result/`.

    Records how one replay went so the batch status can be derived. The batch is looked up
    through the owner's own queryset, so a stranger's batch id or an id that is not part of
    it both answer 404.
    """

    permission_classes = [IsAuthenticated]

    def post(self, request, pk, client_mutation_id):
        getter = getattr(request.data, "get", None)
        field = (lambda key: getter(key) if callable(getter) else None)
        try:
            mutation = services.record_result(
                user=request.user,
                batch_id=pk,
                client_mutation_id=client_mutation_id,
                result_status=field("result_status"),
                result_ref=field("result_ref") or "",
                error=field("error") or "",
            )
        except services.LookupFailed as exc:
            return _not_found(exc)
        return Response(SyncMutationSerializer(mutation).data)


class PendingView(APIView):
    """`GET /api/v1/offline/pending/?resource=` - the queue items the client still owes."""

    permission_classes = [IsAuthenticated]

    def get(self, request):
        resource = request.query_params.get("resource")
        rows = list(services.pending_mutations(user=request.user, resource=resource))
        return Response({"count": len(rows),
                         "results": SyncMutationSerializer(rows, many=True).data})


class ChangesView(APIView):
    """`GET /api/v1/offline/changes/?since=<iso>&resources=tasks,crops,finance`.

    Read-only. `since` must parse or it is a 400; unknown resource tokens are ignored; the
    feed is capped at 200 rows and never returns another user's data or a stored payload.
    """

    permission_classes = [IsAuthenticated]

    def get(self, request):
        params = request.query_params
        try:
            since = services.parse_since(params.get("since"))
        except Exception as exc:
            detail = getattr(exc, "detail", None) or getattr(exc, "error", {})
            message = str(detail) if detail else "Provide a valid ISO timestamp in `since`."
            return api_error_response("invalid_since", message,
                                      {"since": [message]}, status_code=400)

        resources = None
        raw_resources = params.get("resources")
        if raw_resources:
            resources = [r.strip() for r in raw_resources.split(",") if r.strip()]

        known = _parse_known(params.get("known"))
        items = services.change_feed(user=request.user, since=since, resources=resources,
                                     known=known)
        return Response({"count": len(items), "since": since, "limit": services.CHANGE_FEED_LIMIT,
                         "results": items})


class SummaryView(APIView):
    """`GET /api/v1/offline/summary/` - ledger totals and the last successful sync."""

    permission_classes = [IsAuthenticated]

    def get(self, request):
        return Response(services.summary(user=request.user))


def _parse_known(raw):
    """`?known=tasks:5,tasks:6,crops:9` -> {"tasks": {5, 6}, "crops": {9}}.

    Malformed tokens are dropped, never a crash - the caller is asking which of its cached
    ids have gone away, and one typo must not blank the whole deletion check.
    """
    known = {}
    for token in (raw or "").split(","):
        token = token.strip()
        if ":" not in token:
            continue
        resource, _, ident = token.partition(":")
        resource = resource.strip()
        ident = ident.strip()
        if resource and ident.lstrip("-").isdigit():
            known.setdefault(resource, set()).add(int(ident))
    return known
