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
        remetente = os.environ.get("MAIL_FROM_CONT")
        
        dono = os.environ.get("OWNER_EMAIL")
        
        # Escapar dados para segurança
        nome_esc = html.escape(nome)
        email_esc = html.escape(email)
        telefone_esc = html.escape(telefone or 'Não fornecido')
        mensagem_esc = html.escape(mensagem).replace(chr(10), '<br>')

        # --- E-MAIL PARA TI (O DONO) ---
        html_dono = f"""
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
            "to": [dono],
            "reply_to": email,
            "subject": f"Nova mensagem de contacto - {nome_esc}",
            "html": html_dono,
        })

        # --- E-MAIL DE AUTO-REPLY PARA O CLIENTE ---
        # Usamos as cores e o estilo "vidro" que já usamos no orçamento
        AZUL_MARCA = "#2b5f9e"
        AZUL_ESCURO = "#1e3a5f"
        
        html_cliente = f"""
        <!DOCTYPE html>
        <html>
        <head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1.0"></head>
        <body style="margin: 0; padding: 0; background-color: #f1f5f9; font-family: 'Helvetica Neue', Helvetica, Arial, sans-serif;">
            <table width="100%" cellpadding="0" cellspacing="0" style="background-color: #f1f5f9; padding: 40px 20px;">
                <tr>
                    <td align="center">
                        <table width="100%" max-width="600" cellpadding="0" cellspacing="0" style="max-width: 600px; background-color: #ffffff; border-radius: 20px; overflow: hidden; box-shadow: 0 20px 40px -10px rgba(0,0,0,0.15);">
                            <tr>
                                <td style="background: linear-gradient(135deg, {AZUL_MARCA} 0%, {AZUL_ESCURO} 100%); padding: 50px 30px; text-align: center;">
                                    <h1 style="margin: 0; color: #ffffff; font-size: 26px; font-weight: 700;">Mensagem Recebida!</h1>
                                    <p style="margin: 12px 0 0 0; color: rgba(255,255,255,0.8); font-size: 15px; text-transform: uppercase;">Obrigado pelo seu contacto.</p>
                                </td>
                            </tr>
                            <tr>
                                <td style="padding: 40px 30px;">
                                    <p style="font-size: 16px; color: #0f172a; margin-top: 0;">Olá <strong>{nome_esc}</strong>,</p>
                                    <p style="font-size: 15px; color: #475569; line-height: 1.7;">
                                        Recebemos a sua mensagem. Obrigado por entrar em contacto! 
                                        Vou analisar o seu pedido e <strong>responderei o mais breve possível</strong>.
                                    </p>
                                    <p style="font-size: 15px; color: #475569; line-height: 1.7;">
                                        Se a sua mensagem for urgente, pode responder diretamente a este e-mail.
                                    </p>
                                    
                                    <div style="background-color: #f8fafc; border: 1px solid #e2e8f0; padding: 16px; border-radius: 8px; margin-top: 30px;">
                                        <p style="margin: 0; font-size: 13px; color: #64748b; text-align: center;">
                                            <strong>O que acontece agora?</strong><br>
                                            A sua mensagem foi registada. Responderei para o e-mail <strong>{email_esc}</strong>.
                                        </p>
                                    </div>

                                    <p style="font-size: 15px; color: #475569; margin-top: 30px;">
                                        Com os melhores cumprimentos,<br>
                                        <strong style="color: #0f172a;">Amiraldo Rodrigues</strong><br>
                                        <span style="color: {AZUL_MARCA};">Desenvolvimento Web & Soluções Digitais</span>
                                    </p>
                                </td>
                            </tr>
                            <tr>
                                <td style="background-color: #f8fafc; padding: 24px; text-align: center; border-top: 1px solid #e2e8f0;">
                                    <p style="margin: 0; font-size: 12px; color: #94a3b8;">Enviado via <strong style="color: {AZUL_MARCA};">mrldtechnology.online</strong></p>
                                </td>
                            </tr>
                        </table>
                    </td>
                </tr>
            </table>
        </body>
        </html>
        """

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
            print(f"Falha ao enviar auto-reply para {email}: {e}")

        return jsonify({"success": True, "message": "Mensagem enviada."}), 200

    except Exception as e:
        print(f"Erro ao enviar contacto: {e}")
        return jsonify({"error": "Falha técnica ao enviar o e-mail."}), 500