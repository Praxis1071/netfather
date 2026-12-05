from gui.state import ApplicationState


def test_application_state_contains_only_local_network_context() -> None:
    state = ApplicationState()
    assert state.network.interface is None
    assert state.network.local_ip is None
    assert state.network.gateway is None


def test_application_state_notifies_listeners() -> None:
    state = ApplicationState()
    changes: list[bool] = []
    unsubscribe = state.subscribe(lambda: changes.append(True))

    state.network.interface = "wlan0"
    state.notify_changed()
    unsubscribe()
    state.notify_changed()

    assert changes == [True]
