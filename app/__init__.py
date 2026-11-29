import logging
import os
from datetime import datetime

from flask import Flask, render_template
from werkzeug.middleware.proxy_fix import ProxyFix

from config import Config
from .routes import main
from .form import orcamento_bp
from .seguranca import aplicar_cabecalhos, url_for_com_versao

log = logging.getLogger(__name__)


def create_app():
    app = Flask(__name__, template_folder='../templates', static_folder='../static')

    # Configuração (chave secreta, cookies, SITE_URL...) vem do config.py / variáveis de ambiente
    app.config.from_object(Config)
    app.secret_key = app.config['SECRET_KEY']
    if app.secret_key == 'chave-de-desenvolvimento-insegura-mudar-depois':
        log.warning("SECRET_KEY não definida no ambiente: a usar chave de desenvolvimento. "
                    "Defina SECRET_KEY nas variáveis de ambiente (ex.: Vercel).")

    # Atrás do proxy da Vercel: IP, esquema (https) e host corretos
    app.wsgi_app = ProxyFix(app.wsgi_app, x_for=1, x_proto=1, x_host=1)

    # Compressão Brotli/gzip das respostas dinâmicas (opcional: só se o pacote estiver instalado)
    try:
        from flask_compress import Compress
        Compress(app)
    except ImportError:
        pass

    app.register_blueprint(main)
    app.register_blueprint(orcamento_bp)  # <-- ESSENCIAL

    # Cabeçalhos de segurança + cache de estáticos
    app.after_request(aplicar_cabecalhos)

    # Disponibiliza SITE_URL aos templates e acrescenta ?v=<mtime> aos ficheiros estáticos
    @app.context_processor
    def _contexto_global():
        return dict(
            url_for=url_for_com_versao,
            SITE_URL=app.config['SITE_URL'],
            ANO_ATUAL=datetime.now().year,
            legal={k: app.config['LEGAL_' + k.upper()] for k in ('nome', 'nif', 'email', 'morada', 'data_atualizacao')},
        )

    @app.errorhandler(404)
    def _pagina_nao_encontrada(e):
        return render_template('404.html'), 404

    @app.errorhandler(500)
    def _erro_interno(e):
        return render_template('500.html'), 500

    return app
