import os
from django.apps import AppConfig


class CoreConfig(AppConfig):
    default_auto_field = 'django.db.models.BigAutoField'
    name = 'core'

    def ready(self):
        # Optional: lightweight in-process scheduler for AI posts.
        # Enable with ENABLE_AI_SCHEDULER=true (useful when no cron is configured).
        if os.environ.get('ENABLE_AI_SCHEDULER', '').lower() != 'true':
            return
        # Avoid running twice with Django autoreloader
        if os.environ.get('RUN_MAIN') == 'false':
            return
        try:
            from .scheduler import start_scheduler
            start_scheduler()
        except Exception:
            # Never block app startup because of scheduler issues
            pass
