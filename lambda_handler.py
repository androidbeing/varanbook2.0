"""
lambda_handler.py – AWS Lambda entry point.

Mangum wraps the FastAPI ASGI app so that API Gateway v2 (HTTP API) events
are translated into standard ASGI scope/receive/send calls.

Lambda function handler setting: lambda_handler.handler
"""
import asyncio
import os

from mangum import Mangum

from app.main import create_app
from app.services.account_deletion import erase_job

# create_app() is called once during cold start (module load).
# Subsequent warm invocations reuse this instance.
_app = create_app()

# lifespan="off" – Lambda is ephemeral; we skip the startup/shutdown
# lifecycle (DB ping in startup) because the connection pool is created
# lazily on first query. Set to "on" only if you need startup hooks to
# run and you've tested it doesn't cause cold-start timeouts.
_web = Mangum(
    _app,
    lifespan="off",
    api_gateway_base_path=os.getenv("API_GW_BASE_PATH", "/"),
)


def handler(event, context):
    """Web requests, plus the daily schedule that erases deleted accounts."""
    if event.get("varanbook_task") == "erase_deleted_accounts":
        return {"erased": asyncio.run(erase_job())}
    return _web(event, context)
