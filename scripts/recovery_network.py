"""Deny provider network dispatch in recorded recovery probes."""

import socket


def guarded_connect(original, connection, address):
    if isinstance(address, tuple) and address[0] not in (
        "127.0.0.1",
        "localhost",
        "::1",
    ):
        raise AssertionError("external network forbidden in recovery probe")
    return original(connection, address)


def install():
    original = socket.socket.connect
    socket.socket.connect = lambda connection, address: guarded_connect(
        original, connection, address
    )
