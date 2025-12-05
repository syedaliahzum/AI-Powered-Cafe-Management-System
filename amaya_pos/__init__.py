# Celery application will be imported here to ensure it's loaded when Django starts
from .celery import app as celery_app

__all__ = ('celery_app',)
