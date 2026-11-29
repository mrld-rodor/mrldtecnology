import os
from dotenv import load_dotenv

load_dotenv()

# Em produção (Vercel) os cookies só devem circular por HTTPS.
_EM_PRODUCAO = bool(os.environ.get('VERCEL')) or os.environ.get('SESSION_COOKIE_SECURE') == '1'


class Config:
    SECRET_KEY = os.environ.get('SECRET_KEY') or 'chave-de-desenvolvimento-insegura-mudar-depois'

    # URL público do site (usado em canonical, Open Graph, sitemap e JSON-LD)
    SITE_URL = (os.environ.get('SITE_URL') or 'https://amiraldotech.online').rstrip('/')

    # Cookies de sessão (usados pelo token CSRF do orçamento)
    SESSION_COOKIE_HTTPONLY = True
    SESSION_COOKIE_SAMESITE = 'Lax'
    SESSION_COOKIE_SECURE = _EM_PRODUCAO

    # Limita o tamanho máximo de um pedido (formulários são pequenos)
    MAX_CONTENT_LENGTH = 1 * 1024 * 1024

    # Cache de ficheiros estáticos (ver app/seguranca.py)
    SEND_FILE_MAX_AGE_DEFAULT = 3600
