import asyncio
import os
import json
import uuid
import httpx
import logging
from typing import AsyncGenerator
from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse
from sse_starlette.sse import EventSourceResponse

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
log = logging.getLogger("oc-proxy")

ZEN_URL = "https://opencode.ai/zen"

# Load opencode auth token
auth_path = os.path.expanduser("~/.local/share/opencode/auth.json")
try:
    with open(auth_path) as f:
        auth_data = json.load(f)
    TOKEN = auth_data["opencode"]["key"]
    log.info("loaded opencode token from auth.json")
except Exception as e:
    log.error(f"failed to load auth: {e}")
    TOKEN = ""

# Fixed headers needed by zen/v1
FIXED_HEADERS = {
    "Authorization": f"Bearer {TOKEN}",
    "User-Agent": "opencode/1.14.31 ai-sdk/provider-utils/4.0.23 runtime/bun/1.3.13",
    "x-opencode-client": "cli",
    "x-opencode-project": "37f9f4f266384afc9e16",
}

client = httpx.AsyncClient(timeout=httpx.Timeout(300.0, connect=10.0))
app = FastAPI(title="OC Proxy")


@app.api_route("/{path:path}", methods=["GET", "POST", "PUT", "DELETE", "PATCH", "HEAD", "OPTIONS"])
async def proxy(request: Request, path: str):
    target = f"{ZEN_URL}/{path}" if path else ZEN_URL
    body = await request.body()

    # Generate unique session/request IDs for each call
    session_id = f"ses_{uuid.uuid4().hex[:20]}"
    request_id = f"msg_{uuid.uuid4().hex[:22]}"

    headers = {
        **FIXED_HEADERS,
        "x-opencode-session": session_id,
        "x-opencode-request": request_id,
        "Content-Type": "application/json",
    }

    is_stream = False
    if body:
        try:
            is_stream = json.loads(body).get("stream", False)
        except json.JSONDecodeError:
            pass

    try:
        resp = await client.request(
            request.method, target, headers=headers, content=body
        )

        if resp.status_code == 429:
            log.warning("rate limited, retrying with new session")
            headers["x-opencode-session"] = f"ses_{uuid.uuid4().hex[:20]}"
            await asyncio.sleep(2)
            resp = await client.request(
                request.method, target, headers=headers, content=body
            )

        if resp.status_code == 429:
            return JSONResponse(
                content={"error": {"message": "rate limited", "type": "proxy_error"}},
                status_code=503,
            )

        if is_stream:
            return EventSourceResponse(
                _stream(resp),
                media_type="text/event-stream",
            )

        try:
            data = resp.json()
        except Exception:
            text = resp.text[:500] if resp.text else "(empty)"
            log.error(f"non-json response {resp.status_code}: {text}")
            data = {"error": {"message": "upstream returned non-json", "type": "proxy_error"}}

        return JSONResponse(content=data, status_code=resp.status_code)
    except Exception as e:
        log.error(f"proxy error: {e}")
        return JSONResponse(
            content={"error": {"message": str(e), "type": "proxy_error"}},
            status_code=502,
        )


async def _stream(resp: httpx.Response) -> AsyncGenerator[dict, None]:
    async for line in resp.aiter_lines():
        if line.startswith("data: "):
            yield {"data": line[6:]}


@app.on_event("shutdown")
async def shutdown():
    await client.aclose()


if __name__ == "__main__":
    import uvicorn
    port = int(os.environ.get("OC_PROXY_PORT", 8099))
    uvicorn.run(app, host="127.0.0.1", port=port)
