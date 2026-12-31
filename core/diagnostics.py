"""Local rotated diagnostics, with final-output secret redaction."""
from collections import deque
import logging
from logging.handlers import RotatingFileHandler
from pathlib import Path
import re

_secrets = deque(maxlen=256)


def register_secret(value):
    if value and len(str(value)) >= 6 and str(value) not in _secrets:
        _secrets.append(str(value))


def redact(value):
    text = str(value)
    for secret in tuple(_secrets):
        text = text.replace(secret, '[redacted]')
    return re.sub(r'(?i)((?:authorization|token|secret)\s*[:=]\s*)([^\s,;]+)',
                  r'\1[redacted]', text)


class RedactingFormatter(logging.Formatter):
    def format(self, record):
        return redact(super().format(record))


def configure_logging(directory):
    directory = Path(directory)
    directory.mkdir(parents=True, exist_ok=True)
    root = logging.getLogger()
    for handler in tuple(root.handlers):
        if getattr(handler, '_para_log', False):
            root.removeHandler(handler)
            handler.close()
    handler = RotatingFileHandler(directory/'para.log', maxBytes=5*1024*1024, backupCount=3, encoding='utf-8')
    handler._para_log = True
    handler.setFormatter(RedactingFormatter('%(asctime)s %(levelname)s %(name)s %(message)s'))
    root.addHandler(handler)
    root.setLevel(logging.INFO)
    for item in root.handlers:
        if isinstance(item, logging.StreamHandler) and not getattr(item, '_para_log', False):
            item.setFormatter(RedactingFormatter('%(levelname)s %(message)s'))
