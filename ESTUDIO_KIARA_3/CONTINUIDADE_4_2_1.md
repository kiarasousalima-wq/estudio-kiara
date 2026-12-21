# Continuidade4.2.1 — qualidade sobre a base 4.2.0
Base privada de trabalho:/workspace/KIARA_4_1_0. Preservar essa base; nome da pasta não indica versão.
Antes da fase:GitHubV7(4.2.0),mainb7c0a67308d61b45f2e04a8604be672972421e2a; código comparado com manifesto e histórico.
Plano:docs/superpowers/plans/2026-11-29-qualidade-continuidade.md.
Relatório:RELATORIO_QUALIDADE_4_2_1.md.
Mudanças limitadas aos defeitos reproduzidos:BINGO/parser/contagem/OBS/áudio/backup/instalação/atualização.
Testes locais finais:179(1skipWindows),10cenáriosNode,navegador real para espera/emergência/retomada/nove áreas.
Não reconstruir componentes existentes. Próximos avanços devem adaptar editor/layout,recovery eobs_bridge já encontrados; limites e caminhos no relatório.
Publicação prevista:sequência8,4.2.1; registrar confirmaçãoCI e teste remoto antes de anunciar disponibilidade.

## Integração do PR #6 em 21/12/2026

A candidata de conexão móvel ao OBS de `51a05b1` mantém a sequência 11. Incorpora a manutenção de `34a96c3` com o catálogo e os pacotes públicos intactos na sequência 10. O verificador de publicação continua exigindo correspondência exata entre código e pacote, por isso a candidata permanece fora de publicação.

Passaram 225 testes Python (cinco ignorados), 15 cenários Node e os ensaios locais de atualização da V8 e da V9 para a V10. O pacote V10 também passou pela conferência na sua base de publicação. A homologação física do OBS e do Windows segue separada.
