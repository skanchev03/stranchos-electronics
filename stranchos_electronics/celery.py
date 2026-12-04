import os

from celery import Celery

os.environ.setdefault(
    'DJANGO_SETTINGS_MODULE',
    'stranchos_electronics.settings',
)

app = Celery('stranchos_electronics')

app.config_from_object(
    'django.conf:settings',
    namespace='CELERY',
)

app.autodiscover_tasks()
