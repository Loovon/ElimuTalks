from forum.models import Thread
from django.db.models import Q

from elimu_ai.tools.forum import create_discussion as create_new


def create_discussion(topic):

    existing = (
        Thread.objects
        .filter(
            Q(title__icontains=topic) |
            Q(posts__content__icontains=topic)
        )
        .distinct()
        [:5]
    )

    if existing:

        response = [
            "This topic is already being discussed on ElimuTalks.",
            "",
            "Here are the existing discussions:",
            ""
        ]

        for thread in existing:
            response.append(
                f"• {thread.title}\n"
                f"/thread/{thread.slug}/"
            )

        return "\n".join(response)

    return create_new(topic)
