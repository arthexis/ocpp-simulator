"""Opt-in, synthetic-only diagnostic transfers to an isolated loopback Collector."""
from __future__ import annotations

import http.client
import io
import re
import ssl
from urllib.parse import urlsplit
import zipfile

CP = re.compile(r"SIM-DIAG-[A-Za-z0-9_-]{1,48}\Z", re.ASCII)
UPLOAD = re.compile(r"/api/diagnostics/uploads/[0-9a-f]{64}/upload\.bin\Z", re.ASCII)
LOOPBACK = {"127.0.0.1", "::1"}
# Do not point at existing standard production listeners.
MIN_LAB_PORT = 49152


def _endpoint(url, schemes):
    try:
        parsed=urlsplit(url)
        if (parsed.scheme not in schemes or parsed.hostname not in LOOPBACK
                or parsed.port is None or parsed.port < MIN_LAB_PORT
                or parsed.username is not None or parsed.password is not None
                or parsed.fragment or parsed.query
                or any(ord(ch)<=32 or ord(ch)>=127 for ch in url)):
            raise ValueError()
        return parsed
    except (TypeError, ValueError):
        raise ValueError("Synthetic diagnostics require an explicit high-port loopback endpoint") from None


def validate_lab_connection(cp, url):
    parsed=_endpoint(url, {"ws","wss"})
    if not CP.fullmatch(cp) or parsed.path!="/"+cp:
        raise ValueError("Synthetic diagnostics require a SIM-DIAG identity and exact URL path")


def archive():
    """No real system logs, files, identity or secrets."""
    output=io.BytesIO()
    with zipfile.ZipFile(output,"w",compression=zipfile.ZIP_DEFLATED) as z:
        info=zipfile.ZipInfo("synthetic.log",date_time=(2026,1,1,0,0,0))
        z.writestr(info,"INFO Synthetic laboratory fixture\nWARN NTP delayed\nERROR DNS resolution failed\n")
    return output.getvalue()


class DiagnosticLab:
    def __init__(self,origin,ca):
        parsed=_endpoint(origin,{"https"})
        if parsed.path not in ("","/"):
            raise ValueError("Synthetic Collector must be an origin")
        self.host=parsed.hostname
        self.port=parsed.port
        self.context=ssl.SSLContext(ssl.PROTOCOL_TLS_CLIENT)
        self.context.load_verify_locations(cafile=ca)

    def accepts(self,location):
        try:
            parsed=_endpoint(location,{"https"})
            return (parsed.hostname==self.host and parsed.port==self.port
                    and UPLOAD.fullmatch(parsed.path) is not None)
        except (TypeError,ValueError):
            return False

    def upload(self,location):
        if not self.accepts(location):
            return False
        try:
            body=archive()
            client=http.client.HTTPSConnection(self.host,self.port,timeout=5,context=self.context)
            try:
                client.request("PUT",urlsplit(location).path,body=body,headers={
                    "Content-Type":"application/octet-stream","Content-Length":str(len(body)),
                    "Connection":"close"})
                with client.getresponse() as response:
                    # Do not follow redirects, read arbitrary bodies, or retry.
                    return 200 <= response.status < 300
            finally:
                client.close()
        except (OSError,ValueError,http.client.HTTPException):
            return False
