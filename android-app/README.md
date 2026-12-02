# Kiara Android

Aplicativo independente para consultar resultados publicados por HTTPS. A prévia,
o histórico e a agenda funcionam sem o PC. A aba **Mais > Controle do PC** é
opcional e só opera quando o computador possui o serviço Mobile operacional
compatível da linha 4.2.1, iniciado pelo operador na rede Wi-Fi local.

Para parear: no painel do PC, inicie a conexão Mobile e gere o código privado
KIARA2. No Android, abra **Mais > Conectar ao PC / OBS**, cole o código e toque
em **Parear**. Depois consulte o estado real. Para usar os comandos, habilite
o controle real no PC e confirme cada operação no celular. Emergência pode
interromper a apresentação; a retomada da emergência é feita no PC. O
aplicativo não inicia a transmissão do OBS. A senha do OBS não é usada como
código de pareamento. A versão pública 4.2.1 (tag kiara3-v8) não contém esse
serviço; é preciso uma instalação do PC que inclua o módulo Mobile operacional.

O código Android compila com SDK 35, Gradle 8.9, AGP 8.7.3 e Java 17.
O CI usa somente mídia sintética. Um APK instalável para distribuição privada
deve ser montado com `media/assemble_from_stable.py`, usando como base o APK
1.4 original, relatório de assinatura e chave de distribuição guardados fora
do Git. O script preserva os 31 arquivos privados e assina com a mesma chave.
O teste TLS Android-PC é isolado; uso no PC Windows/OBS real exige homologação
separada pelo operador.
