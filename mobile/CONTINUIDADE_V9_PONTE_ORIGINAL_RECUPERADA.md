# V9 — recuperação da ponte original e teste de compatibilidade, 01/12/2026

Continuidade: mobile/CONTINUIDADE_V9_CONEXAO_RESTABELECIDA.md (99533f52506f1b7645e45f47b62e90489a3bec62). Operador confirmou conexão; não repetir diagnóstico nem reinstalar.

## Recuperação de arquivos existentes
Localizado backup original FUTURO.zip > FUTURO/KIT_CONTINUIDADE_ESTUDIO_KIARA_2026-12-01.zip > VERSOES_WEB. Extraídos sem modificação:
- KIARA_WEB_LOCAL_01.zip (18024 bytes, SHA256 89a5c06488ccf33470d6443f95b776823c8c8a6c7fd67f00afb81059cf83c096)
- KIARA_WEB_LOCAL_01_1.zip (19660 bytes, SHA256 91551d116a2e5110b370f73cbdef2df744564b69319bb721dab6818adf6730ba)
CRC e todos os SHA256 internos conferidos. Ambos contêm ABRIR_NO_CELULAR.bat, kiara_web.py e assets. Corrigir referência histórica imprecisa ao nome ABRIR_PONTE_WIFI.bat: nome nos arquivos recuperados é ABRIR_NO_CELULAR.bat. Não afirmar qual variante está instalada no PC. A 01.1 tem 19 testes históricos; não executados novamente. HTTP somente consulta, rede privada confiável, sem criptografia; não ampliar a exposição. Mantém 8788, Kiara principal loopback8790 e serviço operacional separado 18796.

## Teste novo necessário, sem repetir builds
Reaberto desktop V9 entregue, SHA256 0afbeb3dc0225129612787e054c62a60fcc2fc7bc89b3ec8195339d6481f216b. Executado código exato KiaraServer/Store V9 e Gateway 01.1 recuperado, banco temporário vazio, Linux loopback, portas efêmeras, rede de fixture 127.0.0.0/24, sem iniciar poller, OBS ou serviço operacional. 8/8:
1. /api/mobile/state retorna 404, permitindo fallback do cliente.
2. /api/resumo retorna connected true e version 4.2.1.
3. Resumo limitado a oito campos, sem token ou dados administrativos.
4. POST /api/mobile/start bloqueado 405 e GET /api/mobile/status 404.
5. Host incorreto recusado 403.
6. Estado de emergência observado após alteração somente no banco descartável e expiração do cache.
7. Consulta não inicializa controle operacional.
8. /painel na ponte e /live no servidor retornam 200.
Não é teste de renderização visual, Android físico, firewall, Wi-Fi físico ou OBS. 01.1 só fornece resumo; não dizer que fornece resultados detalhados ou histórico. Não altera código, main, release, APK, instalação ou configuração física.

## Decisão de continuidade
Preservar o backup da ponte original recuperada como dependência de consulta da V9. Incluir exatamente a ponte validada no inventário de futuras montagens, sem substituir o serviço em funcionamento nem instalar uma segunda cópia. Não recompilar o APK nem gerar outro pacote operacional só por este registro. Próxima etapa de aceitação: testar comando Retomar automático no OBS principal fora da live, usando 0.13 existente e autorização local explícita. Aguardamos evidência do operador, não inferir aprovação da confirmação de conexão. Arquivo Mestre online sem edição disponível.
