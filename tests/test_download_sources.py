import json
from unittest.mock import MagicMock

import pytest
import requests

from scripts.download_sources import download


def test_download_and_reuse(tmp_path, monkeypatch):
    response = MagicMock()
    response.__enter__.return_value = response
    response.iter_content.return_value = [b"%PDF-1.7", b" example"]
    get = MagicMock(return_value=response)
    monkeypatch.setattr(requests, "get", get)
    url = "https://example.org/report.pdf"
    assert download(tmp_path, "report.pdf", url) == "downloaded"
    assert download(tmp_path, "report.pdf", url) == "cached"
    assert get.call_count == 1
    receipt = json.loads((tmp_path / "report.json").read_text())
    assert receipt["url"] == url and receipt["retrieved_date"]


def test_reject_non_pdf(tmp_path, monkeypatch):
    response = MagicMock()
    response.__enter__.return_value = response
    response.iter_content.return_value = [b"<html>access denied</html>"]
    monkeypatch.setattr(requests, "get", lambda *args, **kwargs: response)
    with pytest.raises(ValueError, match="non-PDF"):
        download(tmp_path, "report.pdf", "https://example.org/report.pdf")
    assert list(tmp_path.iterdir()) == []
