import asyncio
from fastapi import FastAPI
from fastapi.responses import Response, JSONResponse

app = FastAPI()


@app.get("/success")
@app.post("/success")
async def success():
    return {"ok": True}


@app.get("/slow")
async def slow():
    await asyncio.sleep(.4)
    return {"ok": True}


@app.get("/timeout")
async def timeout():
    await asyncio.sleep(2)
    return {"ok": True}


@app.get("/invalid-json")
async def invalid_json():
    return Response("{", media_type="application/json")


@app.get("/{scenario}")
async def failure(scenario: str):
    codes = {"server-error": 500, "not-found": 404, "unauthorized": 401, "unavailable": 503}
    return JSONResponse({"error": scenario}, status_code=codes.get(scenario,404))
