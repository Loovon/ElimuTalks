from forum.models import Thread
from django.db.models import Q

from elimu_ai.tools.forum import create_discussion as create_new


def create_discussion(topic):

    existing = (
        Thread.objects.filter(
            Q(title__icontains=topic) |
            Q(posts__content__icontains=topic)
        )
        .distinct()
        [:5]
    )

    if existing.exists():

        response = [
            "This topic is already being discussed on ElimuTalks.",
            "",
            "Join one of these discussions instead:",
            "",
        ]

        for thread in existing:
            response.append(
                f"{thread.title}\n"
                f"/thread/{thread.slug}/\n"
            )

        return "\n".join(response)

    return create_new(topic)
