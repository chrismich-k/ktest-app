from urllib.parse import parse_qs, urlsplit

from fastapi.testclient import TestClient

from mein_sonnenstrom.api import auth, csrf


def test_redirects_to_keycloak(anonymous: TestClient) -> None:
    def location() -> str:
        response = anonymous.get("/api/login-deletion", follow_redirects=False)
        assert response.status_code == 303
        assert response.headers["cache-control"] == "no-store"
        return response.headers["location"]

    url = location()
    assert url.startswith(f"{auth.ISSUER}/protocol/openid-connect/auth?")
    query = parse_qs(urlsplit(url).query)
    assert query["kc_action"] == ["delete_account"]
    assert query["client_id"] == [auth.AUDIENCE]
    assert query["redirect_uri"] == [f"{csrf.ORIGIN}/meine-anlage"]
    # 32 bytes in base64url without padding, never the same
    assert len(query["code_challenge"][0]) == 43
    assert location() != url
