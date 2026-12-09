# Continuidade4.2.1 — qualidade sobre a base 4.2.0
Base privada de trabalho:/workspace/KIARA_4_1_0. Preservar essa base; nome da pasta não indica versão.
Antes da fase:GitHubV7(4.2.0),mainb7c0a67308d61b45f2e04a8604be672972421e2a; código comparado com manifesto e histórico.
Plano:docs/superpowers/plans/2026-11-29-qualidade-continuidade.md.
Relatório:RELATORIO_QUALIDADE_4_2_1.md.
Mudanças limitadas aos defeitos reproduzidos:BINGO/parser/contagem/OBS/áudio/backup/instalação/atualização.
Testes locais finais:179(1skipWindows),10cenáriosNode,navegador real para espera/emergência/retomada/nove áreas.
Não reconstruir componentes existentes. Próximos avanços devem adaptar editor/layout,recovery eobs_bridge já encontrados; limites e caminhos no relatório.
Publicação prevista:sequência8,4.2.1; registrar confirmaçãoCI e teste remoto antes de anunciar disponibilidade.

## Continuidade de 9 de dezembro de 2026

A sequência 10 da 4.2.1 está publicada em `kiara3-v10`, commit `34a96c3`. A restauração isolada parte desse commit e integra ao módulo de backup o padrão de abrir a origem em modo de leitura, validar a cópia e inicializar a saída em emergência. O comando `python -m kiara3.backup` restaura em um perfil novo sem sobrescrever o banco existente. O manual descreve como abrir esse perfil em outra porta para revisão.

Passaram 12 testes focais de backup e diagnóstico, incluindo quatro novos testes da restauração. Na suíte geral passaram 196 testes Python e 10 cenários da saída, com dois testes condicionais pulados (voz com amostra e modelo locais, atalhos nativos Windows). Em um ZIP interno extraído, o supervisor abriu o perfil restaurado com o histórico recuperado, a publicação desligada e a saída em emergência.

O assistente de restauração no painel permanece pendente. A verificação nesta etapa foi em Linux. A publicação da sequência 10 e seu ZIP de distribuição correspondem à revisão anterior à restauração.
