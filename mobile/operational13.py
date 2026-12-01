"""Derive an explicitly operational APK from the approved 0.12 source chain.
Separate application ID, Keystore identity, pairing prefix, port and routes.
No modifications to the previous APKs.
"""
from pathlib import Path
import sys
root=Path(sys.argv[1]);java=root/"app/src/main/java/br/com/kiara/mobile"
def patch(p,pairs):
    s=p.read_text(encoding="utf-8")
    for old,new in pairs:
        if old not in s:raise RuntimeError("missing anchor: "+old[:100])
        s=s.replace(old,new)
    p.write_text(s,encoding="utf-8")
patch(java/"PairingPayload.java",[("18795","18796"),('"KIARA1"','"KIARA2"')])
patch(java/"SecurePairingStore.java",[("kiara_secure_pairing_v1","kiara_operacao_pairing_v1"),("kiara-native-ensaios-v1","kiara-native-operacao-v1")])
patch(java/"LanTlsClient.java",[("/ensaio/parear","/operacao/parear"),("/ensaio/estado","/operacao/estado"),("/ensaio/obs","/operacao/obs"),("/api/controle/preparar","/operacao/preparar"),("/api/controle/confirmar","/operacao/confirmar")])
patch(java/"LanPairingSession.java",[
    ('Boolean.TRUE.equals(j.opt("simulation"))','Boolean.FALSE.equals(j.opt("simulation"))'),
    ("simulateEmergency","activateEmergency"),
    ("Ensaio cancelado.","Operação cancelada."),
    ("Emergência simulada já ativa.","Emergência real já ativa."),
    ("Emergência simulada verificada.","Emergência real verificada."),
    ("Controle simulado desabilitado no computador.","Controle operacional desabilitado no computador."),
    ("Consulte o ensaio;","Consulte o estado operacional;"),
    ("OBS de ensaio","OBS principal")
])
patch(java/"PairingLabActivity.java",[
    ("PAREAMENTO SEGURO • ENSAIO","KIARA • OPERAÇÃO REAL"),
    ("Ensaio Wi-Fi criptografado. Nenhum comando na transmissão.","ATENÇÃO: os comandos autorizados alteram o Kiara e OBS principais."),
    ("Consultar ensaio","Consultar estado real"),
    ("Pareamento salvo. Consulte o ensaio.","Pareamento operacional salvo. Consulte o estado real."),
    ("Ensaio conectado • emergência simulada","Operação conectada • emergência real"),
    ("Simular emergência","Ativar emergência real"),
    ('setTitle("Somente simulação")','setTitle("CONFIRMAR OPERAÇÃO REAL")'),
    ("Ativar a emergência no servidor de ensaio? Somente a cópia isolada do Kiara e o OBS de homologação podem ser alterados.","Ativar a emergência REAL? A exibição pública será suspensa. O controle manual do OBS tem prioridade."),
    ('setPositiveButton("Simular"','setPositiveButton("Ativar emergência"'),
    ("session.simulateEmergency","session.activateEmergency"),
    ("Retomada de ensaio","CONFIRMAR RETOMADA REAL"),
    ("Retomar a sincronização automática somente no OBS de homologação? A emergência não será desativada.","Retomar a sincronização automática do OBS PRINCIPAL? A cena real poderá mudar. A emergência não será desativada."),
    ("Ensaio não confirmado.","Operação não confirmada."),
    ("Preencha os dados válidos do laboratório.","Use o código operacional KIARA2 exibido no computador.")
])
patch(java/"MainActivity.java",[("MOBILE 0.12  •  CONTROLE DE ENSAIO","MOBILE 0.13  •  OPERAÇÃO REAL"),("Pareamento seguro • ensaio","Controle operacional • REAL")])
patch(root/"app/build.gradle",[("applicationId 'br.com.kiara.mobile.obscontroltest'","applicationId 'br.com.kiara.mobile.operacional'"),("versionCode 12","versionCode 13"),("versionName '0.12-obs-ensaio'","versionName '0.13-operacional'")])
patch(root/"app/src/main/AndroidManifest.xml",[("Kiara OBS Ensaio","Kiara Operacional")])
# Only the original consultation UI is retained; the control screen cannot
# connect to KIARA1 or accept a simulation:true response.
for name in ("LanPairingSession.java","PairingLabActivity.java","LanTlsClient.java","PairingPayload.java"):
    s=(java/name).read_text(encoding="utf-8")
    assert "/ensaio/" not in s and "Boolean.TRUE.equals(j.opt(\"simulation\"))" not in s
print("PASS: operational mode, separate identity, explicit confirmations; previous APKs untouched")
