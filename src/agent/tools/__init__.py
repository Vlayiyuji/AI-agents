"""Регистрация инструментов и публичный интерфейс реестра."""
from agent.tools import registry, source_tool, report_tools
registry.register("read_source",source_tool.read_source,source_tool.SCHEMA)
registry.register("save_report",report_tools.save_report,report_tools.SAVE_SCHEMA)
registry.register("list_reports",report_tools.list_reports,report_tools.LIST_SCHEMA)
registry.register("get_report",report_tools.get_report,report_tools.GET_SCHEMA)
schemas=registry.schemas
names=registry.names
call=registry.call
