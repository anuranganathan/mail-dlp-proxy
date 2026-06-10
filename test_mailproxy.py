import unittest
from unittest.mock import MagicMock, patch
import smtplib
from mailproxy import MailProxyHandler

class TestMailProxyHandler(unittest.TestCase):
    def setUp(self):
        # A mock envelope matching aiosmtpd envelope
        self.envelope = MagicMock()
        self.envelope.mail_from = 'sender@example.com'
        self.envelope.rcpt_tos = ['recipient@example.com']
        self.envelope.original_content = b'Subject: Test\n\nHello World'

    @patch('smtplib.SMTP')
    def test_deliver_plain(self, mock_smtp):
        # Arrange
        mock_server = MagicMock()
        mock_smtp.return_value = mock_server
        mock_server.sendmail.return_value = {}

        handler = MailProxyHandler(host='remote-smtp.example.com', port=25)

        # Act
        refused = handler._deliver(self.envelope)

        # Assert
        mock_smtp.assert_called_once_with('remote-smtp.example.com', 25)
        mock_server.sendmail.assert_called_once_with(
            'sender@example.com',
            ['recipient@example.com'],
            b'Subject: Test\n\nHello World'
        )
        mock_server.quit.assert_called_once()
        self.assertEqual(refused, {})

    @patch('smtplib.SMTP_SSL')
    def test_deliver_ssl(self, mock_smtp_ssl):
        # Arrange
        mock_server = MagicMock()
        mock_smtp_ssl.return_value = mock_server
        mock_server.sendmail.return_value = {}

        handler = MailProxyHandler(
            host='remote-smtp.example.com',
            port=465,
            use_ssl=True
        )

        # Act
        refused = handler._deliver(self.envelope)

        # Assert
        mock_smtp_ssl.assert_called_once_with('remote-smtp.example.com', 465)
        mock_server.sendmail.assert_called_once_with(
            'sender@example.com',
            ['recipient@example.com'],
            b'Subject: Test\n\nHello World'
        )
        mock_server.quit.assert_called_once()
        self.assertEqual(refused, {})

    @patch('smtplib.SMTP')
    def test_deliver_starttls_and_auth(self, mock_smtp):
        # Arrange
        mock_server = MagicMock()
        mock_smtp.return_value = mock_server
        mock_server.sendmail.return_value = {}

        handler = MailProxyHandler(
            host='remote-smtp.example.com',
            port=587,
            auth={'user': 'user123', 'password': 'secret_password'},
            starttls=True
        )

        # Act
        refused = handler._deliver(self.envelope)

        # Assert
        mock_smtp.assert_called_once_with('remote-smtp.example.com', 587)
        mock_server.starttls.assert_called_once()
        mock_server.ehlo.assert_called_once()
        mock_server.login.assert_called_once_with('user123', 'secret_password')
        mock_server.sendmail.assert_called_once_with(
            'sender@example.com',
            ['recipient@example.com'],
            b'Subject: Test\n\nHello World'
        )
        mock_server.quit.assert_called_once()
        self.assertEqual(refused, {})

    @patch('smtplib.SMTP')
    def test_deliver_recipients_refused(self, mock_smtp):
        # Arrange
        mock_server = MagicMock()
        mock_smtp.return_value = mock_server
        refused_recipients = {'recipient@example.com': (550, 'User unknown')}
        mock_server.sendmail.return_value = refused_recipients

        handler = MailProxyHandler(host='remote-smtp.example.com', port=25)

        # Act
        refused = handler._deliver(self.envelope)

        # Assert
        self.assertEqual(refused, refused_recipients)

    @patch('smtplib.SMTP')
    def test_deliver_smtp_exception(self, mock_smtp):
        # Arrange
        mock_server = MagicMock()
        mock_smtp.return_value = mock_server
        mock_server.sendmail.side_effect = smtplib.SMTPException('Connection lost')

        handler = MailProxyHandler(host='remote-smtp.example.com', port=25)

        # Act & Assert
        with self.assertRaises(smtplib.SMTPResponseException) as ctx:
            handler._deliver(self.envelope)
        
        self.assertEqual(ctx.exception.smtp_code, 554)
        self.assertIn('Connection lost', ctx.exception.smtp_error)

if __name__ == '__main__':
    unittest.main()
