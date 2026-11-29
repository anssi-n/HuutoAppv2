from fastmcp import FastMCP
from sqlalchemy import text
from starlette.requests import Request
from starlette.responses import JSONResponse, PlainTextResponse

from db import get_fastmcp_db


def register_routes(mcp: FastMCP) -> None:
    @mcp.custom_route("/health", methods=["GET"])
    async def liveness(_: Request) -> PlainTextResponse:
        return PlainTextResponse("OK", status_code=200)

    @mcp.custom_route("/ready", methods=["GET"])
    async def readiness(_: Request) -> JSONResponse:
        try:
            async with get_fastmcp_db() as db:
                result = await db.execute(text("SELECT 1"))
                if result.scalar_one_or_none() != 1:
                    return JSONResponse(
                        {"status": "not_ready"},
                        status_code=503
                    )
        except Exception as err:
            print(err)
            return JSONResponse(
                {"status": "not_ready"},
                status_code=503
            )
        return JSONResponse({"status": "ready"}, status_code=200)
