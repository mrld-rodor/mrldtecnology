from flask import Blueprint, render_template, request, jsonify
import os
import html
import resend

main = Blueprint('main', __name__)

@main.route('/')
def home():
    return render_template('index.html')

@main.route('/enviar-contacto', methods=['POST'])
def enviar_contacto():
    try:
        # --- VERIFICAÇÃO HONEYPOT ---
        honeypot = request.form.get('website')
        if honeypot:
            print("BOT DETETADO no formulário de contacto! Ignorando envio.")
            return jsonify({"success": True, "message": "Mensagem enviada."}), 200
        # ----------------------------

        nome = request.form.get('nome')
        email = request.form.get('email')
        telefone = request.form.get('telefone')
        mensagem = request.form.get('mensagem')

        # Validação básica
        if not nome or not email or not mensagem:
            return jsonify({"error": "Preencha todos os campos obrigatórios."}), 400

        # Configurar API do Resend
        resend.api_key = os.environ.get("RESEND_API_KEY")
        remetente = os.environ.get("MAIL_FROM")
        
        # Destinatário (o teu e-mail)
        destinatario = "mrldtecnology@gmail.com" 

        # Corpo do e-mail formatado com escape para segurança
        nome_esc = html.escape(nome)
        email_esc = html.escape(email)
        telefone_esc = html.escape(telefone or 'Não fornecido')
        mensagem_esc = html.escape(mensagem).replace(chr(10), '<br>')

        html_content = f"""
        <h2>Nova Mensagem de Contacto</h2>
        <p><strong>Nome:</strong> {nome_esc}</p>
        <p><strong>Email:</strong> {email_esc}</p>
        <p><strong>Telefone:</strong> {telefone_esc}</p>
        <hr>
        <h3>Mensagem:</h3>
        <p>{mensagem_esc}</p>
        """

        resend.Emails.send({
            "from": remetente,
            "to": [destinatario],
            "reply_to": email,
            "subject": f"Nova mensagem de contacto - {nome_esc}",
            "html": html_content,
        })

        return jsonify({"success": True, "message": "Mensagem enviada."}), 200

    except Exception as e:
        print(f"Erro ao enviar contacto: {e}")
        return jsonify({"error": "Falha técnica ao enviar o e-mail."}), 500