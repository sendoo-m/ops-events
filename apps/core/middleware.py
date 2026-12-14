import json

from django.contrib.messages import get_messages


class HtmxMessagesMiddleware:
    """For HTMX requests, move Django messages into an ``HX-Trigger`` header so the
    page can show them as toasts without a full reload."""

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        response = self.get_response(request)
        if not getattr(request, "htmx", False) or 300 <= response.status_code < 400:
            return response
        if "HX-Redirect" in response or "HX-Location" in response:
            return response
        storage = get_messages(request)
        payload = [{"level": m.level_tag or "info", "text": str(m)} for m in storage]
        if not payload:
            return response
        triggers = {}
        if response.get("HX-Trigger"):
            try:
                triggers = json.loads(response["HX-Trigger"])
            except ValueError:
                triggers = {response["HX-Trigger"]: None}
        triggers["ops:messages"] = payload
        response["HX-Trigger"] = json.dumps(triggers)
        return response
