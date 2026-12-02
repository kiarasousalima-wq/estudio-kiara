# Continuidade Android e PC 1.5 — 02/12/2026

## Entrega técnica

- Base assinada preservada: KIARA_1_4_ESTAVEL.apk, SHA-256 `0f43fadea4cbbdbfa65e7759cb67f6b01a6b91c5ab947465791c75f6416188f2`.
- Código Android do controle do PC: commit `d70b954f0a0eb34c469dc47460600567c464d85a`. Pareamento KIARA2, identidade TLS vinculada ao certificado, cofre AndroidKeyStore, leitura de estado e duas operações confirmadas manualmente.
- Ensaio de HTTPS com o Handler e NativeControl originais do PC e backend isolado: [11/11 aprovados](https://github.com/kiarasousalima-wq/estudio-kiara/actions/runs/46972763960). Não executou OBS real.
- Versão de atualização: `versionCode 7`, `versionName 1.5-controle-pc`, branch `android/pc-link-integracao`. [Build, contrato e emulador aprovados](https://github.com/kiarasousalima-wq/estudio-kiara/actions/runs/46975324583): 55 verificações instrumentadas, 41/41 verificações de uso e reconexão; mídia sintética somente na CI.
- Candidato privado: `KIARA_1_5_CONTROLE_PC_CANDIDATA.apk`, 8.002.563 bytes, SHA-256 `a85f06a5108c6e1b6918684d65c4da78f6e5df8092380a7ec0927ee4f0533cab`. Montagem reprodutível em `media/assemble_from_stable.py`: 31 mídias originais idênticas ao 1.4, código e manifesto da compilação v7, zipalign, CRC e assinatura V2/V3 com o mesmo certificado `40be774bdcfda4f76fee16a7e8d542e4133fdb46738af3fa3df0014a45ef2804`. Chave, senha e mídia permanecem privadas.

## PC e limites da validação

O titular informou que sua instalação no PC já mostra **Iniciar conexão** e **Gerar código de pareamento**. Essa observação indica presença da interface Mobile; a versão instalada e o contrato em execução ainda não foram conferidos por teste físico. A tag pública `kiara3-v8` não contém esse módulo. O [PR PC em rascunho](https://github.com/kiarasousalima-wq/estudio-kiara/pull/6) prepara publicação futura, sem alterar a instalação do operador. Sua [CI Linux e Windows](https://github.com/kiarasousalima-wq/estudio-kiara/actions/runs/46976203970) passou: 206 testes Linux (6 ignorados) e 27 verificações Windows. Um ZIP candidato V9 foi conferido privadamente; não há motivo para instalá-lo enquanto a instalação atual tiver o módulo compatível.

Não houve instalação do APK 1.5 em aparelho físico nesta fase. A execução no emulador usa fixtures e não prova a reprodução das mídias originais no aparelho do titular, latência de rede local nem comandos observados no OBS Windows. A captura incremental de prêmios narrados não integra este controle; depende de fonte autorizada de eventos por prêmio.

## Próxima fase

Instalar o APK candidato sobre o 1.4 sem apagar dados; no PC, iniciar conexão Mobile e gerar código KIARA2. No celular, abrir **Mais > Conectar ao PC / OBS**, parear e consultar estado. Em ensaio controlado, habilitar controle real no PC, confirmar uma operação de OBS automático ou emergência, observar o resultado no PC e revogar o aparelho. Registrar tela, versão instalada e resultado de cada etapa. Só então promover o APK e o PR PC a lançamento homologado.
