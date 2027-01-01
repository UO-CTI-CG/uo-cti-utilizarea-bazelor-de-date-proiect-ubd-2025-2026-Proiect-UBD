import os
import sys
from unittest.mock import MagicMock, patch
import pytest

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "app")))
import app as iams_app


@pytest.fixture
def client():
    iams_app.app.config["TESTING"] = True
    with iams_app.app.test_client() as c:
        yield c


def _mock_db(fetchone=None, fetchall=None):
    mock_conn = MagicMock()
    mock_cur = MagicMock()
    mock_cur.fetchone.return_value = fetchone
    mock_cur.fetchall.return_value = fetchall if fetchall is not None else []
    mock_conn.cursor.return_value = mock_cur
    return mock_conn, mock_cur


def test_index_redirects_to_login_when_unauthenticated(client):
    res = client.get("/")
    assert res.status_code == 302
    assert "/login" in res.headers["Location"]


def test_login_success_sets_session(client):
    fake_user = {"user_id": 1, "role": "admin", "first_name": "David"}
    mock_conn, _ = _mock_db(fetchone=fake_user)
    with patch.object(iams_app, "get_db_connection", return_value=mock_conn):
        res = client.post("/login", data={"email": "admin@test.com", "password": "admin123"})
    assert res.status_code == 302
    assert res.headers["Location"] == "/"
    with client.session_transaction() as sess:
        assert sess["user_id"] == 1
        assert sess["role"] == "admin"


def test_login_invalid_credentials_shows_error(client):
    mock_conn, _ = _mock_db(fetchone=None)
    with patch.object(iams_app, "get_db_connection", return_value=mock_conn):
        res = client.post("/login", data={"email": "gresit@test.com", "password": "nu"})
    assert res.status_code == 200
    assert "Date incorecte!".encode("utf-8") in res.data


def test_logout_clears_session(client):
    with client.session_transaction() as sess:
        sess["user_id"] = 1
        sess["role"] = "admin"
    res = client.get("/logout")
    assert res.status_code == 302
    assert "/login" in res.headers["Location"]
    with client.session_transaction() as sess:
        assert "user_id" not in sess


def test_add_asset_rejects_invalid_hostname(client):
    mock_conn, _ = _mock_db(fetchall=[])
    with client.session_transaction() as sess:
        sess["user_id"] = 1
        sess["role"] = "admin"
    with patch.object(iams_app, "get_db_connection", return_value=mock_conn):
        res = client.post(
            "/add_asset",
            data={
                "host_name": "BAD HOST!",
                "serial_number": "SN-123",
                "ip_address": "192.168.1.10",
                "status": "Active",
                "location_id": "1",
                "user_id": "1",
                "purchase_date": "2026-01-01",
                "warranty_date": "",
            },
        )
    assert res.status_code == 200
    assert "Host Name invalid!".encode("utf-8") in res.data


def test_add_asset_rejects_invalid_ip(client):
    mock_conn, _ = _mock_db(fetchall=[])
    with client.session_transaction() as sess:
        sess["user_id"] = 1
        sess["role"] = "admin"
    with patch.object(iams_app, "get_db_connection", return_value=mock_conn):
        res = client.post(
            "/add_asset",
            data={
                "host_name": "PC-01",
                "serial_number": "SN-123",
                "ip_address": "999.999.1.1",
                "status": "Active",
                "location_id": "1",
                "user_id": "1",
                "purchase_date": "2026-01-01",
                "warranty_date": "",
            },
        )
    assert res.status_code == 200
    assert "Adresă IP invalidă!".encode("utf-8") in res.data


def test_delete_asset_forbidden_for_non_owner_user(client):
    mock_conn, _ = _mock_db(fetchone={"assigned_user_id": 1})
    with client.session_transaction() as sess:
        sess["user_id"] = 2
        sess["role"] = "user"
    with patch.object(iams_app, "get_db_connection", return_value=mock_conn):
        res = client.post("/delete_asset/SN-DESKTOP-1")
    assert res.status_code == 403


def test_delete_asset_allowed_for_admin(client):
    mock_conn, _ = _mock_db(fetchone={"assigned_user_id": 2})
    with client.session_transaction() as sess:
        sess["user_id"] = 1
        sess["role"] = "admin"
    with patch.object(iams_app, "get_db_connection", return_value=mock_conn):
        res = client.post("/delete_asset/SN-USER-1")
    assert res.status_code == 302
    assert res.headers["Location"] == "/"
    mock_conn.commit.assert_called_once()


def test_delete_asset_returns_404_when_missing(client):
    mock_conn, _ = _mock_db(fetchone=None)
    with client.session_transaction() as sess:
        sess["user_id"] = 1
        sess["role"] = "admin"
    with patch.object(iams_app, "get_db_connection", return_value=mock_conn):
        res = client.post("/delete_asset/INEXISTENT")
    assert res.status_code == 404
