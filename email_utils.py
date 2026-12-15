import abc
import base64
import logging
import os
import threading

from email.message import EmailMessage
from google.auth.transport.requests import Request
from google.oauth2.credentials import Credentials
from google_auth_oauthlib.flow import InstalledAppFlow
from googleapiclient.discovery import build
from pathlib import Path


_logger = logging.getLogger(__name__)


class EmailSender(abc.ABC):
    @abc.abstractmethod
    def send(self, from_email: str, to_email: str, subject: str, body_html: str):
        pass


class GoogleAuth:
    SCOPES = ["https://www.googleapis.com/auth/gmail.send"]

    _token_path: Path | str
    _creds: Credentials
    _refresh_lock: threading.Lock

    def __init__(self, token_path: Path | str):
        if not os.path.exists(token_path):
            raise FileNotFoundError(f"Token file not found: {token_path}")

        self._token_path = token_path
        self._creds = self._load_credential()
        self._refresh_lock = threading.Lock()

    def get(self, force_refresh: bool = False):
        if self._creds.expired or force_refresh:
            self._refresh_token()

        return self._creds

    def _load_credential(self):
        _logger.info(f'Loading credentials from {self._token_path}...')
        creds = Credentials.from_authorized_user_file(self._token_path, scopes=self.SCOPES)
        if not creds.valid and not creds.expired:
            raise ValueError("Credential from token is not valid.")
        if not creds.refresh_token:
            raise ValueError("No refresh token available. Please reauthorize.")

        return creds

    def _refresh_token(self):
        with self._refresh_lock:
            _logger.info('Refreshing expired credentials...')
            self._creds.refresh(Request())
            self._save_token(self._creds, self._token_path)

    @classmethod
    def reauthorize(cls, credential_path: Path | str, token_path: Path | str):
        _logger.info('Starting new authorization flow...')
        flow = InstalledAppFlow.from_client_secrets_file(
            credential_path, cls.SCOPES
        )
        creds = flow.run_local_server(port=0)
        cls._save_token(creds, token_path)

    @classmethod
    def _save_token(cls, creds, token_path: Path | str):
        _logger.info(f'Saving credentials to {token_path}...')
        os.makedirs(os.path.dirname(token_path), exist_ok=True)
        with open(token_path, "w") as token:
            token.write(creds.to_json())


class GmailSender(EmailSender):

    _auth: GoogleAuth

    def __init__(self, auth: GoogleAuth):
        self._auth = auth

    def send(self, from_email: str, to_email: str, subject: str, body_html: str):
        _logger.info(f'Sending email to {to_email}...')

        creds = self._auth.get()

        message = EmailMessage()
        message.set_content(body_html, subtype='html')
        message["To"] = to_email
        message["From"] = from_email
        message["Subject"] = subject

        service = build("gmail", "v1", credentials=creds)
        encoded_message = base64.urlsafe_b64encode(message.as_bytes()).decode()
        create_message = {"raw": encoded_message}
        # pylint: disable=E1101
        send_message = (
            service.users()
            .messages()
            .send(userId="me", body=create_message)
            .execute()
        )
        _logger.info(f'Email is sent (message Id: {send_message["id"]}).')

