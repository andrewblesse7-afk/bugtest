"""Local FastAPI fixtures for predictable HTTP behaviour."""
import asyncio

from fastapi import FastAPI
from fastapi.responses import JSONResponse, Response

app = FastAPI()


@app.get("/success")
@app.post("/success")
async def success():
    return {"ok": True}


@app.get("/server-error")
async def server_error():
    return JSONResponse({"error": "Internal server error"}, status_code=500)


@app.get("/not-found")
async def not_found():
    return JSONResponse({"error": "Not found"}, status_code=404)


@app.get("/unauthorized")
async def unauthorized():
    return JSONResponse({"error": "Unauthorized"}, status_code=401)


@app.get("/unavailable")
async def unavailable():
    return JSONResponse({"error": "Unavailable"}, status_code=503)


@app.get("/slow")
async def slow():
    await asyncio.sleep(0.35)
    return {"ok": True}


@app.get("/timeout")
async def timeout():
    await asyncio.sleep(2)
    return {"ok": True}


@app.get("/invalid-json")
async def invalid_json():
    return Response(content='{"missing":', media_type="application/json")
