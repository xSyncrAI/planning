"""Run one Python acceptance command with external socket dispatch denied."""

import runpy
import socket
import sys

from scripts.recovery_network import guarded_connect, install

if __name__ == "__main__":
    install()
    original_create = socket.create_connection
    original_ex = socket.socket.connect_ex

    def create_connection(address, *args, **kwargs):
        # Validate the hostname before DNS, not only the resolved TCP address.
        guarded_connect(lambda *_: None, None, address)
        return original_create(address, *args, **kwargs)

    socket.create_connection = create_connection
    socket.socket.connect_ex = lambda connection, address: guarded_connect(
        original_ex, connection, address
    )
    kind, target, *args = sys.argv[1:]
    sys.argv = [target, *args]
    if kind == "module" and target == "pytest":
        import pytest

        class RequiredAssertions:
            skipped = False

            def pytest_runtest_logreport(self, report):
                self.skipped |= report.skipped

            def pytest_collectreport(self, report):
                self.skipped |= report.skipped

            def pytest_sessionfinish(self, session):
                if self.skipped:
                    session.exitstatus = 1

        raise SystemExit(pytest.main(args, plugins=[RequiredAssertions()]))
    if kind == "module":
        runpy.run_module(target, run_name="__main__", alter_sys=True)
    elif kind == "file":
        runpy.run_path(target, run_name="__main__")
    else:
        raise ValueError("Unsupported acceptance invocation")
