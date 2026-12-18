"""Start a private, loopback-only MySQL demo instance and the application."""

import os
from pathlib import Path
import secrets
import socket
import subprocess
import sys
import time

ROOT = Path(__file__).resolve().parent
STATE = ROOT / ".local"
MYSQL = Path(
    os.getenv("MYSQLD", r"C:\Program Files\MySQL\MySQL Server 8.4\bin\mysqld.exe")
)


def listening(port):
    with socket.socket() as client:
        client.settimeout(0.5)
        return client.connect_ex(("127.0.0.1", port)) == 0


def start_mysql():
    STATE.mkdir(exist_ok=True)
    data = STATE / "mysql"
    secret = STATE / "db_password"
    args = [
        str(MYSQL),
        "--no-defaults",
        f"--datadir={data}",
        "--console",
        "--mysqlx=OFF",
    ]
    if not data.exists():
        if listening(13316):
            raise RuntimeError("Port 13316 is occupied")
        secret.write_text(secrets.token_hex(24))
        subprocess.run([*args, "--initialize-insecure"], check=True)
    if listening(13316):
        return
    setup = STATE / "bootstrap.sql"
    if not (STATE / "ready").exists():
        setup.write_text(
            f"ALTER USER 'root'@'localhost' IDENTIFIED BY '{secrets.token_hex(32)}';\n"
            "CREATE DATABASE IF NOT EXISTS trade_demo CHARACTER SET utf8mb4;\n"
            f"CREATE USER IF NOT EXISTS 'trade'@'127.0.0.1' IDENTIFIED BY '{secret.read_text()}';\n"
            "GRANT ALL ON trade_demo.* TO 'trade'@'127.0.0.1';\n"
        )
        args.append(f"--init-file={setup}")
    with (STATE / "mysql.log").open("a") as log:
        process = subprocess.Popen(
            [
                *args,
                "--bind-address=127.0.0.1",
                "--port=13316",
                "--innodb-buffer-pool-size=64M",
            ],
            stdout=log,
            stderr=log,
            creationflags=subprocess.CREATE_NO_WINDOW,
        )
    for _ in range(120):
        if process.poll() is not None:
            raise RuntimeError("See .local/mysql.log")
        if listening(13316):
            from store import connect

            connect().close()
            (STATE / "ready").touch()
            setup.unlink(missing_ok=True)
            return
        time.sleep(0.25)
    raise TimeoutError("MySQL startup timed out")


if __name__ == "__main__":
    os.chdir(ROOT)
    start_mysql()
    if "--db-only" not in sys.argv and not listening(8098):
        import uvicorn

        uvicorn.run("app:app", host="127.0.0.1", port=8098)
