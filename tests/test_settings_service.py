import json
from PyQt6.QtTest import QTest


def test_settings_burst_writes_latest_value_once_and_flush_cancels_timer(qt_app, tmp_path):
    from core.settings_service import SettingsService
    from core.survey_store import SurveyStore
    store = SurveyStore(tmp_path)
    config, _ = store.load_profiles()
    service = SettingsService(store, config)
    written = []
    original = store.save_settings
    def save(data):
        original(data)
        written.append(data['center_x'])
    store.save_settings = save
    for x in range(300, 330):
        service.apply({**service.config, 'center_x': x})
    assert service.dirty and written == []
    QTest.qWait(350)
    assert written == [329] and not service.dirty
    service.apply({**service.config, 'center_x': 400})
    assert service.flush()
    QTest.qWait(350)
    assert written == [329, 400]
    assert json.loads((tmp_path/'settings.json').read_text())['center_x'] == 400


def test_settings_write_failure_preserves_disk_and_can_retry(qt_app, tmp_path, monkeypatch):
    from core.settings_service import SettingsService
    from core.survey_store import SurveyStore
    store = SurveyStore(tmp_path)
    config, _ = store.load_profiles()
    before = (tmp_path/'settings.json').read_bytes()
    service = SettingsService(store, config)
    original = store.save_settings
    def fail(data):
        raise OSError('disk full')
    monkeypatch.setattr(store, 'save_settings', fail)
    service.apply({**config, 'center_x': 401, 'future_field': {'keep': True}})
    assert not service.flush()
    assert service.dirty and 'disk full' in service.last_error
    assert (tmp_path/'settings.json').read_bytes() == before
    monkeypatch.setattr(store, 'save_settings', original)
    assert service.flush() and not service.dirty
    saved = json.loads((tmp_path/'settings.json').read_text())
    assert saved['center_x'] == 401 and saved['future_field'] == {'keep': True}
