"""
WSGI config for train_station_service project.

It exposes the WSGI callable as a module-level variable named ``application``.
"""
import os

from django.core.wsgi import get_wsgi_application

os.environ.setdefault(
    "DJANGO_SETTINGS_MODULE", "train_station_service.settings"
)

application = get_wsgi_application()
