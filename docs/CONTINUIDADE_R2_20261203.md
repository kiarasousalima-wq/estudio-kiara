# Estúdio Kiara — checkpoint técnico R2
Data: 2026-12-03. Escopo: inicialização independente, conexão local OBS e continuidade PC/Android.

## Base de código
- PC R2: `4feabd8b6e47307091160ab09dd5cfa02d133619`, ramo `recuperacao/obs-automatico-r2-20261203`.
- Ensaios de abertura/reconexão: `17d5a6b47b1fd14af80b40097d678b29438d2d54`, ramo `auditoria/r2-obs-abertura-reconexao`.
- Android PC link: `6b412818ff0ca77c758271acc4b9648fd934287b`, ramo `android/pc-link-integracao`.
- A versão V13 com migração obrigatória foi reprovada; não reintroduzir esse fluxo.

## Evidências
- [Windows BAT real + autenticação OBS](https://github.com/kiarasousalima-wq/estudio-kiara/actions/runs/47144453297): success.
- [OBS inicialmente fechado + interrupção e reconexão](https://github.com/kiarasousalima-wq/estudio-kiara/actions/runs/47147324838): success.
- OBS 30.0.2 portátil oficial em ambiente Windows isolado. A reabertura do OBS após interrupção foi comandada pelo ensaio; a autenticação posterior foi automática.
- O ensaio 47146994653 falhou no mecanismo de fechamento gracioso da janela hospedada. O script de teste foi corrigido; o código distribuído permaneceu idêntico.
- O teste automatizado não substitui a homologação no equipamento real.

## Distribuição
- Pacote final: ESTUDIO_KIARA_R2_OBS_AUTOMATICO.zip.
- SHA-256: `87b68b8bebfb490d43641fd9e8e7d032c5655daf1f35216ed857d6a1c3a124fb`.
- 20.956.955 bytes; CRC e 395 entradas do manifesto conferidos.
- Runtime independente Windows x64, inicializador único `ABRIR_KIARA_R2.bat`, sem migração obrigatória ou manual.
- O artefato CI 15745692717 contém o runtime anterior à inclusão das mídias. Não é o ZIP final. O ZIP final permanece em armazenamento privado.
- Não publicar arquivos privados, dados, credenciais, certificados de pareamento ou chaves de assinatura no repositório público.

## Contratos
- Painel/saída local: HTTP loopback 8815.
- OBS WebSocket: porta configurada no OBS local, padrão 4455.
- Mobile operacional: HTTPS LAN 18796, contrato APK 1.7 preservado.
- Publicação inicialmente desativada e pausa de segurança ativa em banco novo. Não iniciar transmissão/gravação automaticamente.

## Critérios restantes
1. Homologação física R2 com OBS instalado e APK existente: inicialização, autenticação, fonte, áudio, pareamento, emergência, retomada. Não confundir teste isolado com aprovação física.
2. Reconciliação dos recursos de voz já existentes, sem reimplementar os aprovados nem bloquear a inicialização.
3. Histórico privado: preservar arquivos anteriores, sem exigir migração.
4. Estabilidade em operação prolongada e fontes autorizadas: validar disponibilidade, falhas e recuperação sem prometer resultados não verificados.

## Política de continuidade
Manter commits identificáveis, evidências de teste e pacote correspondente. Não declarar versão pronta por alteração de nome/porta, nem criar outra distribuição sem necessidade comprovada. Testar primeiro o código candidato, registrar limites e preservar a instalação anterior. Nenhuma alteração em main, APK publicado ou produção nesta documentação.
