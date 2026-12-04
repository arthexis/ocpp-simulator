import asyncio
import io
import ssl
import zipfile
from unittest.mock import Mock, patch

import pytest

from ocpp_simulator.diagnostic_lab import DiagnosticLab, archive, validate_lab_connection
from ocpp_simulator.charger import SimulatorChargePoint

ORIGIN="https://127.0.0.1:49153"
LOCATION=ORIGIN+"/api/diagnostics/uploads/"+"a"*64+"/upload.bin"


class Connection:
    async def send(self, message): pass
    async def recv(self): await asyncio.Future()


class Charger(SimulatorChargePoint):
    async def call(self,payload,**kwargs):
        self.sent.append(payload.status)


def test_loopback_identity_and_archive():
    validate_lab_connection("SIM-DIAG-001","ws://127.0.0.1:49152/SIM-DIAG-001")
    for cp,url in (
        ("real","ws://127.0.0.1:49152/real"),
        ("SIM-DIAG-001","ws://127.0.0.1:9000/SIM-DIAG-001"),
        ("SIM-DIAG-001","ws://example.com:49152/SIM-DIAG-001"),
        ("SIM-DIAG-001","ws://127.0.0.1:49152/other"),
    ):
        with pytest.raises(ValueError): validate_lab_connection(cp,url)
    with zipfile.ZipFile(io.BytesIO(archive())) as z:
        assert z.namelist()==["synthetic.log"]
        assert b"WARN NTP" in z.read("synthetic.log")


def test_upload_exact_scope_and_no_redirect(tmp_path):
    ca=tmp_path/"ca.pem"
    ca.write_text(ssl.DER_cert_to_PEM_cert(ssl.create_default_context().get_ca_certs(binary_form=True)[0]))
    lab=DiagnosticLab(ORIGIN,str(ca))
    assert lab.context.check_hostname and lab.context.verify_mode==ssl.CERT_REQUIRED
    assert lab.accepts(LOCATION)
    for url in (LOCATION+"?other=1",LOCATION+"/other",LOCATION.replace("49153","49154"),
                LOCATION.replace("127.0.0.1","example.com"),LOCATION.replace("https","http")):
        assert not lab.accepts(url)
    with patch("ocpp_simulator.diagnostic_lab.http.client.HTTPSConnection") as connect:
        assert not lab.upload("https://example.com")
        connect.assert_not_called()
        client=connect.return_value
        response=client.getresponse.return_value.__enter__.return_value
        response.status=302
        assert not lab.upload(LOCATION)
        connect.assert_called_once()
        client.request.assert_called_once()
        response.status=201
        assert lab.upload(LOCATION)
        assert client.request.call_args.args==("PUT",LOCATION.removeprefix(ORIGIN))
        assert client.request.call_args.kwargs["body"]==archive()


@pytest.mark.asyncio
@pytest.mark.parametrize("success,final",[(True,"Uploaded"),(False,"UploadFailed")])
async def test_notification_sequence_and_busy_rejection(success,final):
    lab=Mock()
    lab.accepts.side_effect=lambda url:url==LOCATION
    lab.upload.return_value=success
    cp=Charger("SIM-DIAG-001",Connection(),diagnostics=lab)
    cp.sent=[]
    assert cp.on_get_diagnostics("https://example.com").file_name is None
    assert cp.on_get_diagnostics(LOCATION).file_name=="synthetic.zip"
    assert cp.on_get_diagnostics(LOCATION).file_name is None
    await asyncio.wait_for(cp.shutdown_diagnostics(),timeout=3)
    assert cp.sent==["Uploading",final]
    lab.upload.assert_called_once_with(LOCATION)


def test_default_diagnostics_disabled():
    cp=SimulatorChargePoint("SIM001",Connection())
    assert cp.on_get_diagnostics(LOCATION).file_name is None
    assert cp.diagnostic_task is None
