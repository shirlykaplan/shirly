import base64
import secrets

from Crypto.Cipher import AES
from constants import CHUNK_SIZE


class Encryption:
    """Encrypt framed text and binary payloads with AES-GCM."""

    MASTER_KEY = b"\xa5\\\xb9\xdf\xaa\xc9M\xb5\xf7\xaf\x03\x96k,^S+\x1f\x07w\x7f\xe6\xe6\xe8\x07\x81\xca\x99'\xc4\x8f\xb6"

    def __init__(self, session_key=None):
        self.key = session_key or self.MASTER_KEY

    def encrypt_data(self, data: bytes) -> str:
        nonce = secrets.token_bytes(12)
        cipher = AES.new(self.key, AES.MODE_GCM, nonce=nonce)
        ciphertext, tag = cipher.encrypt_and_digest(data)
        return base64.b64encode(nonce + ciphertext + tag).decode()

    def decrypt_data(self, data: str) -> bytes:
        raw_data = base64.b64decode(data)
        nonce = raw_data[:12]
        ciphertext = raw_data[12:-16]
        tag = raw_data[-16:]
        cipher = AES.new(self.key, AES.MODE_GCM, nonce=nonce)
        return cipher.decrypt_and_verify(ciphertext, tag)

    def send_encrypted_bytes(self, sock, data: bytes):
        encrypted_bytes = self.encrypt_data(data).encode()
        sock.sendall(len(encrypted_bytes).to_bytes(4, byteorder="big"))
        sock.sendall(encrypted_bytes)

    def receive_encrypted_bytes(self, sock) -> bytes:
        raw_length = self._receive_exact(sock, 4)
        if not raw_length:
            return b""
        message_length = int.from_bytes(raw_length, byteorder="big")
        if message_length <= 0:
            raise ValueError("Invalid encrypted frame length")
        encrypted_data = self._receive_exact(sock, message_length)
        return self.decrypt_data(encrypted_data.decode())

    def send_encrypted_message(self, sock, message):
        if isinstance(message, str):
            message = message.encode()
        self.send_encrypted_bytes(sock, message)

    def receive_encrypted_message(self, sock) -> str:
        return self.receive_encrypted_bytes(sock).decode()

    def establish_server_session(self, sock):
        session_key = secrets.token_bytes(32)
        self.send_encrypted_bytes(sock, session_key)
        self.key = session_key

    def establish_client_session(self, sock):
        session_key = self.receive_encrypted_bytes(sock)
        if len(session_key) != 32:
            raise ValueError("Invalid session key received")
        self.key = session_key

    @staticmethod
    def _receive_exact(sock, size):
        data = bytearray()
        while len(data) < size:
            chunk = sock.recv(min(CHUNK_SIZE, size - len(data)))
            if not chunk:
                raise ConnectionError("Socket closed before the encrypted frame arrived")
            data.extend(chunk)
        return bytes(data)
