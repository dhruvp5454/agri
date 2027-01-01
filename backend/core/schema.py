"""OpenAPI schema generation for AgriSathi's REST API.

drf-spectacular's default AutoSchema expects every view to expose a serializer.
Most AgriSathi action endpoints are plain `APIView`s that build a JSON envelope by
hand, so the default emits "unable to guess serializer" for each of them and documents
an empty body. This subclass records those operations as free-form JSON objects, which
matches what the client actually receives without inventing field-level structure.

Views that do declare a serializer (`GenericAPIView`, `serializer_class`,
`get_serializer` or `get_serializer_class`) keep the normal precise schema.
"""
from drf_spectacular.openapi import AutoSchema
from drf_spectacular.types import OpenApiTypes
from rest_framework.generics import GenericAPIView


class AgriSathiAutoSchema(AutoSchema):
    def _get_serializer(self):
        view = self.view
        if isinstance(view, GenericAPIView):
            return super()._get_serializer()
        if (callable(getattr(view, "get_serializer", None))
                or callable(getattr(view, "get_serializer_class", None))
                or hasattr(view, "serializer_class")):
            return super()._get_serializer()
        return OpenApiTypes.OBJECT
