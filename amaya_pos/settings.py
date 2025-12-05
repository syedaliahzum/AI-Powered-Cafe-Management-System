"""
Django settings for amaya_pos project.
"""

import os
from pathlib import Path
from datetime import timedelta
from decouple import config
import dj_database_url

# Build paths
BASE_DIR = Path(__file__).resolve().parent.parent

# Security settings
SECRET_KEY = config('SECRET_KEY', default='django-insecure-dev-key-change-in-production')
DEBUG = config('DEBUG', default=True, cast=bool)
ALLOWED_HOSTS = ['localhost', '127.0.0.1', 'testserver', '*']  # '*' for development only

# Application definition
INSTALLED_APPS = [
    # Django channels for WebSocket support
    'daphne',

    # Django core apps
    'django.contrib.admin',
    'django.contrib.auth',
    'django.contrib.contenttypes',
    'django.contrib.sessions',
    'django.contrib.messages',
    'django.contrib.staticfiles',

    # Third-party apps
    'rest_framework',
    'rest_framework_simplejwt',
    'rest_framework_simplejwt.token_blacklist',
    'drf_spectacular',
    'corsheaders',
    'channels',
    'django_celery_beat',
    'django_celery_results',

    # Local apps
    'apps.authentication',
    'apps.menu',
    'apps.inventory',
    'apps.orders',
    'apps.reports',
    'apps.promotions',
]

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

ROOT_URLCONF = 'amaya_pos.urls'

TEMPLATES = [
    {
        'BACKEND': 'django.template.backends.django.DjangoTemplates',
        'DIRS': [BASE_DIR / 'templates'],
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

WSGI_APPLICATION = 'amaya_pos.wsgi.application'
ASGI_APPLICATION = 'amaya_pos.asgi.application'

# Database
DATABASES = {
    'default': dj_database_url.config(
        default=config('DATABASE_URL', default='postgresql://postgres:password@localhost/amaya_pos'),
        conn_max_age=600
    )
}

# Password validation
AUTH_PASSWORD_VALIDATORS = [
    {'NAME': 'django.contrib.auth.password_validation.UserAttributeSimilarityValidator'},
    {'NAME': 'django.contrib.auth.password_validation.MinimumLengthValidator'},
    {'NAME': 'django.contrib.auth.password_validation.CommonPasswordValidator'},
    {'NAME': 'django.contrib.auth.password_validation.NumericPasswordValidator'},
]

# Internationalization
LANGUAGE_CODE = 'en-us'
TIME_ZONE = 'Asia/Karachi'  # Pakistan Standard Time (UTC+5)
USE_I18N = True
USE_TZ = True

# Static files
STATIC_URL = 'static/'
STATIC_ROOT = BASE_DIR / 'staticfiles'
STATICFILES_DIRS = [BASE_DIR / 'static']

# Media files
MEDIA_URL = 'media/'
MEDIA_ROOT = BASE_DIR / 'media'

# Default primary key field type
DEFAULT_AUTO_FIELD = 'django.db.models.BigAutoField'

# Custom user model
AUTH_USER_MODEL = 'authentication.User'

# REST Framework settings
REST_FRAMEWORK = {
    'DEFAULT_AUTHENTICATION_CLASSES': [
        'rest_framework_simplejwt.authentication.JWTAuthentication',
    ],
    'DEFAULT_PERMISSION_CLASSES': [
        'rest_framework.permissions.IsAuthenticated',
    ],
    'DEFAULT_RENDERER_CLASSES': [
        'rest_framework.renderers.JSONRenderer',
    ],
    'DEFAULT_PARSER_CLASSES': [
        'rest_framework.parsers.JSONParser',
    ],
    'EXCEPTION_HANDLER': 'apps.authentication.utils.custom_exception_handler',
    'DEFAULT_PAGINATION_CLASS': 'apps.authentication.pagination.StandardResultsPagination',
    'DEFAULT_SCHEMA_CLASS': 'drf_spectacular.openapi.AutoSchema',
}

# JWT settings
SIMPLE_JWT = {
    'ACCESS_TOKEN_LIFETIME': timedelta(hours=config('JWT_EXPIRY_HOURS', default=24, cast=int)),
    'REFRESH_TOKEN_LIFETIME': timedelta(days=7),
    'ROTATE_REFRESH_TOKENS': True,
    'BLACKLIST_AFTER_ROTATION': True,
    'AUTH_HEADER_TYPES': ('Bearer',),
    'USER_ID_FIELD': 'id',
    'USER_ID_CLAIM': 'user_id',
    'AUTH_TOKEN_CLASSES': ('rest_framework_simplejwt.tokens.AccessToken',),
}

# CORS settings
CORS_ALLOWED_ORIGINS = [
    "http://localhost:3000",
    "http://localhost:8080",
    "http://127.0.0.1:3000",
    "http://127.0.0.1:8080",
    "http://157.90.232.195:3333",
    "https://157.90.232.195:3333",
]
CORS_ALLOW_CREDENTIALS = True

# Channels configuration for WebSockets
# Using InMemoryChannelLayer for development (no Redis required)
# For production, use Redis: channels_redis.core.RedisChannelLayer
CHANNEL_LAYERS = {
    'default': {
        'BACKEND': 'channels.layers.InMemoryChannelLayer',
    },
}

# Celery configuration
CELERY_BROKER_URL = config('CELERY_BROKER_URL', default='redis://localhost:6379/0')
CELERY_RESULT_BACKEND = config('CELERY_RESULT_BACKEND', default='redis://localhost:6379/0')
CELERY_ACCEPT_CONTENT = ['json']
CELERY_TASK_SERIALIZER = 'json'
CELERY_RESULT_SERIALIZER = 'json'
CELERY_TIMEZONE = 'UTC'
CELERY_TASK_TRACK_STARTED = True
CELERY_TASK_TIME_LIMIT = 30 * 60  # 30 minutes

# Business hours configuration
OPENING_TIME = config('OPENING_TIME', default=14, cast=int)  # 2 PM
CLOSING_TIME = config('CLOSING_TIME', default=2, cast=int)   # 2 AM
# Allow testing during closed hours (set to False in testing)
ENFORCE_BUSINESS_HOURS = config('ENFORCE_BUSINESS_HOURS', default=True, cast=bool)

# Logging configuration
LOGGING = {
    'version': 1,
    'disable_existing_loggers': False,
    'formatters': {
        'verbose': {
            'format': '{levelname} {asctime} {module} {message}',
            'style': '{',
        },
    },
    'handlers': {
        'console': {
            'class': 'logging.StreamHandler',
            'formatter': 'verbose',
        },
    },
    'root': {
        'handlers': ['console'],
        'level': 'INFO',
    },
    'loggers': {
        'django': {
            'handlers': ['console'],
            'level': 'INFO',
            'propagate': False,
        },
        'apps': {
            'handlers': ['console'],
            'level': 'INFO',
            'propagate': False,
        },
    },
}

# Create logs directory if it doesn't exist
os.makedirs(BASE_DIR / 'logs', exist_ok=True)

# DRF Spectacular (Swagger/OpenAPI) settings
SPECTACULAR_SETTINGS = {
    'TITLE': 'Amaya POS API',
    'DESCRIPTION': '''
# Amaya POS - Complete Point of Sale REST API

A comprehensive POS system with automatic inventory tracking, real-time WebSocket notifications, and automated reporting.

## Features
- **JWT Authentication** with role-based access (Admin, Manager, Employee)
- **Auto-generated SKU codes** for menu items (format: A######)
- **Automatic inventory deduction** when orders are created
- **Business hours enforcement** (2 PM - 2 AM)
- **Real-time WebSocket notifications** for order updates

---

## WebSocket API

### Connection Endpoint
```
ws://194.233.95.20:8001/ws/orders/
```

### Connection Flow
1. Connect to the WebSocket endpoint
2. Receive connection confirmation: `{"type": "connection_established", "message": "Connected to order updates"}`
3. Receive real-time notifications for all order events

### Message Types

#### New Order Created
```json
{
  "type": "new_order",
  "order": {
    "id": 123,
    "order_number": "ORD-20251125-001",
    "table_number": "5",
    "total_amount": "45.00",
    "status": "pending",
    "items": [...],
    "created_at": "2025-11-25T14:30:00Z"
  }
}
```

#### Order Status Updated
```json
{
  "type": "status_update",
  "order": {
    "id": 123,
    "order_number": "ORD-20251125-001",
    "status": "preparing",
    ...
  }
}
```

### JavaScript Example
```javascript
const ws = new WebSocket("ws://194.233.95.20:8001/ws/orders/");

ws.onopen = () => console.log("Connected");

ws.onmessage = (event) => {
  const data = JSON.parse(event.data);
  if (data.type === "new_order") {
    // Handle new order
  } else if (data.type === "status_update") {
    // Handle status update
  }
};
```

---

## User Roles & Permissions

| Role | Create Orders | View Reports | Manage Inventory | Manage Users |
|------|--------------|--------------|------------------|--------------|
| **ADMIN** | ✓ | ✓ | ✓ | ✓ |
| **MANAGER** | ✓ | ✓ | View Only | ✗ |
| **EMPLOYEE** | ✓ | ✗ | ✗ | ✗ |

---
''',
    'VERSION': '1.0.0',
    'SERVE_INCLUDE_SCHEMA': False,
    'COMPONENT_SPLIT_REQUEST': True,
    'SCHEMA_PATH_PREFIX': '/api/',
    'SWAGGER_UI_SETTINGS': {
        'deepLinking': True,
        'persistAuthorization': True,
        'displayOperationId': True,
        'filter': True,
    },
    'TAGS': [
        {'name': 'Authentication', 'description': 'User login, logout, and token management'},
        {'name': 'Users', 'description': 'User management (Admin only)'},
        {'name': 'Categories', 'description': 'Menu category management'},
        {'name': 'Menu Items', 'description': 'Menu item CRUD operations'},
        {'name': 'Orders', 'description': 'Order creation and management'},
        {'name': 'Inventory', 'description': 'Ingredient stock management'},
        {'name': 'Recipes', 'description': 'Menu item to ingredient mappings'},
        {'name': 'Reports', 'description': 'Sales and consumption reports'},
        {'name': 'Deals', 'description': 'Bundle/combo products combining menu items at a fixed price'},
        {'name': 'Offers', 'description': 'Discounts (percentage off or BOGO) on menu items or deals'},
        {'name': 'WebSocket', 'description': 'Real-time order notifications (see description above)'},
    ],
    'APPEND_COMPONENTS': {
        'securitySchemes': {
            'bearerAuth': {
                'type': 'http',
                'scheme': 'bearer',
                'bearerFormat': 'JWT',
            }
        }
    },
    'SECURITY': [{'bearerAuth': []}],
}
