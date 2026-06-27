import os
from pathlib import Path
from dotenv import load_dotenv

BASE_DIR = Path(__file__).resolve().parent.parent

# Load environment variables from the project .env file next to manage.py.
load_dotenv(BASE_DIR / '.env')

SECRET_KEY = os.environ.get(
    'DJANGO_SECRET_KEY',
    'tracemed-local-development-secret-key-change-before-production',
)

DEBUG = os.environ.get('DEBUG', 'True') == 'True'

ALLOWED_HOSTS = os.environ.get('ALLOWED_HOSTS', 'localhost,127.0.0.1').split(',')
CORS_ALLOWED_ORIGINS = [
    origin.strip()
    for origin in os.environ.get(
        'CORS_ALLOWED_ORIGINS',
        'http://localhost:3000,http://127.0.0.1:3000,http://localhost:5173,http://127.0.0.1:5173',
    ).split(',')
    if origin.strip()
]

INSTALLED_APPS = [
    'corsheaders',
    'django.contrib.admin',
    'django.contrib.auth',
    'django.contrib.contenttypes',
    'django.contrib.sessions',
    'django.contrib.messages',
    'django.contrib.staticfiles',
    'rest_framework',
    'medicine',
]

STATIC_ROOT = BASE_DIR / 'staticfiles'

MIDDLEWARE = [
    'django.middleware.security.SecurityMiddleware',
    'whitenoise.middleware.WhiteNoiseMiddleware',
    'corsheaders.middleware.CorsMiddleware',
    'django.contrib.sessions.middleware.SessionMiddleware',
    'django.middleware.common.CommonMiddleware',
    'django.middleware.csrf.CsrfViewMiddleware',
    'django.contrib.auth.middleware.AuthenticationMiddleware',
    'django.contrib.messages.middleware.MessageMiddleware',
    'django.middleware.clickjacking.XFrameOptionsMiddleware',
]

ROOT_URLCONF = 'tracemed_backend.urls'

TEMPLATES = [
    {
        'BACKEND': 'django.template.backends.django.DjangoTemplates',
        'DIRS': [],
        'APP_DIRS': True,
        'OPTIONS': {
            'context_processors': [
                'django.template.context_processors.debug',
                'django.template.context_processors.request',
                'django.contrib.auth.context_processors.auth',
                'django.contrib.messages.context_processors.messages',
            ],
        },
    },
]

WSGI_APPLICATION = 'tracemed_backend.wsgi.application'

DATABASES = {
    'default': {
        'ENGINE': 'django.db.backends.sqlite3',
        'NAME': BASE_DIR / 'db.sqlite3',
    }
}

AUTH_PASSWORD_VALIDATORS = []

LANGUAGE_CODE = 'en-us'
TIME_ZONE = 'UTC'
USE_I18N = True
USE_TZ = True

STATIC_URL = '/static/'

DEFAULT_AUTO_FIELD = 'django.db.models.BigAutoField'

MONGO_URI = os.environ.get('MONGO_URI', 'mongodb://localhost:27017/tracemed')
MONGO_DB_NAME = os.environ.get('MONGO_DB_NAME', 'tracemed')
WEB3_PROVIDER_URL = os.environ.get('WEB3_PROVIDER_URL', '')
CONTRACT_ADDRESS = os.environ.get('CONTRACT_ADDRESS', '')
CHAIN_ID = int(os.environ.get('CHAIN_ID') or '0')
PRIVATE_KEY = os.environ.get('PRIVATE_KEY', '')
ADMIN_PRIVATE_KEY = os.environ.get('ADMIN_PRIVATE_KEY', '')
MANUFACTURER_PRIVATE_KEY = os.environ.get('MANUFACTURER_PRIVATE_KEY', '')
INSPECTOR_PRIVATE_KEY = os.environ.get('INSPECTOR_PRIVATE_KEY', '')
LOGISTICS_PRIVATE_KEY = os.environ.get('LOGISTICS_PRIVATE_KEY', '')
PHARMACY_PRIVATE_KEY = os.environ.get('PHARMACY_PRIVATE_KEY', '')
ADMIN_WALLET_ADDRESS = os.environ.get('ADMIN_WALLET_ADDRESS', '')
MANUFACTURER_WALLET_ADDRESS = os.environ.get('MANUFACTURER_WALLET_ADDRESS', '')
INSPECTOR_WALLET_ADDRESS = os.environ.get('INSPECTOR_WALLET_ADDRESS', '')
LOGISTICS_WALLET_ADDRESS = os.environ.get('LOGISTICS_WALLET_ADDRESS', '')
PHARMACY_WALLET_ADDRESS = os.environ.get('PHARMACY_WALLET_ADDRESS', '')
WALLET_AUTH_NONCE_TTL_SECONDS = int(
    os.environ.get('WALLET_AUTH_NONCE_TTL_SECONDS') or '300'
)
WALLET_AUTH_ROLE_SOURCE = os.environ.get('WALLET_AUTH_ROLE_SOURCE', 'contract').lower()
ETHERSCAN_BASE_URL = os.environ.get('ETHERSCAN_BASE_URL', 'https://sepolia.etherscan.io')
BLOCKCHAIN_ENABLED = os.environ.get('BLOCKCHAIN_ENABLED', 'False') == 'True'
BLOCKCHAIN_DEPLOYMENT_BLOCK = int(os.environ.get('BLOCKCHAIN_DEPLOYMENT_BLOCK') or '10974796')
BLOCKCHAIN_EVENT_CHUNK_SIZE = max(
    1,
    int(os.environ.get('BLOCKCHAIN_EVENT_CHUNK_SIZE') or '10'),
)
BLOCKCHAIN_EVENT_CONFIRMATIONS = max(
    0,
    int(os.environ.get('BLOCKCHAIN_EVENT_CONFIRMATIONS') or '2'),
)

REST_FRAMEWORK = {
    'DEFAULT_AUTHENTICATION_CLASSES': [
        'rest_framework_simplejwt.authentication.JWTAuthentication',
    ],
    'DEFAULT_PERMISSION_CLASSES': [
        'rest_framework.permissions.AllowAny',
    ],
}
