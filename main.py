from fastmcp import FastMCP

from app.auth import build_auth_provider
from app.config import get_settings
from app.dependencies import get_container
from app.tools.category import register_category_tools
from app.tools.confirmation import register_confirmation_tools
from app.tools.expense import register_expense_tools
from app.tools.report import register_report_tools


def create_mcp() -> FastMCP:
    settings = get_settings()
    auth_provider = build_auth_provider(settings)

    mcp = FastMCP(
        name=settings.app_name,
        auth=auth_provider,
    )

    register_category_tools(
        mcp,
        lambda: get_container().category_service,
        lambda: get_container().mutation_service,
    )
    register_expense_tools(
        mcp,
        lambda: get_container().expense_service,
        lambda: get_container().mutation_service,
    )
    register_confirmation_tools(mcp, lambda: get_container().mutation_service)
    register_report_tools(mcp, lambda: get_container().report_service)
    return mcp


mcp = create_mcp()


if __name__ == "__main__":
    settings = get_settings()
    mcp.run(
        transport=settings.mcp_transport,
        host=settings.mcp_host,
        port=settings.mcp_port,
        path=settings.mcp_path,
    )
