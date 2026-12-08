import socket
import struct

import pytest

from network import rtnetlink


def _wire(message_type: int, payload: bytes = b"", *, sequence: int = 0, flags: int = 0) -> bytes:
    length = 16 + len(payload)
    raw = struct.pack("=IHHII", length, message_type, flags, sequence, 0) + payload
    return raw + b"\\0" * ((-length) % 4)


class _FakeNetlinkSocket:
    def __init__(self, *_args):
        self.bound = None
        self.timeout = None
        self.closed = False
        self.sent = []
        self.responses = []

    def bind(self, address):
        self.bound = address

    def sendto(self, data, address):
        self.sent.append((data, address))
        _length, message_type, _flags, sequence, _pid = struct.unpack_from("=IHHII", data)
        self.responses.append(_wire(rtnetlink.NLMSG_DONE, struct.pack("=i", 0), sequence=sequence))

    def settimeout(self, timeout):
        self.timeout = timeout

    def recvfrom(self, _size):
        if not self.responses:
            raise AssertionError("unexpected receive")
        return self.responses.pop(0), (0, 0)

    def close(self):
        self.closed = True


def test_client_sends_all_four_dump_requests_and_closes_socket(monkeypatch):
    fake = _FakeNetlinkSocket()
    monkeypatch.setattr(rtnetlink.socket, "socket", lambda *_args: fake)

    snapshot = rtnetlink.RtnetlinkClient().get_snapshot()

    assert snapshot == rtnetlink.NetlinkSnapshot()
    assert fake.bound == (0, 0)
    assert fake.closed
    assert [struct.unpack_from("=H", item[0], 4)[0] for item in fake.sent] == [
        rtnetlink.RTM_GETLINK,
        rtnetlink.RTM_GETADDR,
        rtnetlink.RTM_GETROUTE,
        rtnetlink.RTM_GETNEIGH,
    ]
    assert all(struct.unpack_from("=H", item[0], 6)[0] == 0x301 for item in fake.sent)


def test_client_raises_kernel_error_and_closes_socket(monkeypatch):
    fake = _FakeNetlinkSocket()

    def send_error(data, address):
        fake.sent.append((data, address))
        sequence = struct.unpack_from("=IHHII", data)[3]
        fake.responses.append(
            _wire(rtnetlink.NLMSG_ERROR, struct.pack("=i", -1), sequence=sequence)
        )

    fake.sendto = send_error
    monkeypatch.setattr(rtnetlink.socket, "socket", lambda *_args: fake)

    with pytest.raises(rtnetlink.NetlinkSocketError):
        rtnetlink.RtnetlinkClient().get_snapshot()
    assert fake.closed


def test_event_socket_lifecycle_is_idempotent(monkeypatch):
    fake = _FakeNetlinkSocket()
    monkeypatch.setattr(rtnetlink.socket, "socket", lambda *_args: fake)
    monitor = rtnetlink.RtnetlinkEventSocket()

    with pytest.raises(RuntimeError):
        monitor.receive(timeout=0)

    monitor.open()
    monitor.open()
    assert fake.bound == (0, rtnetlink.DEFAULT_EVENT_GROUPS)
    monitor.close()
    monitor.close()
    assert fake.closed


def test_event_socket_returns_only_unsolicited_kernel_events(monkeypatch):
    fake = _FakeNetlinkSocket()
    fake.responses.append(_wire(rtnetlink.RTM_NEWLINK, b"link", sequence=0))
    fake.responses.append(_wire(rtnetlink.RTM_NEWADDR, b"dump", sequence=9))
    monkeypatch.setattr(rtnetlink.socket, "socket", lambda *_args: fake)
    monitor = rtnetlink.RtnetlinkEventSocket()
    monitor.open()

    events = monitor.receive(timeout=0.1)

    assert len(events) == 1
    assert events[0].message_type == rtnetlink.RTM_NEWLINK
    monitor.close()


@pytest.mark.skipif(not hasattr(socket, "AF_NETLINK"), reason="Linux netlink sockets unavailable")
def test_kernel_snapshot_contains_loopback_interface():
    snapshot = rtnetlink.RtnetlinkClient(timeout=2.0).get_snapshot()

    assert any(link.name == "lo" for link in snapshot.links)


def test_event_socket_receive_keeps_local_reference_when_closed_during_timeout_setup():
    monitor = rtnetlink.RtnetlinkEventSocket()

    class CloseDuringTimeoutSocket:
        def __init__(self):
            self.closed = False

        def settimeout(self, _timeout):
            monitor.close()

        def recvfrom(self, _size):
            raise OSError("socket closed during receive")

        def close(self):
            self.closed = True

    fake = CloseDuringTimeoutSocket()
    monitor._socket = fake

    with pytest.raises(OSError, match="socket closed during receive"):
        monitor.receive(timeout=0.1)

    assert fake.closed
    assert monitor._socket is None



def test_client_rejects_interrupted_dump_and_closes_socket(monkeypatch):
    fake = _FakeNetlinkSocket()

    def send_interrupted(data, address):
        sequence = struct.unpack_from("=IHHII", data)[3]
        fake.responses.append(
            _wire(
                rtnetlink.NLMSG_DONE,
                struct.pack("=i", 0),
                sequence=sequence,
                flags=rtnetlink._NLM_F_DUMP_INTR,
            )
        )

    fake.sendto = send_interrupted
    monkeypatch.setattr(rtnetlink.socket, "socket", lambda *_args: fake)

    with pytest.raises(rtnetlink.NetlinkSocketError, match="interrupted"):
        rtnetlink.RtnetlinkClient().get_snapshot()

    assert fake.closed


def test_event_socket_preserves_nlmsg_overrun_for_resynchronization(monkeypatch):
    fake = _FakeNetlinkSocket()
    fake.responses.append(_wire(rtnetlink.NLMSG_OVERRUN))
    monkeypatch.setattr(rtnetlink.socket, "socket", lambda *_args: fake)
    monitor = rtnetlink.RtnetlinkEventSocket()
    monitor.open()

    events = monitor.receive(timeout=0.1)

    assert len(events) == 1
    assert events[0].message_type == rtnetlink.NLMSG_OVERRUN
    monitor.close()
