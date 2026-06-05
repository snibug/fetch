"""Convert PDF bytes to Markdown.

Default path uses pymupdf4llm (fast, light). With hq=True, marker-pdf is used
for higher fidelity; if marker isn't installed, it falls back to pymupdf4llm.
"""
from __future__ import annotations


def _marker_markdown(body: bytes) -> str:
    import tempfile

    from marker.converters.pdf import PdfConverter
    from marker.models import create_model_dict
    from marker.output import text_from_rendered

    with tempfile.NamedTemporaryFile(suffix=".pdf") as f:
        f.write(body)
        f.flush()
        converter = PdfConverter(artifact_dict=create_model_dict())
        rendered = converter(f.name)
    text, _, _ = text_from_rendered(rendered)
    return text


def _pymupdf_markdown(body: bytes) -> str:
    import pymupdf
    import pymupdf4llm

    doc = pymupdf.open(stream=body, filetype="pdf")
    return pymupdf4llm.to_markdown(doc)


def pdf_bytes_to_markdown(body: bytes, hq: bool = False) -> str:
    if hq:
        try:
            return _marker_markdown(body)
        except ImportError:
            pass  # fall back to the light path
    return _pymupdf_markdown(body)
