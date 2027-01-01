"""Community business rules kept out of the views (moderation + notification hooks)."""


def can_moderate(user):
    """Staff (and superusers) moderate: pinning, removal, accepting answers."""
    return bool(user and user.is_authenticated and user.is_staff)


def can_see_removed_body(post, user):
    """A removed post keeps its title in the feed but the body is hidden from everyone
    except the author and moderators."""
    if not post.is_removed:
        return True
    if can_moderate(user):
        return True
    return bool(user and user.is_authenticated and post.author_id == user.pk)


def notify_new_reply(reply):
    """Tell the post author that somebody answered them (never for self-replies)."""
    from notifications.services import notify

    post = reply.post
    if post.author_id == reply.author_id:
        return None
    return notify(
        post.author,
        title=f"New reply on '{post.title}'",
        message=f"{reply.author.username} replied to your post.",
        category="general",
        link=f"/community/{post.id}",
    )


def notify_answer_accepted(reply):
    """Tell a reply author that their answer was marked accepted."""
    from notifications.services import notify

    if reply.post.author_id == reply.author_id:
        return None
    return notify(
        reply.author,
        title="Your answer was accepted",
        message=f"{reply.post.author.username} accepted your answer on '{reply.post.title}'.",
        category="general",
        link=f"/community/{reply.post_id}",
    )


def report_count(post):
    return post.reports.count()
