from pathlib import Path
import environ
env=environ.Env()


#!________ django project directory path and read .env file 
BASE_DIR = Path(__file__).resolve().parent.parent
environ.Env.read_env(BASE_DIR / ".env")

#! Required by Django (consumes externally)
from .logging import LOGGING, LOGGING_CONFIG


#! ─── Core ────────────────────────────────────────────
SECRET_KEY = env('SECRET_KEY')
DEBUG = env.bool('DEBUG',default=False)
ALLOWED_HOSTS = env.list("ALLOWED_HOSTS", default=["localhost"])
CSRF_TRUSTED_ORIGINS = env.list("CSRF_TRUSTED_ORIGINS", default=[])
CORS_ALLOW_CREDENTIALS=env.bool('CORS_ALLOW_CREDENTIALS',default=False)
CORS_ALLOWED_ORIGINS = env.list("CORS_ALLOWED_ORIGINS", default=[])
CSRF_COOKIE_SECURE = env.bool('CSRF_COOKIE_SECURE',default=False)
SESSION_COOKIE_SECURE = env.bool('SESSION_COOKIE_SECURE',default=False)



#! ______ Django-debug tool bar config _________________________

INTERNAL_IPS=env.list("INTERNAL_IPS",default=['127.0.0.1','localhost'])


import socket
try:
    hostname, _, ips = socket.gethostbyname_ex(socket.gethostname())
    INTERNAL_IPS += [ip[:-1] + "1" for ip in ips]
    #INTERNAL_IPS += [ip.rsplit(".", 1)[0] + ".1" for ip in ips]
except Exception:
    pass



#! ─── Apps ────────────────────────────────────────────


DJANGO_APPS = [
    'django.contrib.admin',
    'django.contrib.auth',
    'django.contrib.contenttypes',
    'django.contrib.staticfiles',
    'django.contrib.sessions',       
    'django.contrib.messages', 
]
PROJECT_APPS = [
    'apps.core',
    'apps.common',
    'apps.accounts',
    'apps.products',
    'apps.cart',
    'apps.coupons',
    'apps.orders',
    'apps.payments',
    'apps.reviews',
    'apps.contact',
    'apps.wishlist',
    'apps.tax',
    'apps.returns',
    'apps.recomendations',
    'apps.notifications',
    'apps.logistics',
    'apps.analytics',
]
THIRD_PARTY_APPS = [
    'rest_framework',
    'rest_framework_simplejwt',
    'rest_framework_simplejwt.token_blacklist',
    'corsheaders',
    'debug_toolbar',
    'django_extensions',
    'drf_spectacular',
    "graphene_django",
]
INSTALLED_APPS = DJANGO_APPS + THIRD_PARTY_APPS + PROJECT_APPS

#! ─── middleware  ──────────────────────────────
MIDDLEWARE = [
    # Third‑party / cross‑origin
    'corsheaders.middleware.CorsMiddleware',

    # track request unique ID
    'apps.core.middleware.RequestIDMiddleware',
    # Security 
    'django.middleware.security.SecurityMiddleware',
    # serve static file before gunicorn
    "whitenoise.middleware.WhiteNoiseMiddleware",
    # common protections
    'django.middleware.common.CommonMiddleware',

    # Session & authentication (needed for admin)
    'django.contrib.sessions.middleware.SessionMiddleware',
    'django.contrib.auth.middleware.AuthenticationMiddleware',

    # CSRF & messages (needed for forms/admin)
    'django.middleware.csrf.CsrfViewMiddleware',
    'django.contrib.messages.middleware.MessageMiddleware',

    # Clickjacking protection
    'django.middleware.clickjacking.XFrameOptionsMiddleware',

   
]
#! ─── Debug Toolbar guard ──────────────────────────────
if DEBUG:
    MIDDLEWARE.append('debug_toolbar.middleware.DebugToolbarMiddleware')


#! ─── Templates (admin only) ───────────────────────────
TEMPLATES = [
    {
        'BACKEND': 'django.template.backends.django.DjangoTemplates',
        'DIRS': [BASE_DIR / 'templates'],
        'APP_DIRS': True,
        'OPTIONS': {
            'context_processors': [
                'django.template.context_processors.request',
                'django.contrib.auth.context_processors.auth',
                'django.contrib.messages.context_processors.messages',
            ],
        },
    },
]

ROOT_URLCONF = 'config.urls'
WSGI_APPLICATION = 'config.wsgi.application'



#! ─── Database ─────────────────────────────────────────

DATABASES = {
    "default": {
        "ENGINE": "django.db.backends.postgresql",
        "NAME": env("POSTGRES_DB"),
        "USER": env("POSTGRES_USER"),
        "PASSWORD": env("POSTGRES_PASSWORD"),
        "HOST": env('POSTGRES_HOST', default='localhost'),
        "PORT": env("POSTGRES_PORT", default="5432"),
    },
    
}


#! ─── Auth & Password ──────────────────────────────────
PASSWORD_MIN_LENGTH = 8

AUTH_PASSWORD_VALIDATORS = [
    {
        'NAME': 'django.contrib.auth.password_validation.UserAttributeSimilarityValidator',
    },
    {
        'NAME': 'django.contrib.auth.password_validation.MinimumLengthValidator',
        "OPTIONS": {"min_length": PASSWORD_MIN_LENGTH},
    },
    {
        'NAME': 'django.contrib.auth.password_validation.CommonPasswordValidator',
    },
    {
        'NAME': 'django.contrib.auth.password_validation.NumericPasswordValidator',
    },
]
#! ─── DRF ─────────────────────────────────────────────
REST_FRAMEWORK = {
    # Auto-generates OpenAPI schema (used by drf-spectacular for API docs)
    "DEFAULT_SCHEMA_CLASS": "drf_spectacular.openapi.AutoSchema",
    # only json render  
    "DEFAULT_RENDERER_CLASSES": [
        "rest_framework.renderers.JSONRenderer",
    ],
   
    # Require all requests to be from authenticated users by default
    'DEFAULT_PERMISSION_CLASSES': (
        'rest_framework.permissions.IsAuthenticated',
    ),
    # JWT configurations 
     'DEFAULT_AUTHENTICATION_CLASSES': (
        'rest_framework_simplejwt.authentication.JWTAuthentication',
    ),
    

    
    'DEFAULT_THROTTLE_CLASSES': [
        'apps.core.throttles.CustomAnonRateThrottle',
        'apps.core.throttles.CustomUserRateThrottle',
    ],
    'DEFAULT_THROTTLE_RATES': { 
        'anon': '1000/hour',
        'user': '1000/hour',
        "register_email": "3/day",
        "resend_verification": "3/hour",
        "login_email": "5/hour",
        "password_reset_email": "3/hour",
    },
    "NUM_PROXIES": 1,
    "EXCEPTION_HANDLER": "apps.core.api.exceptions.custom_exception_handler",
}

# ─── graphQL ─────────────────────────────────────────────
GRAPHENE = {
    "SCHEMA": "config.schema.schema"
}

#! ─── CORS ─────────────────────────────────────────────
CORS_ALLOWED_ORIGINS = env.list('CORS_ALLOWED_ORIGINS', default=[
    'https://localhost:5173',   
])

#! ─── JWT ──────────────────────────────────────────────
from datetime import timedelta
SIMPLE_JWT = {
    'ACCESS_TOKEN_LIFETIME': timedelta(minutes=59),
    'REFRESH_TOKEN_LIFETIME': timedelta(days=1),
    'ROTATE_REFRESH_TOKENS': True,
    'BLACKLIST_AFTER_ROTATION': True,
    'AUTH_HEADER_TYPES': ('Bearer',),
}

#! ─── Google credential  ──────────────────────────────────────────────
GOOGLE_CLIENT_ID     = env("GOOGLE_CLIENT_ID")
GOOGLE_CLIENT_SECRET = env("GOOGLE_CLIENT_SECRET")
GOOGLE_REDIRECT_URI=env("GOOGLE_REDIRECT_URI")
#! ─── facebook credential  ──────────────────────────────────────────────
FACEBOOK_APP_ID     = env("FACEBOOK_APP_ID")
FACEBOOK_APP_SECRET = env("FACEBOOK_APP_SECRET")
#! ── Courier Webhook Secrets ────────────────────────────────────────────────
POSTEX_WEBHOOK_SECRET  = env("POSTEX_WEBHOOK_SECRET",  default="")
TCS_WEBHOOK_SECRET     = env("TCS_WEBHOOK_SECRET",     default="")
LEOPARDS_WEBHOOK_SECRET = env("LEOPARDS_WEBHOOK_SECRET", default="")

#! ── Courier Outbound API Credentials ──────────────────────────────────────


POSTEX_API_KEY      = env("POSTEX_API_KEY",      default="")
POSTEX_API_BASE_URL = env("POSTEX_API_BASE_URL",  default="")

TCS_API_KEY         = env("TCS_API_KEY",          default="")
TCS_API_BASE_URL    = env("TCS_API_BASE_URL",      default="")

LEOPARDS_API_KEY    = env("LEOPARDS_API_KEY",     default="")
LEOPARDS_API_BASE_URL = env("LEOPARDS_API_BASE_URL", default="")


# Payment gateway settings — loaded from environment
JAZZCASH_MERCHANT_ID    = env("JAZZCASH_MERCHANT_ID",    default="")
JAZZCASH_PASSWORD       = env("JAZZCASH_PASSWORD",       default="")
JAZZCASH_INTEGRITY_SALT = env("JAZZCASH_INTEGRITY_SALT", default="")

EASYPAISA_STORE_ID      = env("EASYPAISA_STORE_ID",      default="")
EASYPAISA_HASH_KEY      = env("EASYPAISA_HASH_KEY",      default="")

SAFEPAY_API_KEY         = env("SAFEPAY_API_KEY",         default="")
SAFEPAY_WEBHOOK_SECRET  = env("SAFEPAY_WEBHOOK_SECRET",  default="")

# Payment redirect/webhook base URLs
PAYMENT_RETURN_URL       = env("PAYMENT_RETURN_URL",      default="")
PAYMENT_WEBHOOK_BASE_URL = env("PAYMENT_WEBHOOK_BASE_URL", default="")




#! ─── Internationalisation ─────────────────────────────

LANGUAGE_CODE = 'en-us'

TIME_ZONE = 'Asia/Karachi'

USE_I18N = True

USE_TZ = True

DEFAULT_AUTO_FIELD = 'django.db.models.BigAutoField'

AUTH_USER_MODEL = "accounts.User"



#! ─── Static & Media ───────────────────────────────────
STATIC_URL = '/static/'
STATIC_ROOT = BASE_DIR / 'staticfiles'
MEDIA_URL = '/media/'
MEDIA_ROOT = BASE_DIR / 'media'

STORAGES = {
    "default": {
        "BACKEND": "django.core.files.storage.FileSystemStorage",
        "OPTIONS": {
            "location": MEDIA_ROOT,
            "base_url": MEDIA_URL,
        },
    },
    "staticfiles": {
        "BACKEND": "whitenoise.storage.CompressedManifestStaticFilesStorage",
    },
}





#! ─── Redis Cache ──────────────────────────────────────
CACHES = {
    # L2 — Redis (shared, persistent across processes)
    'default': {
        'BACKEND': 'django_redis.cache.RedisCache',
        'LOCATION': env('REDIS_URL', default='redis://127.0.0.1:6380/0'),
        'OPTIONS': {
            'CLIENT_CLASS': 'django_redis.client.DefaultClient',
        },
        'TIMEOUT': 300,
    },
    # L1 — In-memory (per process, ultra fast, small)
    'local': {
        'BACKEND': 'django.core.cache.backends.locmem.LocMemCache',
        'LOCATION': 'mbp-l1-cache',
        'TIMEOUT': 60,   # shorter — memory is limited
        'OPTIONS': {
            'MAX_ENTRIES': 500   # max keys before eviction
        }
    }
}

#! ─── Celery ───────────────────────────────────────────
CELERY_BROKER_URL = env('REDIS_URL', default='redis://127.0.0.1:6380/0')
CELERY_RESULT_BACKEND = env('REDIS_URL', default='redis://127.0.0.1:6380/0')

CELERY_ACCEPT_CONTENT = ['json']
CELERY_TASK_SERIALIZER = 'json'
CELERY_RESULT_SERIALIZER = 'json'
CELERY_TASK_TRACK_STARTED = True
CELERY_TASK_TIME_LIMIT = 30 * 60
CELERY_BROKER_CONNECTION_RETRY_ON_STARTUP = True
CELERY_TIMEZONE = 'Asia/Karachi'



# ─── Email Service Configuration ──────────────────────────────────────────
#! this line of help to configore the default base email request sending 
EMAIL_BACKEND = 'django.core.mail.backends.smtp.EmailBackend'
EMAIL_HOST =env('EMAIL_HOST', default='smtp.gmail.com')
EMAIL_PORT =env.int('EMAIL_PORT', default=587)
EMAIL_USE_TLS =env.bool('EMAIL_USE_TLS', default=True)
EMAIL_HOST_USER =env('EMAIL_HOST_USER', default="test@example.com")
EMAIL_HOST_PASSWORD =env('EMAIL_HOST_PASSWORD',default='dummy')
DEFAULT_FROM_EMAIL = EMAIL_HOST_USER
BRAND_NAME = "BikeExpress"          
SUPPORT_EMAIL = "support@bikexpress.com" 
FRONTEND_URL = env('FRONTEND_URL', default='https://localhost:5173')


#! ─── Sentry ────────────────────────────────────────────
import logging

import sentry_sdk
from sentry_sdk.integrations.celery import CeleryIntegration
from sentry_sdk.integrations.django import DjangoIntegration
from sentry_sdk.integrations.logging import LoggingIntegration
from sentry_sdk.integrations.redis import RedisIntegration

from apps.core.logging import scrub_sentry_payload

SENTRY_DSN = env("SENTRY_DSN", default="")

if SENTRY_DSN:
    sentry_sdk.init(
        dsn=SENTRY_DSN,
        environment=env("SENTRY_ENVIRONMENT", default="local"),
        integrations=[
            DjangoIntegration(),
            CeleryIntegration(),
            RedisIntegration(),
            LoggingIntegration(
                level=logging.INFO,       
                event_level=None,         
                sentry_logs_level=None,
            ),
        ],
        before_send=scrub_sentry_payload,
        before_breadcrumb=scrub_sentry_payload,
        before_send_log=scrub_sentry_payload,
        traces_sample_rate=1.0,
        send_default_pii=False,
    )
