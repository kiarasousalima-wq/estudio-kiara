"""Classificador de evidências pós-comando. Ensaio offline, sem I/O ou mutações.
Contrato observado na tag kiara3-v8; não autoriza nem executa comandos.
"""
from collections.abc import Mapping


def _valid(s):
    return isinstance(s, Mapping) and s.get('version') == '4.2.1'


def _emergency(s):
    if not _valid(s) or s.get('hold') is not True:
        return False
    p, air = s.get('presentation'), s.get('on_air')
    return (isinstance(p, Mapping) and p.get('phase') == 'emergencia'
            and p.get('events') == [] and 'next' in p and p['next'] is None
            and isinstance(air, Mapping) and air.get('events') == []
            and 'game' in air and air['game'] is None
            and s.get('historical_results') == [])


def avaliar_emergencia(antes, depois, *, resposta_ok=False, amostra_nova=False):
    """Valida estado da apresentação, não a saída do OBS nem autoria da ação."""
    if resposta_ok is not True or amostra_nova is not True:
        return 'incerto'
    if not _emergency(depois) or not _valid(antes) or type(antes.get('hold')) is not bool:
        return 'incerto'
    return 'ja_estava_ativo' if antes['hold'] else 'estado_emergencia_observado'


def _auto(s):
    if not _valid(s) or 'obs_manual_scene' not in s or s['obs_manual_scene'] is not None:
        return None
    sync = s.get('obs_sync')
    if not isinstance(sync, Mapping) or sync.get('status') != 'ok':
        return None
    phase, scene = sync.get('phase'), sync.get('scene')
    if phase not in ('espera', 'resultados', 'emergencia', 'encerrada') or not isinstance(scene, str) or not scene.strip():
        return None
    return phase, scene


def avaliar_obs_auto(estado_a, obs, estado_b, *, resposta_ok=False, amostras_novas=False):
    """Compara /api/state, /api/obs e /api/state nessa ordem.
    A obtenção fresca e ordenada é responsabilidade do futuro coletor.
    Não comprova atomicidade, autoria, continuidade nem transmissão ativa.
    """
    if resposta_ok is not True or amostras_novas is not True:
        return 'incerto'
    a, b = _auto(estado_a), _auto(estado_b)
    if a is None or a != b or not isinstance(obs, Mapping):
        return 'incerto'
    if obs.get('connected') is not True or obs.get('scene') != a[1]:
        return 'incerto'
    return 'sincronizacao_observada'
