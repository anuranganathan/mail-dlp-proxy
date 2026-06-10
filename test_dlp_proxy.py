import unittest
import json
from dlp import DLPScanner
from database import SessionLocal, Base, engine
from models import ADUser, QuarantinedEmail

class TestDLPProxySystem(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        # Create database tables for testing
        Base.metadata.create_all(bind=engine)
        cls.scanner = DLPScanner()

    def setUp(self):
        self.db = SessionLocal()
        # Clean test tables
        self.db.query(ADUser).delete()
        self.db.query(QuarantinedEmail).delete()
        self.db.commit()

    def tearDown(self):
        self.db.close()

    def test_dlp_scanner_detects_credit_card(self):
        text = "Hello, my credit card number is 4111-2222-3333-4444. Please keep it safe."
        result = self.scanner.scan_email(text, [])
        self.assertTrue(result["has_confidential_data"])
        
        card_matches = [m for m in result["matches"] if m["entity_type"] == "CREDIT_CARD"]
        self.assertTrue(len(card_matches) > 0)

    def test_dlp_scanner_detects_ssn(self):
        text = "Employee SSN details are: 000-12-3456."
        result = self.scanner.scan_email(text, [])
        self.assertTrue(result["has_confidential_data"])
        
        ssn_matches = [m for m in result["matches"] if m["entity_type"] == "US_SSN"]
        self.assertTrue(len(ssn_matches) > 0)

    def test_dlp_scanner_detects_keywords(self):
        text = "This message is strictly proprietary and restricted. Do not distribute."
        result = self.scanner.scan_email(text, [])
        self.assertTrue(result["has_confidential_data"])
        
        kw_matches = [m for m in result["matches"] if m["entity_type"] == "CONFIDENTIAL_KEYWORD"]
        self.assertTrue(len(kw_matches) > 0)

    def test_dlp_scanner_ignores_clean_text(self):
        text = "Hello team, let's meet tomorrow at 10 AM to discuss the project status."
        result = self.scanner.scan_email(text, [])
        self.assertFalse(result["has_confidential_data"])
        self.assertEqual(len(result["matches"]), 0)

    def test_dummy_ad_insertion_and_query(self):
        # Insert users
        manager = ADUser(email="bob@company.com", name="Bob Manager", manager_email="charlie@company.com")
        employee = ADUser(email="alice@company.com", name="Alice Employee", manager_email="bob@company.com")
        self.db.add(manager)
        self.db.add(employee)
        self.db.commit()

        # Query and verify
        user = self.db.query(ADUser).filter(ADUser.email == "alice@company.com").first()
        self.assertIsNotNone(user)
        self.assertEqual(user.name, "Alice Employee")
        self.assertEqual(user.manager_email, "bob@company.com")

        mgr = self.db.query(ADUser).filter(ADUser.email == user.manager_email).first()
        self.assertIsNotNone(mgr)
        self.assertEqual(mgr.name, "Bob Manager")

    def test_quarantine_insertion_and_status(self):
        q_mail = QuarantinedEmail(
            id="test-uuid-1234",
            sender="alice@company.com",
            recipients="client@external.com",
            subject="Financial statement",
            raw_content=b"Subject: Financial statement\n\nHere is our secret info",
            status="PENDING",
            detected_pii=json.dumps([{"entity_type": "CONFIDENTIAL_KEYWORD", "score": 0.85, "snippet": "secret info"}])
        )
        self.db.add(q_mail)
        self.db.commit()

        # Retrieve and verify
        record = self.db.query(QuarantinedEmail).filter(QuarantinedEmail.id == "test-uuid-1234").first()
        self.assertIsNotNone(record)
        self.assertEqual(record.status, "PENDING")
        
        # Approve and check change
        record.status = "APPROVED"
        self.db.commit()
        
        updated = self.db.query(QuarantinedEmail).filter(QuarantinedEmail.id == "test-uuid-1234").first()
        self.assertEqual(updated.status, "APPROVED")

if __name__ == '__main__':
    unittest.main()
