import socket
import smtplib
import time
import unittest
from aiosmtpd.controller import Controller
from mailproxy import MailProxyHandler

def get_free_port():
    s = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    s.bind(('127.0.0.1', 0))
    port = s.getsockname()[1]
    s.close()
    return port

class MockRemoteHandler:
    def __init__(self):
        self.received_messages = []

    async def handle_DATA(self, server, session, envelope):
        # We need to copy/save the envelope details
        self.received_messages.append({
            'mail_from': envelope.mail_from,
            'rcpt_tos': list(envelope.rcpt_tos),
            'content': envelope.original_content
        })
        return '250 OK'

class TestMailProxyIntegration(unittest.TestCase):
    def setUp(self):
        self.remote_port = get_free_port()
        self.local_port = get_free_port()

        # Start the remote mock SMTP server
        self.remote_handler = MockRemoteHandler()
        self.remote_controller = Controller(
            self.remote_handler,
            hostname='127.0.0.1',
            port=self.remote_port
        )
        self.remote_controller.start()

        # Start the local mailproxy SMTP server
        self.proxy_handler = MailProxyHandler(
            host='127.0.0.1',
            port=self.remote_port
        )
        self.proxy_controller = Controller(
            self.proxy_handler,
            hostname='127.0.0.1',
            port=self.local_port
        )
        self.proxy_controller.start()

        # Give them a brief moment to spin up
        time.sleep(0.5)

    def tearDown(self):
        self.proxy_controller.stop()
        self.remote_controller.stop()

    def test_mail_forwarding_integration(self):
        # Arrange
        sender = 'from-proxy@example.com'
        recipients = ['to-proxy@example.com']
        message = (
            b"From: from-proxy@example.com\r\n"
            b"To: to-proxy@example.com\r\n"
            b"Subject: Integration Test\r\n"
            b"\r\n"
            b"Hello via mailproxy!"
        )

        # Act
        # Connect to local mailproxy and send mail
        with smtplib.SMTP('127.0.0.1', self.local_port) as client:
            client.sendmail(sender, recipients, message)

        # Give the async handler a small fraction of a second to complete delivery
        time.sleep(0.5)

        # Assert
        self.assertEqual(len(self.remote_handler.received_messages), 1)
        received = self.remote_handler.received_messages[0]
        self.assertEqual(received['mail_from'], sender)
        self.assertEqual(received['rcpt_tos'], recipients)
        self.assertIn(b"Hello via mailproxy!", received['content'])

if __name__ == '__main__':
    unittest.main()
