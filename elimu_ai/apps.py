from django.apps import AppConfig


class ElimuAIConfig(AppConfig):
    """
    Django application configuration
    for Elimu AI.
    """

    default_auto_field = "django.db.models.BigAutoField"

    name = "elimu_ai"

    verbose_name = "Elimu AI"

    _started = False

    def ready(self):
        """
        Start background services exactly once.
        """

        if ElimuAIConfig._started:
            return

        ElimuAIConfig._started = True

        try:
            from elimu_ai.scheduler import start_scheduler

            start_scheduler()

        except Exception:
            pass
