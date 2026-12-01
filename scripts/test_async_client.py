import asyncio
from fastapi import FastAPI
import httpx

app = FastAPI()

@app.get("/hello")
async def hello():
    return {"msg": "world"}

async def main():
    transport = httpx.ASGITransport(app=app)
    async with httpx.AsyncClient(transport=transport, base_url="http://test") as client:
        print("Calling client.get('/hello')...", flush=True)
        resp = await client.get("/hello")
        print("Response:", resp.status_code, resp.json(), flush=True)

asyncio.run(main())
