# Continuidade Android e PC 1.5 — 02/12/2026

## Entrega técnica

- Base assinada preservada: KIARA_1_4_ESTAVEL.apk, SHA-256 `0f43fadea4cbbdbfa65e7759cb67f6b01a6b91c5ab947465791c75f6416188f2`.
- Código Android do controle do PC: commit `d70b954f0a0eb34c469dc47460600567c464d85a`. Pareamento KIARA2, identidade TLS vinculada ao certificado, cofre AndroidKeyStore, leitura de estado e duas operações confirmadas manualmente.
- Ensaio de HTTPS com o Handler e NativeControl originais do PC e backend isolado: [11/11 aprovados](https://github.com/kiarasousalima-wq/estudio-kiara/actions/runs/46972763960). Não executou OBS real.
- Versão de atualização: `versionCode 7`, `versionName 1.5-controle-pc`, branch `android/pc-link-integracao`. [Build, contrato e emulador aprovados](https://github.com/kiarasousalima-wq/estudio-kiara/actions/runs/46975324583): 55 verificações instrumentadas, 41/41 verificações de uso e reconexão; mídia sintética somente na CI.
- Candidato privado: `KIARA_1_5_CONTROLE_PC_CANDIDATA.apk`, 8.002.563 bytes, SHA-256 `a85f06a5108c6e1b6918684d65c4da78f6e5df8092380a7ec0927ee4f0533cab`. Montagem reprodutível em `media/assemble_from_stable.py`: 31 mídias originais idênticas ao 1.4, código e manifesto da compilação v7, zipalign, CRC e assinatura V2/V3 com o mesmo certificado `40be774bdcfda4f76fee16a7e8d542e4133fdb46738af3fa3df0014a45ef2804`. Chave, senha e mídia permanecem privadas.

## PC e limites da validação

O titular informou que sua instalação no PC já mostra **Iniciar conexão** e **Gerar código de pareamento**. Essa observação indica presença da interface Mobile; a versão instalada e o contrato em execução ainda não foram conferidos por teste físico. A tag pública `kiara3-v8` não contém esse módulo. O [PR PC em rascunho](https://github.com/kiarasousalima-wq/estudio-kiara/pull/6) prepara publicação futura, sem alterar a instalação do operador. Sua [CI Linux e Windows](https://github.com/kiarasousalima-wq/estudio-kiara/actions/runs/46976203970) passou: 206 testes Linux (6 ignorados) e 27 verificações Windows. Um ZIP candidato V9 foi conferido privadamente; não há motivo para instalá-lo enquanto a instalação atual tiver o módulo compatível.

Em 03/12, o titular informou ter saído da versão 1.3 e usado `KIARA_1_5.zip`. O único APK dentro desse ZIP tem SHA-256 `a85f06a5108c6e1b6918684d65c4da78f6e5df8092380a7ec0927ee4f0533cab`, idêntico ao candidato assinado. Ao tocar em **Consultar estado real**, relatou **PC autenticado** com estado do OBS. Isso é evidência informada de pareamento e leitura HTTPS no equipamento, mas os bytes instalados e um comando efetivo no OBS ainda não foram observados diretamente. Parear não executa comando nem troca cena. A captura incremental de prêmios narrados não integra este controle; depende de fonte autorizada de eventos por prêmio.

O ensaio adicional da navegação no emulador foi inconclusivo por instabilidade do UIAutomator antes da verificação; o teste experimental foi retirado do fluxo principal. Permanece válida a CI integral anterior 46975324583, mas ela não exercitou o painel de pareamento visível. Não converter a falha de automação em afirmação sobre o aparelho real.

## Próxima fase

**Bloqueio físico observado em 03/12:** captura do painel local mostra **Conexão ativa • controle REAL habilitado** e **Pausa de emergência ativa** no Kiara, mas **OBS indisponível: excedeu o tempo de resposta** e **Conecte para listar cenas**. O titular informa que o OBS Studio `obs64.exe` existe, porém não abre ou fecha logo pelo atalho do Windows. As pastas padrão de logs/crashes estavam vazias no exame informado. A interface do celular autenticou o PC; a pausa interna não comprova alteração de cena ou transmissão no OBS. O launcher V9 inicia o servidor Kiara e não inicia o OBS automaticamente; uma instalação limpa do Kiara não é teste adequado desse bloqueio.

Próxima fase: diagnosticar a abertura do **OBS Studio** no Windows (modo seguro apenas como diagnóstico; ele desativa WebSocket e plugins), localizar eventual log ou erro de execução e recuperar a abertura normal. Com OBS aberto, habilitar WebSocket 5 na porta configurada e usar a senha local no painel; confirmar **OBS conectado** e cenas listadas antes de testar uma ação no APK fora da live. Observar antes/depois e revogar o aparelho. Não solicitar código KIARA2 nem senhas. Só promover o APK e o PR PC após esse resultado.
