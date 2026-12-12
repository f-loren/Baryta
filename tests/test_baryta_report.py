from urllib.parse import parse_qs, urlparse

from negpy.desktop.baryta.report import REPORT_FILE, issue_url, write_report
from negpy.kernel.system.version import get_app_version


def test_the_report_holds_the_system_the_words_and_the_log_tail(tmp_path):
    log = tmp_path / "negpy.log"
    log.write_text("".join(f"line {i}\n" for i in range(1000)), encoding="utf-8")
    folder = write_report("The window froze", None, str(tmp_path / "r"), str(log))
    text = (tmp_path / "r" / REPORT_FILE).read_text(encoding="utf-8")
    assert get_app_version() in text and "The window froze" in text
    assert "line 999" in text and "line 599\n" not in text
    assert not (tmp_path / "r" / "baryta-window.png").exists() and folder == str(tmp_path / "r")


def test_the_form_address_fills_the_bug_template():
    query = parse_qs(urlparse(issue_url("Clicks do nothing")).query)
    assert query["template"] == ["bug_report.yml"]
    assert get_app_version() in query["negpy-version"][0]
    assert query["description"][0].startswith("Clicks do nothing")
