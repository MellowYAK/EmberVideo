"""Standard local MCP entry point. No relay, public URL or HTTP OAuth required."""
import contextlib
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))


def main():
    import os
    os.environ["EMBER_MCP_TRANSPORT"] = "stdio"
    # Keep startup messages off the JSON-RPC stdout channel.
    with contextlib.redirect_stdout(sys.stderr):
        from ember_video import config
        # Local media links belong to the local delivery gateway. Do not overwrite
        # the installation's persisted public URL or external OAuth configuration.
        config.PUBLIC = "http://127.0.0.1:8893"
        from scripts import local_services
        from ember_video.config import AUDIO
        import httpx
        from urllib.parse import urlsplit
        endpoint = urlsplit(AUDIO)
        if endpoint.scheme != "http" or endpoint.hostname not in ("127.0.0.1", "localhost", "::1"):
            raise RuntimeError("Local MCP requires a loopback audio service")
        local_services.control("voice_service", "start")
        deadline = time.monotonic() + 90
        while True:
            try:
                with httpx.Client(timeout=2, trust_env=False) as client:
                    response = client.get(AUDIO + "/models")
                if response.status_code == 200:
                    break
            except httpx.HTTPError:
                pass
            if time.monotonic() >= deadline:
                raise RuntimeError("voice_service did not become ready; inspect .tools/services/voice_service.log")
            time.sleep(.5)
        local_services.control("video_gateway", "start")
        from ember_video.gateway import mcp
    # MCP SDK owns stdin/stdout. The backend follows the ordinary owned-service lifecycle.
    mcp.run(transport="stdio")


if __name__ == "__main__":
    main()
