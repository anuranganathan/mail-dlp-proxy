import io
import logging
import re
import pdfplumber
import docx
import openpyxl

# Set up logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

# Try to import presidio, fallback to a regex parser if not loaded yet (during pip install)
try:
    from presidio_analyzer import AnalyzerEngine, PatternRecognizer, Pattern
    from presidio_analyzer.nlp_engine import NlpEngineProvider
    HAS_PRESIDIO = True
except ImportError:
    HAS_PRESIDIO = False
    logger.warning("Presidio analyzer not installed or failed to import. Falling back to regex.")

def extract_text_from_pdf(file_bytes: bytes) -> str:
    text = ""
    try:
        with pdfplumber.open(io.BytesIO(file_bytes)) as pdf:
            for page in pdf.pages:
                page_text = page.extract_text()
                if page_text:
                    text += page_text + "\n"
    except Exception as e:
        logger.error("Failed to extract text from PDF: %s", e)
    return text

def extract_text_from_docx(file_bytes: bytes) -> str:
    text = ""
    try:
        doc = docx.Document(io.BytesIO(file_bytes))
        for para in doc.paragraphs:
            if para.text:
                text += para.text + "\n"
        for table in doc.tables:
            for row in table.rows:
                for cell in row.cells:
                    if cell.text:
                        text += cell.text + " "
                text += "\n"
    except Exception as e:
        logger.error("Failed to extract text from DOCX: %s", e)
    return text

def extract_text_from_xlsx(file_bytes: bytes) -> str:
    text = ""
    try:
        wb = openpyxl.load_workbook(io.BytesIO(file_bytes), data_only=True)
        for sheet in wb.worksheets:
            for row in sheet.iter_rows(values_only=True):
                row_str = " ".join([str(val) for val in row if val is not None])
                if row_str.strip():
                    text += row_str + "\n"
    except Exception as e:
        logger.error("Failed to extract text from XLSX: %s", e)
    return text

class DLPScanner:
    def __init__(self):
        if HAS_PRESIDIO:
            try:
                # Configure Presidio to use the small model en_core_web_sm
                nlp_config = {
                    "nlp_engine_name": "spacy",
                    "models": [{"lang_code": "en", "model_name": "en_core_web_sm"}]
                }
                provider = NlpEngineProvider(nlp_configuration=nlp_config)
                nlp_engine = provider.create_engine()
                self.analyzer = AnalyzerEngine(nlp_engine=nlp_engine)
                
                # Add custom keyword recognizer for corporate secrets
                keywords = ["confidential", "secret", "internal only", "proprietary", "restricted", "do not distribute"]
                patterns = [Pattern(name="confidential_keywords", regex=r"\b(" + "|".join(keywords) + r")\b", score=0.85)]
                keyword_recognizer = PatternRecognizer(
                    supported_entity="CONFIDENTIAL_KEYWORD",
                    patterns=patterns,
                    context=keywords
                )
                self.analyzer.registry.add_recognizer(keyword_recognizer)
                logger.info("Presidio Analyzer initialized successfully with custom keywords.")
            except Exception as e:
                logger.error("Error initializing Presidio Analyzer: %s. Falling back to regex.", e)
                self.analyzer = None
        else:
            self.analyzer = None

    def scan_text(self, text: str) -> list:
        if not text:
            return []
        
        matches = []
        sensitive_entities = {
            "CREDIT_CARD",
            "US_SSN",
            "US_BANK_NUMBER",
            "US_PASSPORT",
            "US_DRIVERS_LICENSE",
            "CRYPTO",
            "CONFIDENTIAL_KEYWORD"
        }

        if HAS_PRESIDIO and self.analyzer:
            try:
                # Use spaCy model to extract PII
                results = self.analyzer.analyze(text=text, language="en")
                for r in results:
                    if r.entity_type in sensitive_entities and r.score >= 0.5:
                        start = max(0, r.start - 30)
                        end = min(len(text), r.end + 30)
                        snippet = text[start:end].replace("\n", " ")
                        matches.append({
                            "entity_type": r.entity_type,
                            "score": r.score,
                            "snippet": f"...{snippet}..."
                        })
            except Exception as e:
                logger.error("Presidio analyze error: %s. Falling back to regex.", e)

        # Always run regex scans to supplement Presidio (e.g. for mock cards/SSNs in test runs)
        # Credit Card
        cc_matches = re.finditer(r"\b(?:\d[ -]*?){13,16}\b", text)
        for m in cc_matches:
            start = max(0, m.start() - 30)
            end = min(len(text), m.end() + 30)
            matches.append({
                "entity_type": "CREDIT_CARD",
                "score": 0.8,
                "snippet": f"...{text[start:end]}..."
            })
        
        # SSN
        ssn_matches = re.finditer(r"\b\d{3}-\d{2}-\d{4}\b", text)
        for m in ssn_matches:
            start = max(0, m.start() - 30)
            end = min(len(text), m.end() + 30)
            matches.append({
                "entity_type": "US_SSN",
                "score": 0.85,
                "snippet": f"...{text[start:end]}..."
            })

        # Keywords
        kw_matches = re.finditer(r"\b(confidential|secret|internal only|proprietary|restricted)\b", text, re.IGNORECASE)
        for m in kw_matches:
            start = max(0, m.start() - 30)
            end = min(len(text), m.end() + 30)
            matches.append({
                "entity_type": "CONFIDENTIAL_KEYWORD",
                "score": 0.85,
                "snippet": f"...{text[start:end]}..."
            })

        return matches

    def scan_email(self, body: str, attachments: list) -> dict:
        """
        Scans both the email body and any attachment files.
        attachments: List of dicts with keys 'filename' and 'content' (bytes).
        """
        all_matches = []
        
        # Scan body text
        body_matches = self.scan_text(body)
        for bm in body_matches:
            bm["source"] = "email_body"
            all_matches.append(bm)
            
        # Scan attachments
        for att in attachments:
            filename = att.get("filename", "")
            content = att.get("content", b"")
            att_text = ""
            
            if filename.lower().endswith(".pdf"):
                att_text = extract_text_from_pdf(content)
            elif filename.lower().endswith(".docx"):
                att_text = extract_text_from_docx(content)
            elif filename.lower().endswith((".xlsx", ".xls")):
                att_text = extract_text_from_xlsx(content)
            
            if att_text:
                att_matches = self.scan_text(att_text)
                for am in att_matches:
                    am["source"] = f"attachment: {filename}"
                    all_matches.append(am)
                    
        return {
            "has_confidential_data": len(all_matches) > 0,
            "matches": all_matches
        }
