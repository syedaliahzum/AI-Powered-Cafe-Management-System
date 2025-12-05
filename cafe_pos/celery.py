import os
from celery import Celery
from celery.schedules import crontab

# Set Django settings module for Celery
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'amaya_pos.settings')

app = Celery('amaya_pos')

# Load configuration from Django settings with CELERY_ prefix
app.config_from_object('django.conf:settings', namespace='CELERY')

# Auto-discover tasks in all installed apps
app.autodiscover_tasks()

# Schedule for daily report generation at 2:30 AM
app.conf.beat_schedule = {
    'generate-daily-report': {
        'task': 'apps.reports.tasks.generate_daily_report',
        'schedule': crontab(hour=2, minute=30),
    },
}

app.conf.timezone = 'UTC'
