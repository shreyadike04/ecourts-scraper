import re
import os

def safe_filename(s: str) -> str:
    s = s.strip().replace("/", "_").replace("\\", "_")
    s = re.sub(r'[^\w\-\.\(\) ]+', '_', s)
    s = re.sub(r'\s+', '_', s)
    return s[:200]

def save_pdf_bytes_from_response(resp, outpath: str) -> bool:
    """
    Given a Playwright response or a bytes-like object, save to file.
    """
    try:
        with open(outpath, "wb") as f:
            if hasattr(resp, "body"):
                f.write(resp.body())
            else:
                f.write(resp)
        return True
    except Exception:
        return False
