# Incidente de conexão V9 — auditoria de 01/12/2026

Operador informou "nem ta conevtando mais". Aceitação física V9 pendente. Nenhum relatório RELATORIO_CONEXAO_KIARA.json encontrado na sessão ou biblioteca. Não afirmar causa física.

## Lacuna comprovada
- V9 entregue (SHA256 1363332d0b976fc3ff047e64ef3f39050a70968ceecfcc689a299a6a74ec164b) reaberta. ZIP do desktop contém mobile_lan, mobile_identity, mobile_admin, mobile_control, cartão local; não contém ponte de consulta 8788 ou seu inicializador.
- mobile/fullquery08.py mantém GET /api/mobile/state com fallback /api/resumo em HTTP 404. mobile/operational13.py altera apenas o transporte de pareamento e comandos, não migra a consulta principal para TLS operacional.
- 8790 continua loopback, 18796 é a nova porta de comandos, 8788 permanece dependência da consulta anterior. Não abrir 8790, não ampliar escopo do listener operacional sem validação.
- Registro histórico confirma ponte 8788 em funcionamento com APK 0.6. Nome histórico do iniciador ABRIR_PONTE_WIFI.bat, pasta KIARA_PONTE_WIFI; existência/versão no PC atual não verificada. Usar somente a ponte previamente aprovada, se ainda disponível; não reinstalar.
- A montagem anterior verificou controle operacional, não a tela principal de consulta com todos os serviços reais. Não confundir ausência do gateway no pacote com prova de que está parado no PC.
- Próximo passo: manter servidor local aberto, iniciar ponte de consulta existente na rede privada (fora de live para teste) e verificar consulta no celular; se a conexão continuar falhando, coletar relatório do verificador já entregue. Distinguir consulta 8788, pareamento/controle 18796 e conexão OBS. Não repetir builds sem evidência.
- Nenhuma mudança de código, APK, release, main ou instalação física. Arquivo Mestre online indisponível para edição; registro complementar.
