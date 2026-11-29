from typing import Any

from pydantic import AnyHttpUrl
from fastmcp.server.auth import RemoteAuthProvider, require_scopes
from fastmcp.server.auth.providers.jwt import JWTVerifier

from config import settings
from logger import logger

auth: RemoteAuthProvider | None
public_tool_auth: Any
admin_tool_auth: Any

if settings.huutoapp_mcp_perform_auth:
    logger.info("MCP Server performs authentication & authorization")
    token_verifier = JWTVerifier(
        jwks_uri=f"{settings.huutoapp_mcp_idp_url}/realms/{settings.huutoapp_mcp_idp_realm}/protocol/openid-connect/certs",
        issuer=f"{settings.huutoapp_mcp_idp_url}/realms/{settings.huutoapp_mcp_idp_realm}",
        audience=settings.huutoapp_mcp_idp_audience,
    )

    authorization_server = AnyHttpUrl(
        f"{settings.huutoapp_mcp_idp_url}/realms/{settings.huutoapp_mcp_idp_realm}"
    )
    auth = RemoteAuthProvider(
        token_verifier=token_verifier,
        authorization_servers=[authorization_server],
        base_url=settings.huutoapp_mcp_server_url,  # type: ignore[arg-type]
    )

    logger.info(f"AuthN & AuthZ: authorization server={authorization_server}")
    logger.info(f"AuthN & AuthZ: JWKS URL={settings.huutoapp_mcp_idp_url}/realms/{settings.huutoapp_mcp_idp_realm}/protocol/openid-connect/certs")
    logger.info(f"AuthN & AuthZ: Issuer={settings.huutoapp_mcp_idp_url}/realms/{settings.huutoapp_mcp_idp_realm}")
    logger.info(f"AuthN & AuthZ: Audience={settings.huutoapp_mcp_idp_audience}")
    logger.info(f"AuthN & AuthZ: MCP Server base url: {settings.huutoapp_mcp_server_url}")

    public_tool_auth = require_scopes(settings.public_tool_scope)  # type: ignore[arg-type]
    admin_tool_auth = require_scopes(settings.admin_tool_scope)  # type: ignore[arg-type]

else:
    logger.info("MCP Server doesn't perform authentication & authorization")
    auth = None
    public_tool_auth = None
    admin_tool_auth = None
