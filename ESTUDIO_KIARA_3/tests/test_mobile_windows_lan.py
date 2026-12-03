"""Windows-only isolated test of the V9 Mobile listener and local panel."""
import hashlib
import http.client
import json
import os
import ssl
import socket
import tempfile
import threading
import unittest
from pathlib import Path
from unittest.mock import patch

from kiara3.mobile_admin import route_host
from kiara3.mobile_lan import PORT, private_host
from kiara3.server import KiaraServer
from kiara3.storage import Store


@unittest.skipUnless(os.name == "nt", "Windows DPAPI and private LAN required")
class MobileWindowsLanTest(unittest.TestCase):
    def test_panel_pairing_tls_command_and_revocation(self):
        candidates = []
        try:
            candidates.append(route_host())
        except OSError:
            pass
        try:
            candidates.extend(row[4][0] for row in socket.getaddrinfo(
                socket.gethostname(), None, socket.AF_INET, socket.SOCK_STREAM))
        except OSError:
            pass
        host = None
        for candidate in dict.fromkeys(candidates):
            try:
                address = private_host(candidate)
                with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as probe:
                    probe.bind((address, 0))
                host = address
                break
            except (ValueError, OSError):
                continue
        if host is None:
            self.skipTest("Runner sem interface IPv4 privada disponível; ensaio LAN físico não executado")
        with tempfile.TemporaryDirectory() as directory:
            store = Store(Path(directory) / "test.sqlite3")
            server = KiaraServer(("127.0.0.1", 0), store, {"sources": []})
            thread = threading.Thread(target=server.serve_forever, kwargs={"poll_interval": .02}, daemon=True)
            thread.start()
            try:
                def panel(action, body=None):
                    conn = http.client.HTTPConnection("127.0.0.1", server.server_port, timeout=5)
                    try:
                        conn.request("POST", "/api/mobile/" + action, json.dumps(body or {}),
                                     {"Content-Type": "application/json", "X-Kiara-Token": server.token})
                        response = conn.getresponse()
                        return response.status, json.loads(response.read())
                    finally:
                        conn.close()

                status, state = panel("status")
                self.assertEqual((status, state["active"]), (200, False))
                with patch("kiara3.mobile_admin.route_host", return_value=host):
                    status, state = panel("start")
                self.assertEqual((status, state["active"]), (200, True))
                status, state = panel("pair")
                self.assertEqual(status, 200)
                scheme, address, port, fingerprint, pairing = state["pairing"].split("|")
                self.assertEqual((scheme, address, port), ("KIARA2", host, str(PORT)))

                cert = server.mobile_admin.service.lan.store.data["cert"]
                context = ssl.create_default_context(cadata=cert)
                context.check_hostname = False  # The exact leaf fingerprint authenticates the private IP.

                def mobile(method, path, body=None, token=None):
                    conn = http.client.HTTPSConnection(host, PORT, context=context, timeout=5)
                    headers = {"Accept": "application/json"}
                    if body is not None:
                        headers["Content-Type"] = "application/json"
                        body = json.dumps(body)
                    if token is not None:
                        headers["Authorization"] = "Bearer " + token
                    try:
                        conn.connect()
                        self.assertEqual(hashlib.sha256(conn.sock.getpeercert(binary_form=True)).hexdigest(), fingerprint)
                        conn.request(method, path, body, headers)
                        response = conn.getresponse()
                        return response.status, json.loads(response.read())
                    finally:
                        conn.close()

                wrong = ("B" if pairing[0] == "A" else "A") + pairing[1:]
                self.assertEqual(mobile("POST", "/operacao/parear", {"pairing": wrong})[0], 403)
                status, state = mobile("POST", "/operacao/parear", {"pairing": pairing})
                self.assertEqual(status, 200)
                token = state["token"]
                self.assertEqual(mobile("POST", "/operacao/parear", {"pairing": pairing})[0], 403)
                status, state = mobile("GET", "/operacao/estado", token=token)
                self.assertEqual((status, state["hold"], state["simulation"]), (200, False, False))
                self.assertIn("abrir_obs", state["actions"])
                self.assertIn("conectar_obs", state["actions"])
                self.assertEqual(mobile("POST", "/operacao/preparar", {"action": "ativar_emergencia"}, token)[0], 404)
                self.assertEqual(panel("enable", {"confirm": "OPERACAO REAL"})[0], 200)
                with patch("kiara3.obs_launcher.open_obs", return_value="iniciado") as launch:
                    status, ticket = mobile("POST", "/operacao/preparar", {"action": "abrir_obs"}, token)
                    self.assertEqual(status, 200)
                    self.assertEqual(mobile("POST", "/operacao/confirmar",
                                            {"action": "abrir_obs", "confirmation": ticket["confirmation"]}, token),
                                     (200, {"status": "verificado", "effect": "iniciado"}))
                    launch.assert_called_once_with()
                with patch.object(server.obs, "connect", return_value={"connected": True, "streaming": False}):
                    status, ticket = mobile("POST", "/operacao/preparar", {"action": "conectar_obs"}, token)
                    self.assertEqual(status, 200)
                    self.assertEqual(mobile("POST", "/operacao/confirmar",
                                            {"action": "conectar_obs", "confirmation": ticket["confirmation"]}, token),
                                     (200, {"status": "verificado", "effect": "conectado"}))
                status, ticket = mobile("POST", "/operacao/preparar", {"action": "ativar_emergencia"}, token)
                self.assertEqual(status, 200)
                self.assertEqual(mobile("POST", "/operacao/confirmar",
                                        {"action": "ativar_emergencia", "confirmation": ticket["confirmation"]}, token),
                                 (200, {"status": "verificado"}))
                status, state = mobile("GET", "/operacao/estado", token=token)
                self.assertEqual((status, state["hold"], state["simulation"]), (200, True, False))
                self.assertEqual(panel("revoke", {"confirm": "REVOGAR"})[0], 200)
                self.assertEqual(mobile("GET", "/operacao/estado", token=token)[0], 403)
                self.assertEqual(panel("stop")[0], 200)
            finally:
                server.shutdown()
                server.server_close()
                thread.join(5)
                store.close()


if __name__ == "__main__":
    unittest.main(verbosity=2)
