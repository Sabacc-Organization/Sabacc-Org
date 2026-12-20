"""Start the local Sabacc server with WebSocket support when gevent is installed."""

import os
from pathlib import Path

SERVER_DIR = Path(__file__).resolve().parent
os.chdir(SERVER_DIR)

async_mode = "threading"
try:
    from gevent import monkey
    monkey.patch_all()
    async_mode = "gevent"
    os.environ["SABACC_ASYNC_MODE"] = "gevent"
except ImportError:
    print("gevent is not installed; Socket.IO will use polling.")

import app as sabacc_app

port = int(os.environ.get("SABACC_PORT") or sabacc_app.config.get("PORT") or 5000)
print(f"Starting Sabacc on http://127.0.0.1:{port} with async mode {sabacc_app.socketio.async_mode} (requested {async_mode})")
sabacc_app.socketio.run(
    sabacc_app.app,
    host="127.0.0.1",
    port=port,
    allow_unsafe_werkzeug=True,
    use_reloader=False,
)
