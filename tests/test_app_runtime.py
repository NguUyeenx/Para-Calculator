def test_shutdown_closes_services_and_emits_finished_once(qt_app, survey_controller):
    from core.app_runtime import AppRuntime

    finished = []
    runtime = AppRuntime(survey_controller)
    runtime.finished.connect(lambda: finished.append(True))

    assert runtime.request_shutdown()
    assert runtime.closing and finished == [True]
    runtime.cleanup()
    assert finished == [True]


def test_failed_exit_flush_leaves_runtime_live_until_force(survey_controller, qt_app, monkeypatch):
    from core.app_runtime import AppRuntime
    c = survey_controller
    c.update_config(center_x=333)
    c.set_running(True)
    def fail(data): raise OSError('disk full')
    monkeypatch.setattr(c.store, 'save_settings', fail)
    runtime = AppRuntime(c)
    assert not runtime.request_shutdown()
    assert c.running and not runtime.closing
    assert runtime.request_shutdown(force=True)
    assert not c.running and runtime.closing
