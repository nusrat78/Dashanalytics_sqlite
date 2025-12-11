
"""
Django settings for dash_analytics project - Frontend Only Version.

This configuration removes all database and backend dependencies,
keeping only the frontend template rendering capabilities.
"""

from pathlib import Path
import os

# Build paths inside the project like this: BASE_DIR / 'subdir'.
BASE_DIR = Path(__file__).resolve().parent.parent

# SECURITY WARNING: keep the secret key used in production secret!
SECRET_KEY = 'django-insecure-frontend-only-demo-key-not-for-production'

# SECURITY WARNING: don't run with debug turned on in production!
DEBUG = True

ALLOWED_HOSTS = ['*']  # Allow all hosts for demo purposes

# Application definition - Minimal apps for frontend only
INSTALLED_APPS = [
    'django.contrib.auth',         # For basic auth models  
    'django.contrib.contenttypes', # For content types
    'django.contrib.staticfiles',  # For serving static files
    'django.contrib.messages',     # For flash messages
    'django.contrib.sessions',     # For session handling
    
    # Custom app for templates only (frontend-only version)
    'core.apps.CoreConfig',
]

MIDDLEWARE = [
    'django.middleware.security.SecurityMiddleware',
    'whitenoise.middleware.WhiteNoiseMiddleware',  # For static files in production
    'django.contrib.sessions.middleware.SessionMiddleware',
    'django.middleware.common.CommonMiddleware',
    'django.middleware.csrf.CsrfViewMiddleware',
    'django.contrib.auth.middleware.AuthenticationMiddleware',  # Required for admin
    'django.contrib.messages.middleware.MessageMiddleware',
    'django.middleware.clickjacking.XFrameOptionsMiddleware',
]

ROOT_URLCONF = 'dash_analytics.urls'

TEMPLATES = [
    {
        'BACKEND': 'django.template.backends.django.DjangoTemplates',
        'DIRS': [os.path.join(BASE_DIR, 'templates')],
        'APP_DIRS': True,
        'OPTIONS': {
            'context_processors': [
                'django.template.context_processors.request',
                'django.contrib.auth.context_processors.auth',  # Required for admin
                'django.contrib.messages.context_processors.messages',
            ],
        },
    },
]

WSGI_APPLICATION = 'dash_analytics.wsgi.application'

# Database - Using SQLite for sessions and authentication
# This is only used for sessions, messages, and user authentication
DATABASES = {
    'default': {
        'ENGINE': 'django.db.backends.sqlite3',
        'NAME': BASE_DIR / 'db.sqlite3',  # File-based database for persistence
    }
}

# Internationalization
LANGUAGE_CODE = 'en-us'
TIME_ZONE = 'UTC'
USE_I18N = True
USE_TZ = True

# Static files (CSS, JavaScript, Images)
STATIC_URL = '/static/'
STATIC_ROOT = os.path.join(BASE_DIR, 'staticfiles')
STATICFILES_DIRS = [
    os.path.join(BASE_DIR, 'static'),
]

# Media files (user uploads)
MEDIA_URL = '/media/'
MEDIA_ROOT = os.path.join(BASE_DIR, 'media')
try:
    os.makedirs(MEDIA_ROOT, exist_ok=True)
except Exception:
    pass

# Default primary key field type
DEFAULT_AUTO_FIELD = 'django.db.models.BigAutoField'

# Session configuration - Simplified
SESSION_ENGINE = 'django.contrib.sessions.backends.cache'
SESSION_CACHE_ALIAS = 'default'
SESSION_COOKIE_AGE = 3600  # 1 hour
SESSION_EXPIRE_AT_BROWSER_CLOSE = True

# Cache configuration - In-memory cache
CACHES = {
    'default': {
        'BACKEND': 'django.core.cache.backends.locmem.LocMemCache',
        'LOCATION': 'unique-snowflake',
    }
}

# Logging configuration
LOGGING = {
    'version': 1,
    'disable_existing_loggers': False,
    'handlers': {
        'console': {
            'class': 'logging.StreamHandler',
        },
    },
    'root': {
        'handlers': ['console'],
        'level': 'INFO',
    },
}

# Security settings for development
CSRF_COOKIE_SECURE = False
SESSION_COOKIE_SECURE = False
SECURE_BROWSER_XSS_FILTER = True
SECURE_CONTENT_TYPE_NOSNIFF = True

# File upload settings - allow large file uploads by using temporary file handler
# Files will be streamed to disk instead of kept in memory which avoids
# the default small in-memory upload limit. Adjust `FILE_UPLOAD_TEMP_DIR`
# if you want the temp files stored elsewhere.
FILE_UPLOAD_HANDLERS = [
    'django.core.files.uploadhandler.TemporaryFileUploadHandler',
    'django.core.files.uploadhandler.MemoryFileUploadHandler',
]
# Set to 0 to force using TemporaryFileUploadHandler for all uploads (no in-memory storage)
FILE_UPLOAD_MAX_MEMORY_SIZE = 0
# Allow unlimited request body size for form data parsing (None = unlimited)
DATA_UPLOAD_MAX_MEMORY_SIZE = None
# Directory for temporary uploaded files
FILE_UPLOAD_TEMP_DIR = os.path.join(BASE_DIR, 'tmp_uploads')
try:
    os.makedirs(FILE_UPLOAD_TEMP_DIR, exist_ok=True)
except Exception:
    # If directory can't be created, uploads will still use system temp dir
    pass
# Increase number of POST fields allowed for very wide CSVs
DATA_UPLOAD_MAX_NUMBER_FIELDS = 1000000
