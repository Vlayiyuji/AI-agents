import pytest
import agent.tools
from agent import storage, critic
from agent.tools import report_tools

@pytest.fixture(autouse=True)
def isolated_dirs(tmp_path,monkeypatch):
    monkeypatch.setenv("REPORTS_DIR",str(tmp_path/"reports")); monkeypatch.setenv("SOURCES_DIR",str(tmp_path/"sources")); monkeypatch.setenv("EXPORTS_DIR",str(tmp_path/"exports"))
    (tmp_path/"reports").mkdir(); (tmp_path/"sources").mkdir(); (tmp_path/"exports").mkdir()
    storage.set_current_source(None); report_tools.clear_turn(); report_tools.clear_last_save()
    monkeypatch.setattr(critic,"review",lambda *args,**kwargs:{"issues":[]})
    yield tmp_path
