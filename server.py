import os
import email
from email.policy import default
import json
import logging
import smtplib
import configparser
from typing import List, Optional
from pydantic import BaseModel
from fastapi import FastAPI, Depends, HTTPException, BackgroundTasks
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from fastapi.responses import FileResponse
from sqlalchemy.orm import Session

from database import SessionLocal, get_db
from models import ADUser, QuarantinedEmail

# Setup logger
logger = logging.getLogger("server")
logging.basicConfig(level=logging.INFO)

app = FastAPI(title="Email DLP Approval Portal API")

# Enable CORS for development
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Configuration helper
def get_config():
    config = configparser.ConfigParser()
    config_path = os.path.join(os.path.dirname(__file__), 'config.ini')
    if os.path.exists(config_path):
        config.read(config_path)
    return config

# Relay SMTP Approved Email helper
def relay_email(sender: str, recipients: List[str], raw_content: bytes):
    config = get_config()
    host = config.get('remote', 'host', fallback='127.0.0.1')
    port = config.getint('remote', 'port', fallback=1025)
    use_ssl = config.getboolean('remote', 'use_ssl', fallback=False)
    starttls = config.getboolean('remote', 'starttls', fallback=False)
    use_auth = config.getboolean('remote', 'smtp_auth', fallback=False)

    logger.info("Relaying approved email to final remote Exchange server %s:%d", host, port)
    
    if use_ssl:
        s = smtplib.SMTP_SSL(host, port)
    else:
        s = smtplib.SMTP(host, port)
        
    if starttls:
        s.starttls()
        s.ehlo()
        
    if use_auth:
        auth_user = config.get('remote', 'smtp_auth_user')
        auth_password = config.get('remote', 'smtp_auth_password')
        s.login(auth_user, auth_password)
        
    try:
        refused = s.sendmail(sender, recipients, raw_content)
        if refused:
            logger.warning("Recipients refused by SMTP server: %s", refused)
        return refused
    finally:
        s.quit()

# Pydantic Schemas
class ADUserCreate(BaseModel):
    email: str
    name: str
    manager_email: Optional[str] = None

class ADUserResponse(BaseModel):
    email: str
    name: str
    manager_email: Optional[str]

    class Config:
        from_attributes = True

class QuarantineListResponse(BaseModel):
    id: str
    sender: str
    recipients: str
    subject: Optional[str]
    status: str
    created_at: str
    detected_pii_count: int

# API Endpoints

@app.get("/api/quarantine", response_model=List[QuarantineListResponse])
def get_quarantine_list(status: Optional[str] = None, db: Session = Depends(get_db)):
    query = db.query(QuarantinedEmail)
    if status:
        query = query.filter(QuarantinedEmail.status == status.upper())
    
    emails = query.order_by(QuarantinedEmail.created_at.desc()).all()
    results = []
    for e in emails:
        # Count the number of matches
        try:
            matches = json.loads(e.detected_pii) if e.detected_pii else []
            count = len(matches)
        except Exception:
            count = 0
            
        results.append(QuarantineListResponse(
            id=e.id,
            sender=e.sender,
            recipients=e.recipients,
            subject=e.subject,
            status=e.status,
            created_at=e.created_at.isoformat(),
            detected_pii_count=count
        ))
    return results

@app.get("/api/quarantine/{id}")
def get_quarantine_detail(id: str, db: Session = Depends(get_db)):
    email_rec = db.query(QuarantinedEmail).filter(QuarantinedEmail.id == id).first()
    if not email_rec:
        raise HTTPException(status_code=404, detail="Quarantined email not found")

    # Parse raw bytes using email library
    body = ""
    html_body = ""
    attachments_list = []
    
    try:
        msg = email.message_from_bytes(email_rec.raw_content, policy=default)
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
                        html_body += part.get_content()
                    except Exception:
                        html_body += part.get_payload(decode=True).decode('utf-8', errors='ignore')
                elif disposition in ("attachment", "inline") and part.get_filename():
                    filename = part.get_filename()
                    content = part.get_payload(decode=True) or b""
                    attachments_list.append({
                        "filename": filename,
                        "size": len(content)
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
                    html_body = msg.get_content()
                except Exception:
                    html_body = msg.get_payload(decode=True).decode('utf-8', errors='ignore')
    except Exception as parse_err:
        logger.error("Failed to parse email message payload: %s", parse_err)
        body = "[Parsing Error: Unable to display raw body content]"

    # Resolve manager of the sender
    sender_user = db.query(ADUser).filter(ADUser.email == email_rec.sender).first()
    manager_email = sender_user.manager_email if sender_user else None

    # Load matches
    try:
        detected_pii = json.loads(email_rec.detected_pii) if email_rec.detected_pii else []
    except Exception:
        detected_pii = []

    return {
        "id": email_rec.id,
        "sender": email_rec.sender,
        "recipients": email_rec.recipients,
        "subject": email_rec.subject,
        "status": email_rec.status,
        "created_at": email_rec.created_at.isoformat(),
        "updated_at": email_rec.updated_at.isoformat(),
        "body": body,
        "html_body": html_body,
        "attachments": attachments_list,
        "detected_pii": detected_pii,
        "manager_email": manager_email
    }

@app.post("/api/quarantine/{id}/approve")
def approve_email(id: str, background_tasks: BackgroundTasks, db: Session = Depends(get_db)):
    email_rec = db.query(QuarantinedEmail).filter(QuarantinedEmail.id == id).first()
    if not email_rec:
        raise HTTPException(status_code=404, detail="Quarantined email not found")
        
    if email_rec.status != "PENDING":
        raise HTTPException(status_code=400, detail=f"Email is already in {email_rec.status} state")

    try:
        # Perform asynchronous or synchronous SMTP relay to final server
        recipients_list = [r.strip() for r in email_rec.recipients.split(",") if r.strip()]
        relay_email(email_rec.sender, recipients_list, email_rec.raw_content)
        
        # Update database record
        email_rec.status = "APPROVED"
        db.commit()
        
        logger.info("Successfully released and approved email id: %s", id)
        return {"status": "success", "message": "Email released and forwarded successfully."}
    except Exception as e:
        logger.exception("Error during SMTP relay of approved email: %s", e)
        raise HTTPException(status_code=500, detail=f"SMTP relay failed: {str(e)}")

@app.post("/api/quarantine/{id}/reject")
def reject_email(id: str, db: Session = Depends(get_db)):
    email_rec = db.query(QuarantinedEmail).filter(QuarantinedEmail.id == id).first()
    if not email_rec:
        raise HTTPException(status_code=404, detail="Quarantined email not found")
        
    if email_rec.status != "PENDING":
        raise HTTPException(status_code=400, detail=f"Email is already in {email_rec.status} state")

    email_rec.status = "REJECTED"
    db.commit()
    logger.info("Quarantined email blocked/rejected id: %s", id)
    return {"status": "success", "message": "Email blocked/rejected successfully."}

@app.get("/api/users", response_model=List[ADUserResponse])
def get_users(db: Session = Depends(get_db)):
    return db.query(ADUser).all()

@app.post("/api/users", response_model=ADUserResponse)
def create_or_update_user(user_data: ADUserCreate, db: Session = Depends(get_db)):
    user = db.query(ADUser).filter(ADUser.email == user_data.email.lower().strip()).first()
    if user:
        user.name = user_data.name
        user.manager_email = user_data.manager_email.lower().strip() if user_data.manager_email else None
    else:
        user = ADUser(
            email=user_data.email.lower().strip(),
            name=user_data.name,
            manager_email=user_data.manager_email.lower().strip() if user_data.manager_email else None
        )
        db.add(user)
    db.commit()
    db.refresh(user)
    return user


# Check if front-end production assets exist and serve them
frontend_dist = os.path.join(os.path.dirname(__file__), "frontend", "dist")
if os.path.exists(frontend_dist):
    # Mount build assets
    assets_dir = os.path.join(frontend_dist, "assets")
    if os.path.exists(assets_dir):
        app.mount("/assets", StaticFiles(directory=assets_dir), name="assets")
    
    @app.get("/{full_path:path}")
    async def serve_frontend(full_path: str):
        # If request is API, pass through
        if full_path.startswith("api/"):
            raise HTTPException(status_code=404, detail="API endpoint not found")
            
        file_path = os.path.join(frontend_dist, full_path)
        if os.path.exists(file_path) and os.path.isfile(file_path):
            return FileResponse(file_path)
            
        # Fallback to SPA index.html
        index_file = os.path.join(frontend_dist, "index.html")
        if os.path.exists(index_file):
            return FileResponse(index_file)
            
        return {"message": "DLP Admin Portal API Server. Frontend build folder dist is empty."}
else:
    @app.get("/")
    def read_root():
        return {"message": "DLP Admin Portal API Server. Frontend dist not built yet."}


if __name__ == "__main__":
    import uvicorn
    # Read server host and port details
    config = get_config()
    # By default serve FastAPI portal on port 8000
    uvicorn.run("server:app", host="127.0.0.1", port=8000, reload=True)
