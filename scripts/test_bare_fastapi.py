from fastapi import FastAPI
from fastapi.testclient import TestClient

app = FastAPI()

@app.get("/hello")
def hello():
    return {"msg": "world"}

print("Creating TestClient...", flush=True)
client = TestClient(app)
print("Calling client.get('/hello')...", flush=True)
resp = client.get("/hello")
print("Response:", resp.status_code, resp.json(), flush=True)
