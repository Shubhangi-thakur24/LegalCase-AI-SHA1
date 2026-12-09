"""Database connection resilience and local PostgreSQL auto-launch daemon."""

from __future__ import annotations

import logging
import os
import socket
import subprocess
import time
from pathlib import Path
from typing import Optional

logger = logging.getLogger(__name__)

# Known Scoop and local PostgreSQL installation candidate directories on Windows
SCOOP_POSTGRES_CANDIDATES = [
    Path(os.environ.get("USERPROFILE", "C:\\Users\\HP")) / "scoop" / "apps" / "postgresql" / "current",
    Path(os.environ.get("USERPROFILE", "C:\\Users\\HP")) / "scoop" / "apps" / "postgresql" / "18.6-5",
    Path("C:\\Program Files\\PostgreSQL\\16"),
    Path("C:\\Program Files\\PostgreSQL\\15"),
]


def check_postgres_socket(
    host: str = "127.0.0.1",
    port: int = 5432,
    timeout: float = 0.5,
) -> bool:
    """Fast-fail TCP socket probe for PostgreSQL port availability."""
    sock = None
    try:
        sock = socket.create_connection((host, port), timeout=timeout)
        return True
    except (socket.timeout, OSError):
        return False
    finally:
        if sock is not None:
            try:
                sock.close()
            except Exception:
                pass


def find_local_postgres_installation() -> Optional[tuple[Path, Path, Path]]:
    """Locate local pg_ctl executable, data directory, and log path."""
    for root in SCOOP_POSTGRES_CANDIDATES:
        if not root.exists():
            continue

        bin_pg_ctl = root / "bin" / "pg_ctl.exe"
        if not bin_pg_ctl.exists():
            bin_pg_ctl = root / "pg_ctl.exe"

        data_dir = root / "data"
        if not data_dir.exists():
            # Check parent persist or fallback
            data_dir = root.parent.parent / "persist" / "postgresql" / "data"

        log_file = root / "pg.log"

        if bin_pg_ctl.exists() and data_dir.exists():
            return bin_pg_ctl, data_dir, log_file

    return None


def check_postgres_ready(
    host: str = "127.0.0.1",
    port: int = 5432,
    timeout: float = 0.5,
) -> bool:
    """Verify PostgreSQL is accepting queries without leaving aborted raw TCP sockets."""
    if host in ("127.0.0.1", "localhost", "::1"):
        install = find_local_postgres_installation()
        if install:
            pg_isready = install[0].parent / "pg_isready.exe"
            if pg_isready.exists():
                try:
                    res = subprocess.run(
                        [str(pg_isready), "-h", host, "-p", str(port), "-q"],
                        timeout=max(1.0, timeout + 1.0),
                        creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
                        check=False,
                    )
                    return res.returncode == 0
                except Exception:
                    return False

    return check_postgres_socket(host=host, port=port, timeout=timeout)


def ensure_database_running(
    host: str = "127.0.0.1",
    port: int = 5432,
    max_wait_seconds: float = 3.5,
) -> bool:
    """Ensure PostgreSQL is accepting connections on the target port.
    
    If PostgreSQL is already running, returns True in < 2ms with zero overhead.
    If down on localhost, attempts non-blocking background launch via pg_ctl.
    """
    is_remote = host not in ("127.0.0.1", "localhost", "::1")
    socket_timeout = 2.0 if is_remote else 0.4
    if check_postgres_ready(host=host, port=port, timeout=socket_timeout):
        return True

    # Only attempt auto-launch on localhost/127.0.0.1
    if is_remote:
        logger.warning("Remote PostgreSQL at %s:%d is unreachable.", host, port)
        return False

    # If socket is already open (e.g., crash recovery in progress), wait briefly for readiness.
    if check_postgres_socket(host=host, port=port, timeout=socket_timeout):
        deadline = time.time() + max_wait_seconds
        while time.time() < deadline:
            if check_postgres_ready(host=host, port=port, timeout=0.4):
                return True
            time.sleep(0.2)
        logger.warning("PostgreSQL on %s:%d is open but did not finish startup within %.1fs.", host, port, max_wait_seconds)
        return False

    install = find_local_postgres_installation()
    if not install:
        logger.warning(
            "PostgreSQL is not responding on %s:%d, and no local installation was discovered.",
            host,
            port,
        )
        return False

    pg_ctl, data_dir, log_file = install

    # Clean up stale postmaster.pid from ungraceful shutdown/restarts
    pid_file = data_dir / "postmaster.pid"
    if pid_file.exists():
        try:
            with open(pid_file, "r", encoding="utf-8") as f:
                first_line = f.readline().strip()
            if first_line.isdigit():
                stale_pid = int(first_line)
                is_alive = False
                try:
                    import psutil
                    is_alive = psutil.pid_exists(stale_pid)
                except Exception:
                    pass
                if not is_alive:
                    logger.info("Cleaning up stale PostgreSQL postmaster.pid (PID %d is dead).", stale_pid)
                    pid_file.unlink(missing_ok=True)
        except Exception:
            pass

    logger.info("Attempting automatic background start of PostgreSQL using %s...", pg_ctl)

    try:
        # Launch pg_ctl start detached in background
        flags = getattr(subprocess, "CREATE_NO_WINDOW", 0)
        subprocess.Popen(
            [str(pg_ctl), "start", "-D", str(data_dir), "-l", str(log_file)],
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            creationflags=flags,
        )
    except Exception as launch_err:
        logger.warning("Failed to invoke pg_ctl: %s", launch_err)
        return False

    # Poll for query readiness (not merely socket acceptance during WAL recovery)
    start_time = time.time()
    while time.time() - start_time < max_wait_seconds:
        time.sleep(0.2)
        if check_postgres_ready(host=host, port=port, timeout=0.4):
            logger.info("PostgreSQL successfully started and accepting connections on port %d.", port)
            return True

    logger.warning("PostgreSQL auto-launch initiated but port %d did not open within %.1fs.", port, max_wait_seconds)
    return False
