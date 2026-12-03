import threading
import unittest
from types import SimpleNamespace

from kiara3.mobile_control import NativeBackend


class FakeObs:
    def __init__(self, result=None, error=None):
        self.result = result
        self.error = error
        self.calls = 0

    def connect(self):
        self.calls += 1
        if self.error:
            raise RuntimeError(self.error)
        return self.result


class MobileObsConnectionTests(unittest.TestCase):
    def backend(self, obs):
        server = SimpleNamespace(
            obs=obs,
            store=SimpleNamespace(),
            obs_coordinator=SimpleNamespace(lock=threading.RLock()),
            control_revision=lambda: (7, 3),
        )
        return NativeBackend(server)

    def test_connects_kiara_to_obs_without_starting_stream(self):
        obs = FakeObs({"connected": True, "streaming": False, "scene": "Kiara"})
        self.assertEqual(self.backend(obs).apply("conectar_obs", (7, 3)), "conectado")
        self.assertEqual(obs.calls, 1)

    def test_connection_requires_same_observed_revision(self):
        obs = FakeObs({"connected": True})
        self.assertEqual(self.backend(obs).apply("conectar_obs", (7, 2)), "stale")
        self.assertEqual(obs.calls, 0)

    def test_safe_actionable_connection_failures(self):
        cases = (
            ("Informe a senha WebSocket do OBS no painel.", "senha_necessaria"),
            ("Não foi possível conectar ao OBS. Abra o OBS e habilite o servidor WebSocket em Ferramentas.", "websocket_indisponivel"),
            ("OBS excedeu o tempo de resposta.", "websocket_indisponivel"),
            ("Falha no protocolo OBS WebSocket 5.", "falha_conexao"),
        )
        for message, expected in cases:
            with self.subTest(message=message):
                self.assertEqual(self.backend(FakeObs(error=message)).apply("conectar_obs", (7, 3)), expected)


if __name__ == "__main__":
    unittest.main()
