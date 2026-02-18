# Gunicorn config so Render's PORT is used (avoids shell $PORT expansion issues)
import os

bind = f"0.0.0.0:{os.environ.get('PORT', '5000')}"
workers = 1
threads = 2
timeout = 120
