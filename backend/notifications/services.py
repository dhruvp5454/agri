"""Safe notification hook usable from any app."""
import logging

logger = logging.getLogger(__name__)


def notify(user, title, message="", category="general", link=""):
    """Create a notification. Never raises - callers in orders/bookings/tasks rely on this."""
    try:
        from notifications.models import Notification

        if user is None:
            return None
        return Notification.objects.create(
            user=user, title=title[:200], message=message, category=category, link=link
        )
    except Exception:  # pragma: no cover - logging hook must not break business flows
        logger.exception("Failed to create notification")
        return None
