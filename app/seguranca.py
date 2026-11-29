"""
seguranca.py - utilitários de segurança e cache, partilhados pela aplicação.

Tudo aqui é ADITIVO: não altera rotas nem lógica existentes.
"""
import hashlib
import logging
import os
import time
from urllib.parse import urlparse

from flask import request, url_for

log = logging.getLogger(__name__)

# ---------------------------------------------------------------------------
# Cabeçalhos de segurança
# ---------------------------------------------------------------------------
# 'unsafe-inline' mantém funcionais os <script>/<style> inline já existentes
# (orcamento/obrigado). Para endurecer mais tarde, migrar para nonces.
CSP = "; ".join([
    "default-src 'self'",
    "script-src 'self' 'unsafe-inline'",
    "style-src 'self' 'unsafe-inline'",
    "img-src 'self' data: https:",
    "font-src 'self' data:",
    "connect-src 'self'",
    "frame-src https://www.google.com",
    "object-src 'none'",
    "base-uri 'self'",
    "form-action 'self'",
    "frame-ancestors 'self'",
])


def aplicar_cabecalhos(resposta):
    h = resposta.headers
    h.setdefault("X-Content-Type-Options", "nosniff")
    h.setdefault("X-Frame-Options", "SAMEORIGIN")
    h.setdefault("Referrer-Policy", "strict-origin-when-cross-origin")
    h.setdefault("Permissions-Policy", "camera=(), microphone=(), geolocation=(), payment=()")
    # Útil para testar a CSP sem bloquear nada: definir CSP_REPORT_ONLY=1
    nome_csp = ("Content-Security-Policy-Report-Only"
                if os.environ.get("CSP_REPORT_ONLY") == "1" else "Content-Security-Policy")
    h.setdefault(nome_csp, CSP)
    if request.is_secure:
        h.setdefault("Strict-Transport-Security", "max-age=31536000; includeSubDomains")

    # Cache de estáticos: ficheiros com ?v=<hash> são imutáveis; fontes duram mais.
    if request.path.startswith("/static/"):
        if "v" in request.args:
            h["Cache-Control"] = "public, max-age=31536000, immutable"
        elif request.path.startswith("/static/fonts/"):
            h["Cache-Control"] = "public, max-age=604800"
    return resposta


# ---------------------------------------------------------------------------
# Cache busting: acrescenta ?v=<mtime> aos url_for('static', ...) nos templates
# ---------------------------------------------------------------------------
_cache_versoes: dict[tuple, str] = {}


def _versao_do_ficheiro(caminho):
    """Hash curto do CONTEÚDO do ficheiro. (A data de modificação não serve: em
    deploys como a Vercel pode ser sempre a mesma e o telemóvel ficava com a versão antiga.)"""
    st = os.stat(caminho)
    chave = (caminho, st.st_mtime_ns, st.st_size)
    if chave not in _cache_versoes:
        with open(caminho, "rb") as f:
            _cache_versoes[chave] = hashlib.md5(f.read()).hexdigest()[:10]
    return _cache_versoes[chave]


def url_for_com_versao(endpoint, **valores):
    if endpoint == "static":
        nome = valores.get("filename")
        if nome:
            try:
                from flask import current_app
                valores["v"] = _versao_do_ficheiro(os.path.join(current_app.static_folder, nome))
            except OSError:
                pass
    return url_for(endpoint, **valores)


# ---------------------------------------------------------------------------
# Anti-spam do formulário de contacto
# ---------------------------------------------------------------------------
# NOTA: em memória, por processo. Em serverless (Vercel) cada instância tem o seu
# contador, por isso reduz o abuso mas não o elimina. Para um limite global,
# usar Flask-Limiter com Redis (ex.: Upstash).
_historico: dict[str, list[float]] = {}
_MAX_IPS_EM_MEMORIA = 5000


def limite_excedido(ip, maximo=5, janela=3600):
    agora = time.time()
    if len(_historico) > _MAX_IPS_EM_MEMORIA:  # evita crescimento ilimitado
        for chave in [k for k, v in _historico.items() if not v or agora - v[-1] > janela]:
            _historico.pop(chave, None)
    registos = [t for t in _historico.get(ip, []) if agora - t < janela]
    _historico[ip] = registos
    return len(registos) >= maximo


def registar_pedido(ip):
    _historico.setdefault(ip, []).append(time.time())


def origem_valida():
    """Se o browser enviar Origin/Referer, tem de ser o nosso próprio site."""
    origem = request.headers.get("Origin") or request.headers.get("Referer")
    if not origem:
        return True
    return urlparse(origem).netloc == request.host
