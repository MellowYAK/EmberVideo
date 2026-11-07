"""Shared download signing without importing the MCP gateway runtime."""
import hashlib
import hmac
import secrets
from .config import HOME


def signing_key(home=None):
    home=HOME if home is None else home
    home.mkdir(parents=True,exist_ok=True)
    path=home/'downloads.key'
    try:
        with path.open('xb') as file:file.write(secrets.token_bytes(32))
    except FileExistsError:pass
    return path.read_bytes()


def media_signature(ident,kind,expires):
    return hmac.new(signing_key(),f'media:{ident}:{kind}:{expires}'.encode(),hashlib.sha256).hexdigest()
