"""Read only the two configured PDF objects from Google Cloud Storage."""
import io
import os
from google.cloud import storage
from pypdf import PdfReader


def read_pdf(variable: str) -> dict:
    uri = os.environ[variable]
    if not uri.startswith("gs://") or "/" not in uri[5:]:
        raise ValueError(f"{variable} must be a gs://bucket/object URI.")
    bucket, name = uri[5:].split("/", 1)
    blob = storage.Client().bucket(bucket).blob(name)
    blob.reload(timeout=30)
    if blob.size is None or blob.size > 5_000_000:
        raise ValueError("PDF exceeds the prototype size limit.")
    data = blob.download_as_bytes(timeout=30, if_generation_match=blob.generation)
    text = "\n".join(page.extract_text() or "" for page in PdfReader(io.BytesIO(data)).pages)
    if not text.strip():
        raise ValueError("PDF contains no readable text.")
    return {"source": uri, "generation": str(blob.generation), "text": text}


def load_policy_pdf() -> dict:
    """Load policy text from the fixed LOAN_POLICY_GCS_URI object."""
    return read_pdf("LOAN_POLICY_GCS_URI")


def load_customer_profile_pdf() -> dict:
    """Load profile text from the fixed CUSTOMER_PROFILE_GCS_URI object."""
    return read_pdf("CUSTOMER_PROFILE_GCS_URI")
