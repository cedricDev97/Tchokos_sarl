"""Protection HTTP Basic pour la recette eKAKO."""
import base64
import binascii
import hmac

from django.conf import settings
from django.http import HttpResponse


class RecetteAccessMiddleware:
    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        password = getattr(
            settings, "EKAKO_RECETTE_ACCESS_PASSWORD", ""
        )

        if not password:
            return self.get_response(request)

        if request.path_info == "/healthz/":
            return self.get_response(request)

        header = request.META.get(
            "HTTP_AUTHORIZATION", ""
        )

        valid = False

        if header.startswith("Basic "):
            try:
                decoded = base64.b64decode(
                    header[6:], validate=True
                ).decode("utf-8")

                username, supplied = decoded.split(":", 1)

                valid = (
                    hmac.compare_digest(username, "recette")
                    and hmac.compare_digest(
                        supplied, password
                    )
                )
            except (
                ValueError,
                UnicodeDecodeError,
                binascii.Error,
            ):
                pass

        if not valid:
            response = HttpResponse(
                "Acces reserve a la recette eKAKO.",
                status=401,
            )
            response["WWW-Authenticate"] = (
                'Basic realm="eKAKO Recette"'
            )
            response["Cache-Control"] = "no-store"
            return response

        return self.get_response(request)
