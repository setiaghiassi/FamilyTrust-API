import os
import sys

# --- MAIN MANAGEMENT FUNCTION ---

def main():
    os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'family_trust.settings')
    try:
        from django.core.management import execute_from_command_line
    except ImportError as exc:
        raise ImportError(
            "Couldn't import Django. Are you sure it's installed and "
            "available on your PYTHONPATH environment variable? Did you "
            "forget to activate a variable environment?"
        ) from exc
    execute_from_command_line(sys.argv)


# --- ENTRY POINT ---

if __name__ == '__main__':
    main()