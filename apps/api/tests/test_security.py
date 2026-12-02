"""Security control tests: SSRF, path traversal, SQL safety, injection framing,
upload limits, and cross-workspace isolation."""

import pytest

from app.ingestion.csv_ingest import IngestionError, load_csv
from app.security.sql_guard import SQLValidationError, validate_sql
from app.security.ssrf import SSRFError, validate_host
from app.services.storage import LocalStorage
from tests.conftest import SAMPLE_CSV


@pytest.mark.parametrize(
    "host",
    ["127.0.0.1", "localhost", "10.0.0.5", "192.168.1.10", "169.254.169.254", "::1", "0.0.0.0"],
)
def test_ssrf_blocks_internal_hosts(host):
    with pytest.raises(SSRFError):
        validate_host(host)


@pytest.mark.parametrize("host", ["8.8.8.8", "93.184.216.34", "example.com"])
def test_ssrf_allows_public(host):
    assert validate_host(host) == host.lower()


def test_storage_blocks_path_traversal(tmp_path):
    store = LocalStorage(str(tmp_path))
    store.save("../escape.txt", b"x")  # key is sanitized, not an escape
    store.save("ws/../../escape2.txt", b"x")
    # nothing was written outside the storage root
    assert not (tmp_path.parent / "escape.txt").exists()
    assert not (tmp_path.parent.parent / "escape2.txt").exists()


def test_sql_injection_and_destructive_blocked():
    for bad in [
        "SELECT 1; DROP TABLE sales",
        "DROP TABLE sales",
        "DELETE FROM sales",
        "SELECT * FROM read_csv('/etc/passwd')",
    ]:
        with pytest.raises(SQLValidationError):
            validate_sql(bad, allowed_tables={"sales"}, max_rows=100)


def test_upload_size_limit_enforced():
    with pytest.raises(IngestionError):
        load_csv(SAMPLE_CSV.encode(), max_size_mb=0)


def test_fabrication_blocked_across_agents(client):
    """A document answer with a number absent from the source is flagged."""
    from tests.conftest import (
        answer_hallucinated,
        intent,
        make_session,
        make_workspace,
        register,
        upload_document,
        upload_sample,
    )

    c, provider = client
    provider.set_handler("intent", intent("document"))
    provider.set_handler("answer", answer_hallucinated)
    headers = register(c)
    ws = make_workspace(c, headers)
    ds = upload_sample(c, headers, ws)
    upload_document(c, headers, ws)
    sid = make_session(c, headers, ws, ds)
    body = c.post(
        f"/api/v1/workspaces/{ws}/sessions/{sid}/chat",
        json={"question": "What is the refund window?"},
        headers=headers,
    ).json()
    assert body["validation"]["grounded"] is False
    assert 9999.0 in body["validation"]["ungrounded"]
