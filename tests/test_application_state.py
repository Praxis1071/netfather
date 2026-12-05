from gui.state import ApplicationState


def test_application_state_contains_live_monitoring_state() -> None:
    state = ApplicationState()
    assert state.discovery.running is False
    assert state.discovery.scanned == 0
    assert state.network.known_devices == 0


def test_application_state_notifies_listeners() -> None:
    state = ApplicationState()
    changes: list[bool] = []
    unsubscribe = state.subscribe(lambda: changes.append(True))

    state.discovery.running = True
    state.notify_changed()
    unsubscribe()
    state.notify_changed()

    assert changes == [True]
