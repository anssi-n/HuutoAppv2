from fastmcp import FastMCP
from fastmcp.server.lifespan import lifespan

from db import engine
from redis_queue import redis_client
from huutomcp.auth import auth
from huutomcp.routes import register_routes
from huutomcp.tools.titles import titles


@lifespan
async def app_lifespan(server):
    try:
        await redis_client.connect()
        yield {}
    finally:
        await engine.dispose()
        await redis_client.disconnect()


mcp = FastMCP("HuutoApp MCP Server",
              auth=auth,
              lifespan=app_lifespan)

mcp.mount(titles)
register_routes(mcp)
