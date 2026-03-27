from flask import Blueprint, request, jsonify, current_app
from flask_mail import Message
from db import get_db_connection
import threading
import os
from sendgrid import SendGridAPIClient
from sendgrid.helpers.mail import Mail as SG_Mail

support_bp = Blueprint('support', __name__)

def send_async_email(app, email, subject, message):
    with app.app_context():
        # --- Try SendGrid First (Solution 2 - Bypasses Firewall) ---
        sg_api_key = app.config.get('SENDGRID_API_KEY')
        if sg_api_key and sg_api_key != 'YOUR_SENDGRID_API_KEY':
            try:
                print(f"DEBUG: Attempting to send via SendGrid API...")
                sg_msg = SG_Mail(
                    from_email=app.config['MAIL_DEFAULT_SENDER'][1],
                    to_emails=app.config['MAIL_USERNAME'],
                    subject=f"Support Request: {subject}",
                    plain_text_content=f"User Email: {email}\n\nSubject: {subject}\n\nMessage:\n{message}"
                )
                sg = SendGridAPIClient(sg_api_key)
                response = sg.send(sg_msg)
                print(f"DEBUG: SendGrid Status Code: {response.status_code}")
                if response.status_code == 202:
                    print("DEBUG: SendGrid email sent successfully!")
                    return
            except Exception as sg_err:
                print(f"DEBUG ERROR during SendGrid send: {sg_err}")

        # --- Fallback to Flask-Mail (Solution 1) ---
        try:
            mail = app.extensions.get('mail')
            if mail:
                print(f"DEBUG: Fallback - Attempting to send via SMTP...")
                msg = Message(
                    subject=f"Support Request: {subject}",
                    recipients=[app.config['MAIL_USERNAME']],
                    body=f"User Email: {email}\n\nSubject: {subject}\n\nMessage:\n{message}"
                )
                mail.send(msg)
                print("DEBUG: SMTP fallback email sent successfully!")
        except Exception as e:
            print(f"DEBUG ERROR during SMTP fallback send: {e}")

@support_bp.route('/', methods=['POST'])
def send_support_message():
    data = request.get_json()
    
    email = data.get('email')
    subject = data.get('subject')
    message = data.get('message')
    
    if not email or not subject or not message:
        return jsonify({"error": "Missing required fields"}), 400
        
    conn = get_db_connection()
    if not conn:
        return jsonify({"error": "Database connection failed"}), 500
        
    cursor = conn.cursor()
    try:
        query = "INSERT INTO support_messages (user_email, subject, content) VALUES (%s, %s, %s)"
        cursor.execute(query, (email, subject, message))
        conn.commit()
        
        # --- SEND EMAIL (ASYNC) ---
        # Start background thread to decide between SendGrid and SMTP
        thread = threading.Thread(target=send_async_email, args=(current_app._get_current_object(), email, subject, message))
        thread.start()
        
        return jsonify({"message": "Support message handled"}), 201
    except Exception as e:
        return jsonify({"error": str(e)}), 500
    finally:
        cursor.close()
        conn.close()

@support_bp.route('/', methods=['GET'])
def get_support_messages():
    conn = get_db_connection()
    if not conn:
        return jsonify({"error": "Database connection failed"}), 500
        
    cursor = conn.cursor(dictionary=True)
    try:
        cursor.execute("SELECT * FROM support_messages ORDER BY created_at DESC")
        messages = cursor.fetchall()
        return jsonify(messages), 200
    except Exception as e:
        return jsonify({"error": str(e)}), 500
    finally:
        cursor.close()
        conn.close()
