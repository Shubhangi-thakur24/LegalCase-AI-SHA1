import socket
import time

for host in ["127.0.0.1", "localhost"]:
    t0 = time.time()
    try:
        s = socket.create_connection((host, 6379), timeout=0.2)
        s.close()
        print(f"{host}:6379 connected in {time.time()-t0:.3f}s", flush=True)
    except Exception as e:
        print(f"{host}:6379 failed ({type(e).__name__}: {e}) in {time.time()-t0:.3f}s", flush=True)
