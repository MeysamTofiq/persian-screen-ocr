import json
from types import SimpleNamespace
from unittest.mock import Mock, call

import pytest
from PySide6 import QtCore

from normcap import self_test


@pytest.mark.parametrize("fail", [False, True])
def test_self_test_shuts_down_qt_before_writing_report(monkeypatch, tmp_path, fail):
    app = Mock()
    data = {"version": "test", "checks": ["Qt"]}

    def check_components(directory, application):
        assert directory == tmp_path
        assert application is app
        assert not report.exists()
        if fail:
            raise RuntimeError("Component check failed")
        return data

    monkeypatch.setattr(
        self_test, "QtWidgets", SimpleNamespace(QApplication=lambda _args: app)
    )
    monkeypatch.setattr(self_test, "_check_components", check_components)
    report = tmp_path / "self-test.json"
    app.shutdown.side_effect = lambda: (
        pytest.fail("Report written before Qt shutdown") if report.exists() else None
    )
    if fail:
        with pytest.raises(RuntimeError, match="Component check failed"):
            self_test.check_installation(tmp_path, report)
        assert not report.exists()
    else:
        self_test.check_installation(tmp_path, report)
        assert json.loads(report.read_text("utf-8")) == data
    assert app.mock_calls == [
        call.closeAllWindows(),
        call.sendPostedEvents(None, QtCore.QEvent.Type.DeferredDelete),
        call.shutdown(),
    ]
