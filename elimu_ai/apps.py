from django.apps import AppConfig


class ElimuAIConfig(AppConfig):
    """
    Minimal Django app config for the elimu_ai package.
    APScheduler and all AI processing now run on DigitalOcean.
    """

    default_auto_field = "django.db.models.BigAutoField"
    name = "elimu_ai"
    verbose_name = "Elimu AI"

    def ready(self):
        # Do NOT start APScheduler here.
        # The DigitalOcean AI worker owns all background scheduling.
        pass
