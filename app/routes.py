from flask import Blueprint, render_template, request, jsonify, Response, current_app, flash, redirect, url_for
from datetime import datetime
import logging
import os
import html
import re
import resend

from .seguranca import limite_excedido, registar_pedido, origem_valida

main = Blueprint('main', __name__)
log = logging.getLogger(__name__)

# Validação do formulário de contacto
EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]{2,}$")

# --- PALETA DE CORES PREMIUM (mesma do orçamento) ---
AZUL_MARCA = "#2b5f9e"
AZUL_ESCURO = "#1e3a5f"
AZUL_CLARO = "#e0f2fe"
FUNDO_EXTERNO = "#f1f5f9"  # Cinza muito claro (fundo da página)
TEXTO_ESCURO = "#0f172a"
TEXTO_CINZA = "#475569"

# Ajusta para o mesmo valor que usas no orçamento
PRAZO_RESPOSTA = "24 horas"


# --- ESTRUTURA BASE (O "Vidro Fosco" e "3D") ---
def gerar_layout(titulo_cabecalho, subtitulo_cabecalho, corpo_html):
    return f"""
    <!DOCTYPE html>
    <html>
    <head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1.0"></head>
    <body style="margin: 0; padding: 0; background-color: {FUNDO_EXTERNO}; font-family: 'Helvetica Neue', Helvetica, Arial, sans-serif; -webkit-font-smoothing: antialiased;">
        <table width="100%" cellpadding="0" cellspacing="0" style="background-color: {FUNDO_EXTERNO}; padding: 40px 20px;">
            <tr>
                <td align="center">

                    <!-- WRAPPER PRINCIPAL (Sombra 3D Profunda) -->
                    <table width="100%" max-width="600" cellpadding="0" cellspacing="0" style="max-width: 600px; background-color: #ffffff; border-radius: 20px; overflow: hidden; box-shadow: 0 20px 40px -10px rgba(0,0,0,0.15), 0 0 1px rgba(0,0,0,0.1);">

                        <!-- CABEÇALHO COM GRADIENTE E BORDA DE LUZ (Vidro) -->
                        <tr>
                            <td style="background: linear-gradient(135deg, {AZUL_MARCA} 0%, {AZUL_ESCURO} 100%); padding: 50px 30px; text-align: center; border-bottom: 1px solid rgba(255,255,255,0.1);">
                                <!-- Borda superior luminosa para simular vidro -->
                                <div style="height: 2px; background: rgba(255,255,255,0.2); width: 80%; margin: 0 auto 20px auto; border-radius: 2px;"></div>

                                <h1 style="margin: 0; color: #ffffff; font-size: 26px; font-weight: 700; letter-spacing: 0.5px; text-shadow: 0 2px 4px rgba(0,0,0,0.2);">
                                    {titulo_cabecalho}
                                </h1>
                                <p style="margin: 12px 0 0 0; color: rgba(255,255,255,0.8); font-size: 15px; letter-spacing: 1px; text-transform: uppercase;">
                                    {subtitulo_cabecalho}
                                </p>
                            </td>
                        </tr>

                        <!-- CORPO DO E-MAIL -->
                        <tr>
                            <td style="padding: 40px 30px;">
                                {corpo_html}
                            </td>
                        </tr>

                        <!-- RODAPÉ 3D -->
                        <tr>
                            <td style="background-color: #f8fafc; padding: 24px; text-align: center; border-top: 1px solid #e2e8f0; border-bottom-left-radius: 20px; border-bottom-right-radius: 20px;">
                                <p style="margin: 0; font-size: 12px; color: #94a3b8; font-weight: 500;">
                                    Enviado via <span style="color: {AZUL_MARCA}; font-weight: bold;">amiraldotech.online</span>
                                </p>
                                <p style="margin: 8px 0 0 0; font-size: 12px; color: #cbd5e1;">
                                    {datetime.now().strftime('%d/%m/%Y às %H:%M')} · Resposta em {PRAZO_RESPOSTA}
                                </p>
                            </td>
                        </tr>
                    </table>

                </td>
            </tr>
        </table>
    </body>
    </html>
    """


@main.route('/')
def home():
    return render_template('index.html')


# --- Páginas legais ---
@main.route('/privacidade')
def privacidade():
    return render_template('privacidade.html')


@main.route('/termos')
def termos():
    return render_template('termos.html')


# --- SEO: robots.txt e sitemap.xml ---
@main.route('/robots.txt')
def robots():
    site = current_app.config['SITE_URL']
    corpo = f"User-agent: *\nAllow: /\nDisallow: /enviar-contacto\n\nSitemap: {site}/sitemap.xml\n"
    return Response(corpo, mimetype='text/plain')


@main.route('/sitemap.xml')
def sitemap():
    site = current_app.config['SITE_URL']
    paginas = [('/', '1.0'), ('/orcamento', '0.8'), ('/privacidade', '0.3'), ('/termos', '0.3')]
    urls = ''.join(
        f"  <url><loc>{site}{caminho}</loc><priority>{prio}</priority></url>\n"
        for caminho, prio in paginas
    )
    corpo = ('<?xml version="1.0" encoding="UTF-8"?>\n'
             '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n' + urls + '</urlset>\n')
    return Response(corpo, mimetype='application/xml')


def _resposta_contacto(payload, codigo):
    """JSON para o formulário enviado por JavaScript (fetch); redirecionamento com
    mensagem (popup renderizado no servidor) quando o formulário é enviado de forma
    normal, ex.: JavaScript ainda não carregado ou em cache antiga no telemóvel."""
    if request.headers.get('X-Requested-With') == 'fetch':
        return jsonify(payload), codigo
    if payload.get('success'):
        flash('Obrigado pelo contacto! Responderei o mais breve possível.', 'sucesso')
    else:
        flash(payload.get('error') or 'Tente novamente dentro de instantes.', 'erro')
    return redirect(url_for('main.home') + '#contacto')


@main.route('/enviar-contacto', methods=['POST'])
def enviar_contacto():
    try:
        # --- VERIFICAÇÃO HONEYPOT ---
        honeypot = request.form.get('website')
        if honeypot:
            log.info("Bot detetado no formulário de contacto. Ignorando envio.")
            return _resposta_contacto({"success": True, "message": "Mensagem enviada."}, 200)
        # ----------------------------

        # Pedidos vindos de outros sites não são aceites (evita uso como "relay" de email)
        if not origem_valida():
            return _resposta_contacto({"error": "Pedido não autorizado."}, 403)

        # Limites de tamanho e remoção de quebras de linha em campos de linha única
        nome = (request.form.get('nome') or '').replace('\r', ' ').replace('\n', ' ').strip()[:120]
        email = (request.form.get('email') or '').strip()[:160]
        telefone = (request.form.get('telefone') or '').replace('\r', ' ').replace('\n', ' ').strip()[:40]
        mensagem = (request.form.get('mensagem') or '').strip()[:3000]

        # Validação básica
        if not nome or not email or not mensagem:
            return _resposta_contacto({"error": "Preencha todos os campos obrigatórios."}, 400)
        if not EMAIL_RE.match(email):
            return _resposta_contacto({"error": "Indique um email válido."}, 400)
        if not request.form.get('consentimento'):
            return _resposta_contacto({"error": "É necessário autorizar o tratamento dos dados."}, 400)

        # Anti-spam: máximo de pedidos por IP numa janela de tempo
        ip = request.remote_addr or "?"
        if limite_excedido(ip):
            return _resposta_contacto({"error": "Demasiados pedidos deste endereço. Tente mais tarde."}, 429)

        # Configurar API do Resend
        resend.api_key = os.environ.get("RESEND_API_KEY")
        remetente = os.environ.get("MAIL_FROM_CONT")

        dono = os.environ.get("OWNER_EMAIL")

        # Escapar dados para segurança
        nome_esc = html.escape(nome)
        email_esc = html.escape(email)
        telefone_esc = html.escape(telefone or 'Não fornecido')
        mensagem_esc = html.escape(mensagem).replace(chr(10), '<br>')

        # --- E-MAIL PARA TI (O DONO) ---
        corpo_dono_html = f"""
            <h2 style="color: {TEXTO_ESCURO}; font-size: 18px; margin: 0 0 16px 0; font-weight: 700;">Dados do Cliente</h2>

            <!-- CAIXA DE DADOS COM EFEITO RELEVO -->
            <table width="100%" cellpadding="0" cellspacing="0" style="background-color: #f8fafc; border: 1px solid #e2e8f0; border-radius: 12px; margin-bottom: 24px;">
                <tr><td style="padding: 20px;">
                    <table width="100%" cellpadding="0" cellspacing="0" style="font-size: 14px; color: {TEXTO_CINZA}; line-height: 1.8;">
                        <tr><td width="100" style="font-weight: 600; color: {TEXTO_ESCURO};">Nome:</td><td>{nome_esc}</td></tr>
                        <tr><td style="font-weight: 600; color: {TEXTO_ESCURO};">Email:</td><td><a href="mailto:{email_esc}" style="color: {AZUL_MARCA}; text-decoration: none; font-weight: 500;">{email_esc}</a></td></tr>
                        <tr><td style="font-weight: 600; color: {TEXTO_ESCURO};">Telefone:</td><td>{telefone_esc}</td></tr>
                    </table>
                </td></tr>
            </table>

            <h2 style="color: {TEXTO_ESCURO}; font-size: 18px; margin: 24px 0 16px 0; font-weight: 700;">Mensagem</h2>
            <div style="background-color: #eff6ff; border-left: 4px solid {AZUL_MARCA}; padding: 16px; border-radius: 0 8px 8px 0; margin-bottom: 8px;">
                <p style="margin: 0; font-size: 14px; color: {TEXTO_CINZA}; line-height: 1.6;">{mensagem_esc}</p>
            </div>
        """

        html_dono = gerar_layout("Nova Mensagem de Contacto", f"De {nome_esc}", corpo_dono_html)

        resend.Emails.send({
            "from": remetente,
            "to": [dono],
            "reply_to": email,
            "subject": f"Nova mensagem de contacto - {nome_esc}",
            "html": html_dono,
        })

        # --- E-MAIL DE AUTO-REPLY PARA O CLIENTE ---
        corpo_cliente_html = f"""
            <p style="font-size: 16px; color: {TEXTO_ESCURO}; margin-top: 0; font-weight: 500;">Olá <strong>{nome_esc}</strong>,</p>

            <p style="font-size: 15px; color: {TEXTO_CINZA}; line-height: 1.7; margin-bottom: 24px;">
                Recebemos a sua mensagem. Obrigado por entrar em contacto!
                Vou analisar o seu pedido e <strong>responderei o mais breve possível</strong>.
            </p>

            <p style="font-size: 15px; color: {TEXTO_CINZA}; line-height: 1.7; margin-bottom: 24px;">
                Se a sua mensagem for urgente, pode responder diretamente a este e-mail.
            </p>

            <div style="background-color: #f8fafc; border: 1px solid #e2e8f0; padding: 16px; border-radius: 8px; margin-top: 32px;">
                <p style="margin: 0; font-size: 13px; color: #64748b; text-align: center;">
                    <strong>O que acontece agora?</strong><br>
                    A sua mensagem foi registada. Responderei para o e-mail <strong>{email_esc}</strong>.
                </p>
            </div>

            <p style="font-size: 15px; color: {TEXTO_CINZA}; margin-top: 30px; line-height: 1.6;">
                Com os melhores cumprimentos,<br>
                <strong style="color: {TEXTO_ESCURO}; font-size: 16px;">Amiraldo Rodrigues</strong><br>
                <span style="color: {AZUL_MARCA}; font-weight: 500;">Desenvolvimento Web & Soluções Digitais</span>
            </p>
        """

        html_cliente = gerar_layout("Mensagem Recebida!", "Obrigado pelo seu contacto.", corpo_cliente_html)

        try:
            resend.Emails.send({
                "from": remetente,
                "to": [email],
                "reply_to": dono,
                "subject": "Recebemos a sua mensagem",
                "html": html_cliente,
            })
        except Exception as e:
            # Se falhar o envio para o cliente, apenas registamos no log
            # Não impedimos que o e-mail para ti tenha sido enviado com sucesso
            log.error("Falha ao enviar auto-reply para %s: %s", email, e)

        registar_pedido(ip)
        return _resposta_contacto({"success": True, "message": "Mensagem enviada."}, 200)

    except Exception as e:
        log.exception("Erro ao enviar contacto: %s", e)
        return _resposta_contacto({"error": "Falha técnica ao enviar o e-mail."}, 500)