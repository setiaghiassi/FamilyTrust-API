import os

from django.core.asgi import get_asgi_application

# --- ASGI CONFIGURATION ---

os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'family_trust.settings')

application = get_asgi_application()