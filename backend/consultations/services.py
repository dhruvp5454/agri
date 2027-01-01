"""Consultation workflow rules and the honest notification hooks."""

from consultations.models import ConsultationRequest

#: Which status a request may move to next. Farmers cancel; the team assigns,
#: schedules, completes or rejects.
ALLOWED_TRANSITIONS = {
    ConsultationRequest.Status.REQUESTED: {
        ConsultationRequest.Status.ASSIGNED,
        ConsultationRequest.Status.REJECTED,
        ConsultationRequest.Status.CANCELLED,
    },
    ConsultationRequest.Status.ASSIGNED: {
        ConsultationRequest.Status.SCHEDULED,
        ConsultationRequest.Status.REJECTED,
        ConsultationRequest.Status.CANCELLED,
    },
    ConsultationRequest.Status.SCHEDULED: {
        ConsultationRequest.Status.COMPLETED,
        ConsultationRequest.Status.CANCELLED,
    },
    ConsultationRequest.Status.COMPLETED: set(),
    ConsultationRequest.Status.CANCELLED: set(),
    ConsultationRequest.Status.REJECTED: set(),
}

STATUS_MESSAGES = {
    ConsultationRequest.Status.ASSIGNED: "Your consultation request has been taken up for review.",
    ConsultationRequest.Status.SCHEDULED: "Your consultation has been scheduled.",
    ConsultationRequest.Status.COMPLETED: "Your consultation is marked complete. "
                                          "Feedback has been added to the request.",
    ConsultationRequest.Status.CANCELLED: "Your consultation request has been cancelled.",
    ConsultationRequest.Status.REJECTED: "This consultation request could not be taken up.",
}


def allowed_next_statuses(current):
    return sorted(ALLOWED_TRANSITIONS.get(current, set()))


def can_transition(current, target):
    return target in ALLOWED_TRANSITIONS.get(current, set())


def notify_farmer_of_change(consultation, old_status, new_status):
    from notifications.services import notify

    if old_status == new_status:
        return None
    message = STATUS_MESSAGES.get(new_status, f"Status changed to {new_status}.")
    return notify(
        consultation.farmer,
        title=f"Consultation update: {new_status}",
        message=f"{consultation.topic}: {message}",
        category="general",
        link="/consultations",
    )


def notify_request_received(consultation):
    from notifications.services import notify

    return notify(
        consultation.farmer,
        title="Consultation request received",
        message=(
            f"'{consultation.topic}' is in the review queue. "
            "Acceptance is not guaranteed - the team will update the status here."
        ),
        category="general",
        link="/consultations",
    )
