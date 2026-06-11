import os

from django.core.wsgi import get_wsgi_application

# --- WSGI CONFIGURATION ---

os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'family_trust.settings')
application = get_wsgi_application()