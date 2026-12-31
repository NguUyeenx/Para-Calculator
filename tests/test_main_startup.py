def test_second_instance_returns_before_data_migration(qt_app, tmp_path, monkeypatch):
    import main
    from core import single_instance, instance_channel, survey_store
    class Guard:
        identity = 'private-test'
        def __init__(self, *args, **kwargs): pass
        def enforce_single_instance(self): return False
        def remove_pid_files(self): pass
    monkeypatch.setattr(single_instance, 'SingleInstanceManager', Guard)
    monkeypatch.setattr(instance_channel.InstanceChannel, 'request_show', lambda self: True)
    def forbidden(*args, **kwargs): raise AssertionError('second instance touched data')
    monkeypatch.setattr(survey_store, 'SurveyStore', forbidden)
    qt_app.setQuitOnLastWindowClosed(True)
    try:
        assert main.main(['--data-dir', str(tmp_path)]) == 0
        assert not qt_app.quitOnLastWindowClosed()
    finally:
        qt_app.setQuitOnLastWindowClosed(False)
