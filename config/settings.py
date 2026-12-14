import os
from pathlib import Path
from dotenv import load_dotenv

BASE_DIR = Path(__file__).resolve().parent.parent
load_dotenv(BASE_DIR / '.env')
SECRET_KEY = os.getenv('DJANGO_SECRET_KEY', 'dev-only-change-me')
DEBUG = os.getenv('DEBUG', 'True').lower() == 'true'
ALLOWED_HOSTS = os.getenv('ALLOWED_HOSTS', '127.0.0.1,localhost').split(',')
INSTALLED_APPS = [
    'django.contrib.admin', 'django.contrib.auth', 'django.contrib.contenttypes',
    'django.contrib.sessions', 'django.contrib.messages', 'django.contrib.staticfiles',
    'rest_framework', 'planner',
]
MIDDLEWARE = [
    'django.middleware.security.SecurityMiddleware',
    'django.contrib.sessions.middleware.SessionMiddleware',
    'django.middleware.common.CommonMiddleware',
    'django.middleware.csrf.CsrfViewMiddleware',
    'django.contrib.auth.middleware.AuthenticationMiddleware',
    'django.contrib.messages.middleware.MessageMiddleware',
    'django.middleware.clickjacking.XFrameOptionsMiddleware',
]
ROOT_URLCONF = 'config.urls'
TEMPLATES = [{
    'BACKEND': 'django.template.backends.django.DjangoTemplates',
    'DIRS': [], 'APP_DIRS': True,
    'OPTIONS': {'context_processors': [
        'django.template.context_processors.request', 'django.contrib.auth.context_processors.auth',
        'django.contrib.messages.context_processors.messages',
    ]},
}]
WSGI_APPLICATION = 'config.wsgi.application'
DATABASES = {'default': {'ENGINE': 'django.db.backends.sqlite3', 'NAME': BASE_DIR / 'db.sqlite3'}}
LANGUAGE_CODE = 'en-us'
TIME_ZONE = 'UTC'
USE_I18N = True
USE_TZ = True
STATIC_URL = 'static/'
DEFAULT_AUTO_FIELD = 'django.db.models.BigAutoField'

# The assessment demo runs as a single Django process on the candidate's laptop.
# Use a real per-process cache so geocoding (30 days), OSRM routes (24 hours),
# and successful Overpass corridor results (6 hours) are actually reused.
# For multi-worker production deployments, replace this with a shared Redis cache.
CACHES = {
    'default': {
        'BACKEND': 'django.core.cache.backends.locmem.LocMemCache',
        'LOCATION': 'spotter-fuel-route-optimizer',
        'TIMEOUT': 60 * 60 * 6,
        'OPTIONS': {'MAX_ENTRIES': 1000},
    }
}
REST_FRAMEWORK = {
    'DEFAULT_RENDERER_CLASSES': ['rest_framework.renderers.JSONRenderer'],
    'DEFAULT_PARSER_CLASSES': ['rest_framework.parsers.JSONParser'],
    'DEFAULT_THROTTLE_CLASSES': ['rest_framework.throttling.AnonRateThrottle'],
    'DEFAULT_THROTTLE_RATES': {'anon': '60/min'},
}
OSRM_BASE_URL = os.getenv('OSRM_BASE_URL', 'https://router.project-osrm.org')
# North America extract first; the global Private.coffee instance is a sequential fallback.
# Public Overpass endpoints are best-effort shared infrastructure.
# Keep custom .env endpoints first, then append documented fallbacks so a stale
# local OVERPASS_URLS value cannot silently disable every backup provider.
_DEFAULT_OVERPASS_URLS = [
    'https://ovp.dresel.systems/api-na/interpreter',
    'https://overpass.private.coffee/api/interpreter',
    'https://maps.mail.ru/osm/tools/overpass/api/interpreter',
]
_configured_overpass_urls = [
    url.strip() for url in os.getenv('OVERPASS_URLS', '').split(',') if url.strip()
]
if not _configured_overpass_urls:
    _legacy_overpass_url = os.getenv('OVERPASS_URL')
    if _legacy_overpass_url and _legacy_overpass_url != 'https://overpass-api.de/api/interpreter':
        _configured_overpass_urls.append(_legacy_overpass_url)
OVERPASS_URLS = list(dict.fromkeys(_configured_overpass_urls + _DEFAULT_OVERPASS_URLS))
OVERPASS_URL = OVERPASS_URLS[0]
PHOTON_GEOCODER_URL = os.getenv('PHOTON_GEOCODER_URL', 'https://photon.komoot.io/structured')
PHOTON_SEARCH_URL = os.getenv('PHOTON_SEARCH_URL', 'https://photon.komoot.io/api/')
GEOCODER_URL = os.getenv('GEOCODER_URL', 'https://nominatim.openstreetmap.org/search')
GEOCODER_USER_AGENT = os.getenv('GEOCODER_USER_AGENT', 'SpotterFuelPlanner/1.0 (assessment demo)')
