# Continuidade oficial do Mobile — 2026-12-01

## Marco validado
- Operador respondeu "SIM" à pergunta imediatamente anterior: o comando Retomar automático no APK 0.12, com R3, seleciona KIARA-TESTE-AUTO sem clique no computador. Aceitação física declarada pelo operador; não é telemetria capturada.
- R3: commit 3dc7a176b1ede562a536f8a7b53a2ec4908929fc, execução 46622336631, job 142555028512, sucesso; 5 cenários de recuperação.
- APK permanece SHA256 434fa3feadaed806b776bd0c9fcbea14ec90488f4da455c3720d2ef1736e284b.
- Pacote R3 SHA256 9acdac6eface1f9c311f6b220466b483deb25d4f7a4a29f24ef66808860f67c2.
- Não repetir homologação da mudança de cena nem reinstalar APK 0.6. Não inferir aprovação física de todos os demais comandos.
- Main consultado: 9cc2940e4b48429b06a94dacdff42a93aff330f8 (4.2.1). Nenhuma mudança na main, no PC ou no OBS instalado.

## Auditoria do ponto de integração
Fontes: ESTUDIO_KIARA_3/kiara3/server.py, obs.py, mobile/patch054411_fixture.py, mobile/test054410_obs_coordinator.py, mobile/test054412_combined_session.py.
- Servidor oficial usa loopback e porta padrão 8790, token administrativo gerado por processo; rotas de escrita exigem X-Kiara-Token. Nunca expor token, painel ou porta 8790 à LAN.
- A rotina oficial _sync_scenes consulta obs_manual_scene sem o coordenador de revisões usado no laboratório. O caminho manual chama obs.scene antes de assumir propriedade; o automático pode intercalar-se. O patch de fixture não inicializa coordenador na classe oficial e não pode ser instalado diretamente.
- /api/obs/auto retorna aceitação, não confirmação de cena. O aplicativo necessita leitura posterior coerente de estado e OBS, como já homologado.
- O mapa de cenas existente e a fonte /live devem ser preservados. Não transportar cenas vazias ou substituir o visual aprovado.
- Preparar candidato em branch isolada com coordenador nativo, contrato de revisão e TLS LAN de escopo mínimo. Reutilizar o protocolo, DPAPI, credencial, gates, tickets de uso único e readback validados; não importar classes de teste como implementação final.
- Critérios de aceitação: conflitos entre painel local e controle remoto, configuração/desconexão OBS, revisões, resposta incerta, autenticação, revogação, preservação da configuração e banco. Testar cópia descartável; não abrir transmissões nem alterar cenas de produção.
- Antes de ativar no PC: identificar instalação real, versão/hash, mapa de cenas, backup e rollback. Não assumir que main equivale à instalação física. Exigir janela fora da live, autorização explícita de ativação e controle local por padrão desabilitado.
- Não publicar em main, não distribuir atualização ou conectar a transmissão principal sem evidência da nova fase.

## Próxima ação válida
Implementar o coordenador no candidato da fonte oficial (não outro aplicativo), com testes de integração de concorrência e regressão do painel. A homologação R3 permanece concluída; integração oficial ainda não implementada.
Arquivo Mestre online sem conector de edição nesta sessão. Este registro versionado é complemento.
