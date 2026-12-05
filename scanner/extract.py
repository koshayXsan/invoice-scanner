import os
import time

from google import genai
from google.genai import errors

from .models import Invoice

PROMPT = """You are reading the text of one invoice. The text came from a PDF and
may contain OCR mistakes.

Fill in the fields from the invoice. Rules:
- If the document is not an invoice or bill at all, set is_invoice to false and leave every other field null.
- Only use what is actually on the invoice. If a field is missing, leave it null.
- Amounts are plain numbers with no currency symbols or commas.
- Dates must be in YYYY-MM-DD format.
- Copy GSTINs and the IRN exactly, without spaces.

Invoice text:
"""

_client = None


def get_client():
    global _client
    if _client is None:
        # reads GEMINI_API_KEY from the environment
        _client = genai.Client()
    return _client


def extract_invoice(text, retries=3):
    model = os.getenv("GEMINI_MODEL", "gemini-3.5-flash")

    for attempt in range(1, retries + 1):
        try:
            response = get_client().models.generate_content(
                model=model,
                contents=PROMPT + text,
                config={
                    "response_mime_type": "application/json",
                    "response_schema": Invoice,
                    "temperature": 0,
                },
            )
            return response.parsed
        except errors.APIError as e:
            # 429 = rate limited, 5xx = Google side. Worth waiting and retrying.
            if attempt == retries or not (e.code == 429 or e.code >= 500):
                raise
            wait = 2 ** attempt
            print(f"  Gemini error {e.code}, retrying in {wait}s...")
            time.sleep(wait)
