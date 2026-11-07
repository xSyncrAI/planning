"""Incremental multipart framing only; never interprets uploaded file contents."""

import re
from email import policy
from email.parser import BytesHeaderParser

from src.authorization import AccessDenied
from src.intake_storage import WIRE_LIMIT

FORMATS = {
    ".pdf": {"application/pdf"},
    ".csv": {"text/csv", "application/csv"},
    ".txt": {"text/plain"},
    ".eml": {"message/rfc822"},
}


class Multipart:
    def __init__(self, content_type, storage):
        match = re.fullmatch(
            r'multipart/form-data;\s*boundary=(?:"'
            r'([A-Za-z0-9\x27()+_,./:=? -]{1,70})"|'
            r"([A-Za-z0-9\x27()+_,./:=?-]{1,70}))",
            content_type or "",
        )
        if not match:
            raise AccessDenied(422, "invalid_intake")
        boundary = (match[1] or match[2]).encode("ascii")
        self.marker = b"\r\n--" + boundary
        self.initial = b"--" + boundary + b"\r\n"
        self.storage, self.buffer, self.state = storage, b"", "initial"
        self.wire = 0

    def headers(self, data):
        if len(data) > 8192:
            raise AccessDenied(413, "intake_limit")
        headers = BytesHeaderParser(policy=policy.default).parsebytes(
            data + b"\r\n\r\n"
        )
        if headers.defects or set(k.lower() for k in headers) - {
            "content-disposition",
            "content-type",
        }:
            raise AccessDenied(422, "invalid_intake")
        for key in ("Content-Disposition", "Content-Type"):
            if len(headers.get_all(key, [])) != 1:
                raise AccessDenied(422, "invalid_intake")
        disposition = headers["Content-Disposition"]
        if (
            disposition.defects
            or headers.get_content_disposition() != "form-data"
            or headers.get_param("name", header="content-disposition") != "files"
        ):
            raise AccessDenied(422, "invalid_intake")
        params = headers.get_params(header="content-disposition")[1:]
        if len(params) != 2 or {k for k, v in params} != {"name", "filename"}:
            raise AccessDenied(422, "invalid_intake")
        name = headers.get_filename()
        if (
            not name
            or len(name) > 1024
            or any(ord(c) < 32 for c in name)
            or "\x7f" in name
        ):
            raise AccessDenied(422, "invalid_intake")
        media = str(headers["Content-Type"]).lower()
        extension = "." + name.rsplit(".", 1)[-1].lower()
        if extension not in FORMATS or media not in FORMATS[extension] | {
            "application/octet-stream"
        }:
            raise AccessDenied(415, "unsupported_media_type")
        self.storage.start(name, media)

    def feed(self, data):
        self.wire += len(data)
        if self.wire > WIRE_LIMIT:
            raise AccessDenied(413, "intake_limit")
        # A transport chunk may be arbitrarily large. Bound parser working buffers.
        for offset in range(0, len(data), 65536):
            self.buffer += data[offset : offset + 65536]
            self.parse()
        if self.wire - self.storage.total > 1_000_000:
            raise AccessDenied(413, "intake_limit")

    def parse(self):
        while True:
            if self.state == "initial":
                if len(self.buffer) < len(self.initial):
                    return
                if not self.buffer.startswith(self.initial):
                    raise AccessDenied(422, "invalid_intake")
                self.buffer = self.buffer[len(self.initial) :]
                self.state = "headers"
            elif self.state == "headers":
                pos = self.buffer.find(b"\r\n\r\n")
                if pos < 0:
                    if len(self.buffer) > 8192:
                        raise AccessDenied(413, "intake_limit")
                    return
                self.headers(self.buffer[:pos])
                self.buffer = self.buffer[pos + 4 :]
                self.state = "body"
            elif self.state == "body":
                pos = self.buffer.find(self.marker)
                if pos < 0:
                    size = max(0, len(self.buffer) - len(self.marker) - 2)
                    if size:
                        self.storage.write(self.buffer[:size])
                        self.buffer = self.buffer[size:]
                    return
                if len(self.buffer) < pos + len(self.marker) + 2:
                    return
                suffix = self.buffer[
                    pos + len(self.marker) : pos + len(self.marker) + 2
                ]
                if suffix not in (b"--", b"\r\n"):
                    # A boundary-looking byte sequence inside the file is data.
                    size = pos + 2
                    self.storage.write(self.buffer[:size])
                    self.buffer = self.buffer[size:]
                    continue
                self.storage.write(self.buffer[:pos])
                self.storage.end()
                self.buffer = self.buffer[pos + len(self.marker) + 2 :]
                self.state = "done" if suffix == b"--" else "headers"
            else:
                if self.buffer not in (b"", b"\r", b"\r\n"):
                    raise AccessDenied(422, "invalid_intake")
                return

    def finish(self):
        if (
            self.state != "done"
            or self.buffer not in (b"", b"\r\n")
            or not self.storage.files
        ):
            raise AccessDenied(422, "invalid_intake")
