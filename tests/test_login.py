"""Tests for the login handshake, against a real HTTP server."""

from aiohttp import ClientSession, CookieJar, web
from aiohttp.test_utils import TestServer
import pytest

from custom_components.rhythm_energy import api


@pytest.fixture
async def portal(socket_enabled, monkeypatch):
    """Serve a portal that only sets its cookie on the one-time URL."""
    state = {"token_status": 302}

    async def login(request: web.Request) -> web.Response:
        url = f"{request.url.origin()}/authn/login-via-token?token=a%2Bb"
        return web.json_response({"login_via_token_url": url})

    async def login_via_token(request: web.Request) -> web.Response:
        assert request.query["token"] == "a+b"
        response = web.Response(
            status=state["token_status"], headers={"Location": "/home"}
        )
        response.set_cookie("session", "abc", httponly=True)
        return response

    async def home(request: web.Request) -> web.Response:
        return web.Response(text="<html></html>", content_type="text/html")

    async def me(request: web.Request) -> web.Response:
        if "session" not in request.cookies:
            return web.json_response({}, status=403)
        return web.json_response({"id": "42", "premises": []})

    app = web.Application()
    app.router.add_post("/authn/login", login)
    app.router.add_get("/authn/login-via-token", login_via_token)
    app.router.add_get("/home", home)
    app.router.add_get("/customers/me", me)
    async with TestServer(app) as server:
        monkeypatch.setattr(api, "BASE_URL", str(server.make_url("")).rstrip("/"))
        yield state


async def test_login_opens_one_time_url(portal) -> None:
    async with ClientSession(cookie_jar=CookieJar(unsafe=True)) as session:
        client = api.RhythmClient(session, "user@example.com", "test-password")
        with pytest.raises(api.RhythmError, match="HTTP 403"):
            await client.get_customer()
        await client.login()
        assert (await client.get_customer()).id == "42"


async def test_login_error_hides_token(portal) -> None:
    portal["token_status"] = 500
    async with ClientSession() as session:
        client = api.RhythmClient(session, "user@example.com", "test-password")
        with pytest.raises(api.RhythmError) as err:
            await client.login()
    assert str(err.value) == "Login failed: HTTP 500"
