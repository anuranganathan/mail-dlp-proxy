import smtplib
from email.mime.text import MIMEText
from email.mime.multipart import MIMEMultipart
import sys

def send_email(subject, body, sender="alice@company.com", recipient="external@gmail.com", port=2525):
    msg = MIMEMultipart()
    msg['From'] = sender
    msg['To'] = recipient
    msg['Subject'] = subject
    msg.attach(MIMEText(body, 'plain'))
    
    print(f"Sending email from '{sender}' to '{recipient}' on proxy port {port}...")
    try:
        with smtplib.SMTP('127.0.0.1', port) as server:
            response = server.sendmail(sender, [recipient], msg.as_string())
            # For smtplib, if it succeeds but is quarantined, we print the response.
            # However, standard sendmail returns an empty dict on success or throws SMTPResponseException.
            print("Proxy accepted the email successfully.")
    except smtplib.SMTPResponseException as e:
        print(f"SMTP Error {e.smtp_code}: {e.smtp_error.decode('utf-8', errors='ignore')}")
    except Exception as e:
        print("Failed to send email:", e)

if __name__ == "__main__":
    mode = sys.argv[1] if len(sys.argv) > 1 else "all"

    if mode in ("clean", "all"):
        print("--- Sending Clean Email ---")
        send_email(
            "Project Review Meeting", 
            "Hi, let's meet tomorrow at 10 AM to discuss the team's engineering milestones. No sensitive content is here."
        )

    if mode in ("confidential", "all"):
        print("\n--- Sending Suspicious (Confidential) Email ---")
        send_email(
            "Confidential Financial Report", 
            "Hello, please review the payroll details. The credit card number is 4111-2222-3333-4444 and my SSN is 000-12-3456. This document is strictly confidential and proprietary."
        )
