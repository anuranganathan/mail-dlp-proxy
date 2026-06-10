import asyncio
import configparser
import logging
import os
import smtplib
import sys
import email
from email.policy import default
import json
import re
import uuid
from time import sleep

from aiosmtpd.controller import Controller

from database import SessionLocal, engine, Base
from models import ADUser, QuarantinedEmail
from dlp import DLPScanner

# Ensure DB tables are created
Base.metadata.create_all(bind=engine)

__version__ = '1.0.2-dlp'

# Configure logging
logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(name)s - %(levelname)s - %(message)s')
logger = logging.getLogger("mailproxy")

def seed_dummy_ad():
    """Seeds a dummy Active Directory user list for testing manager hierarchy."""
    db = SessionLocal()
    try:
        if db.query(ADUser).count() == 0:
            users = [
                ADUser(email="alice@company.com", name="Alice Sender", manager_email="bob@company.com"),
                ADUser(email="bob@company.com", name="Bob Manager", manager_email="charlie@company.com"),
                ADUser(email="charlie@company.com", name="Charlie Director", manager_email="security@company.com"),
                ADUser(email="security@company.com", name="Security Admin", manager_email=None)
            ]
            db.add_all(users)
            db.commit()
            logger.info("Dummy Active Directory seeded with sample hierarchy.")
    except Exception as e:
        logger.error("Failed to seed dummy AD: %s", e)
    finally:
        db.close()


class MailProxyHandler:
    def __init__(self, host, port=0, auth=None, use_ssl=False, starttls=False, dlp_config=None):
        self._host = host
        self._port = port
        auth = auth or {}
        self._auth_user = auth.get('user')
        self._auth_password = auth.get('password')
        self._use_ssl = use_ssl
        self._starttls = starttls
        self.dlp_config = dlp_config or {}
        self.scanner = DLPScanner()

    async def handle_DATA(self, server, session, envelope):
        try:
            raw_content = envelope.original_content
            msg = email.message_from_bytes(raw_content, policy=default)
            
            # Extract basic fields
            sender = (envelope.mail_from or msg.get('From', '')).strip().lower()
            recipients = [r.strip().lower() for r in envelope.rcpt_tos]
            subject = msg.get('Subject', '')
            
            # Extract plain text content and attachments
            body = ""
            attachments = []
            
            if msg.is_multipart():
                for part in msg.walk():
                    content_type = part.get_content_type()
                    disposition = part.get_content_disposition()
                    
                    if content_type == "text/plain" and disposition is None:
                        try:
                            body += part.get_content()
                        except Exception:
                            body += part.get_payload(decode=True).decode('utf-8', errors='ignore')
                    elif content_type == "text/html" and disposition is None:
                        try:
                            html_text = part.get_content()
                        except Exception:
                            html_text = part.get_payload(decode=True).decode('utf-8', errors='ignore')
                        # Clean HTML tags to avoid Presidio regex confusion
                        body += "\n" + re.sub(r'<[^>]+>', ' ', html_text)
                    elif disposition in ("attachment", "inline") and part.get_filename():
                        filename = part.get_filename()
                        try:
                            content = part.get_payload(decode=True)
                        except Exception:
                            content = part.get_content()
                            if isinstance(content, str):
                                content = content.encode('utf-8')
                        attachments.append({
                            "filename": filename,
                            "content": content
                        })
            else:
                content_type = msg.get_content_type()
                if content_type == "text/plain":
                    try:
                        body = msg.get_content()
                    except Exception:
                        body = msg.get_payload(decode=True).decode('utf-8', errors='ignore')
                elif content_type == "text/html":
                    try:
                        html_text = msg.get_content()
                    except Exception:
                        html_text = msg.get_payload(decode=True).decode('utf-8', errors='ignore')
                    body = re.sub(r'<[^>]+>', ' ', html_text)
            
            # Scan with DLP Engine
            scan_result = self.scanner.scan_email(body, attachments)
            
            if scan_result["has_confidential_data"]:
                logger.info("DLP Flagged: confidential data detected in email from %s", sender)
                
                # Check DB for manager
                db = SessionLocal()
                try:
                    user = db.query(ADUser).filter(ADUser.email == sender).first()
                    manager_email = user.manager_email if user else None
                    if not manager_email:
                        manager_email = "security@company.com"
                        logger.warning("No manager found in dummy AD for %s. Quarantining to %s", sender, manager_email)
                    
                    # Create quarantined record
                    q_id = str(uuid.uuid4())
                    q_email = QuarantinedEmail(
                        id=q_id,
                        sender=sender,
                        recipients=",".join(recipients),
                        subject=subject,
                        raw_content=raw_content,
                        status="PENDING",
                        detected_pii=json.dumps(scan_result["matches"])
                    )
                    db.add(q_email)
                    db.commit()
                    
                    # Send manager email notification
                    self._notify_manager(sender, manager_email, subject, recipients, scan_result["matches"], q_id)
                    
                    # Return quarantined status code so mail client knows it was handled
                    return "250 OK (Quarantined for manager approval)"
                except Exception as db_err:
                    logger.exception("Database error while quarantining email: %s", db_err)
                    return "451 Local database error, try again later"
                finally:
                    db.close()
            else:
                # Clean mail, deliver immediately
                logger.info("Email from %s is clean. Forwarding...", sender)
                refused = self._deliver_raw(envelope.mail_from, envelope.rcpt_tos, raw_content)
                if refused:
                    logger.warning("Some recipients refused: %s", refused)
                return "250 OK"
                
        except Exception as e:
            logger.exception("Exception in handle_DATA: %s", e)
            return "451 Internal mailproxy processing error"

    def _deliver(self, envelope):
        return self._deliver_raw(envelope.mail_from, envelope.rcpt_tos, envelope.original_content)

    def _deliver_raw(self, mail_from, rcpt_tos, raw_content):
        refused = {}
        try:
            if self._use_ssl:
                s = smtplib.SMTP_SSL(self._host, self._port)
            else:
                s = smtplib.SMTP(self._host, self._port)
            if self._starttls:
                s.starttls()
                s.ehlo()
            if self._auth_user and self._auth_password:
                s.login(self._auth_user, self._auth_password)
            try:
                refused = s.sendmail(
                    mail_from,
                    rcpt_tos,
                    raw_content
                )
            finally:
                s.quit()
            return refused
        except (OSError, smtplib.SMTPException) as e:
            logger.exception('got %s', e.__class__)
            errcode = getattr(e, 'smtp_code', 554)
            errmsg = getattr(e, 'smtp_error', None)
            if errmsg is None:
                errmsg = str(e) or e.__class__.__name__
            if isinstance(errmsg, bytes):
                errmsg = errmsg.decode('utf-8', errors='ignore')
            else:
                errmsg = str(errmsg)
            raise smtplib.SMTPResponseException(errcode, errmsg)

    def _notify_manager(self, sender, manager_email, subject, recipients, matches, quarantine_id):
        portal_url = self.dlp_config.get('portal_url', 'http://localhost:8000')
        from_addr = self.dlp_config.get('sender_address', 'dlp-alerts@company.com')
        
        pii_badges = "".join([f"<span class='badge'>{m['entity_type']} ({m['source']})</span>" for m in matches[:5]])
        if len(matches) > 5:
            pii_badges += f"<span class='badge'>+{len(matches)-5} more</span>"

        # Email body HTML
        html = f"""
<!DOCTYPE html>
<html>
<head>
    <style>
        body {{ font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, Helvetica, Arial, sans-serif; background-color: #f8fafc; color: #1e293b; padding: 20px; }}
        .card {{ background: white; border-radius: 12px; padding: 24px; box-shadow: 0 4px 6px -1px rgba(0, 0, 0, 0.1); border: 1px solid #e2e8f0; max-width: 600px; margin: 0 auto; }}
        .header {{ border-bottom: 2px solid #ef4444; padding-bottom: 12px; margin-bottom: 20px; }}
        .title {{ color: #b91c1c; font-size: 20px; font-weight: bold; }}
        .detail-row {{ display: flex; margin-bottom: 10px; }}
        .detail-label {{ font-weight: 600; width: 120px; color: #475569; }}
        .detail-value {{ flex: 1; }}
        .badge {{ background-color: #fee2e2; color: #991b1b; padding: 4px 8px; border-radius: 6px; font-size: 12px; font-weight: 600; margin-right: 5px; display: inline-block; margin-bottom: 5px; }}
        .btn-group {{ display: flex; gap: 12px; margin-top: 24px; }}
        .btn {{ display: inline-block; padding: 10px 20px; border-radius: 8px; font-weight: 600; text-decoration: none; text-align: center; font-size: 14px; }}
        .btn-primary {{ background: linear-gradient(135deg, #6366f1, #4f46e5); color: white; }}
        .btn-secondary {{ background: #f1f5f9; color: #475569; border: 1px solid #cbd5e1; }}
    </style>
</head>
<body>
    <div class="card">
        <div class="header">
            <div class="title">⚠️ Email Quarantined: DLP Security Alert</div>
        </div>
        <p>An email sent by your direct report, <strong>{sender}</strong>, contains confidential information and has been quarantined. Your approval is required to release it.</p>
        
        <div class="detail-row">
            <div class="detail-label">Subject:</div>
            <div class="detail-value">{subject or "(No Subject)"}</div>
        </div>
        <div class="detail-row">
            <div class="detail-label">Recipients:</div>
            <div class="detail-value">{", ".join(recipients)}</div>
        </div>
        <div class="detail-row">
            <div class="detail-label">PII Found:</div>
            <div class="detail-value">
                {pii_badges}
            </div>
        </div>

        <div class="btn-group">
            <a href="{portal_url}?id={quarantine_id}" class="btn btn-primary">Review in Portal</a>
        </div>
        <p style="font-size: 11px; color: #94a3b8; margin-top: 20px;">This is an automated security notification from your company's DLP System.</p>
    </div>
</body>
</html>
"""
        
        # Build MIME message
        from email.mime.multipart import MIMEMultipart
        from email.mime.text import MIMEText
        
        msg = MIMEMultipart('alternative')
        msg['Subject'] = f"DLP Approval Required: {subject or '(No Subject)'}"
        msg['From'] = from_addr
        msg['To'] = manager_email
        
        # Attach HTML content
        msg.attach(MIMEText(html, 'html'))
        
        # Send via self._deliver_raw
        try:
            logger.info("Sending DLP manager approval notification to %s...", manager_email)
            self._deliver_raw(from_addr, [manager_email], msg.as_bytes())
            logger.info("Notification sent successfully.")
        except Exception as e:
            logger.error("Failed to send manager notification email: %s", e)


if __name__ == '__main__':
    if len(sys.argv) == 2:
        config_path = sys.argv[1]
    else:
        config_path = os.path.join(
            sys.path[0],
            'config.ini'
        )
    if not os.path.exists(config_path):
        raise Exception("Config file not found: {}".format(config_path))

    config = configparser.ConfigParser()
    config.read(config_path)

    # Seed mock AD if configured
    if config.getboolean('ad_dummy', 'auto_seed', fallback=True):
        seed_dummy_ad()

    use_auth = config.getboolean('remote', 'smtp_auth', fallback=False)
    if use_auth:
        auth = {
            'user': config.get('remote', 'smtp_auth_user'),
            'password': config.get('remote', 'smtp_auth_password')
        }
    else:
        auth = None

    dlp_conf = {
        'portal_url': config.get('dlp', 'portal_url', fallback='http://localhost:8000'),
        'sender_address': config.get('dlp', 'sender_address', fallback='dlp-alerts@company.com')
    }

    controller = Controller(
        MailProxyHandler(
            host=config.get('remote', 'host'),
            port=config.getint('remote', 'port', fallback=25),
            auth=auth,
            use_ssl=config.getboolean('remote', 'use_ssl', fallback=False),
            starttls=config.getboolean('remote', 'starttls', fallback=False),
            dlp_config=dlp_conf
        ),
        hostname=config.get('local', 'host', fallback='127.0.0.1'),
        port=config.getint('local', 'port', fallback=25)
    )
    
    logger.info("Starting SMTP Proxy on %s:%s...", config.get('local', 'host', fallback='127.0.0.1'), config.getint('local', 'port', fallback=25))
    controller.start()
    try:
        while controller.loop.is_running():
            sleep(0.2)
    except KeyboardInterrupt:
        logger.info("Stopping SMTP Proxy...")
        controller.stop()
