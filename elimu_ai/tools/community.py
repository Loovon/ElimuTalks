
def create_discussion(topic):
    try:
        from elimu_ai.tools.forum import create_discussion as _forum_create
        return _forum_create(topic)
    except Exception as e:
        return (
            f"Great topic for a discussion! Here is a question to get the conversation going:\n\n"
            f"{topic}\n\nWhat do you all think? Share your experience below."
        )
