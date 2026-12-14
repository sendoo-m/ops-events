import logging

from auditlog.models import LogEntry
from django.contrib.contenttypes.models import ContentType
from django.dispatch import receiver
from hijack.signals import hijack_ended, hijack_started

logger = logging.getLogger(__name__)


def _log(hijacker, hijacked, message):
    LogEntry.objects.create(
        content_type=ContentType.objects.get_for_model(hijacked),
        object_pk=str(hijacked.pk),
        object_id=hijacked.pk,
        object_repr=f"{message}: {hijacker} → {hijacked}",
        action=LogEntry.Action.ACCESS,
        actor=hijacker,
        changes={},
    )


@receiver(hijack_started)
def on_hijack_started(sender, hijacker, hijacked, request, **kwargs):
    _log(hijacker, hijacked, "login-as started")


@receiver(hijack_ended)
def on_hijack_ended(sender, hijacker, hijacked, request, **kwargs):
    _log(hijacker, hijacked, "login-as ended")
