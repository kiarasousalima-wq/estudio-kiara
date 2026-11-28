# Orientações de continuidade do projeto

Estas orientações registram as solicitações do proprietário para o trabalho neste repositório. Instruções mais recentes do usuário prevalecem.

## Antes de cada fase

1. Ler estas orientações, o relatório de funcionalidades, o registro de continuidade e a versão anunciada em publicacao3/LATEST3.json.
2. Inventariar o código, testes, relatórios, mídias e pacotes anteriores disponíveis para a tarefa. Não presumir acesso a arquivos ausentes nem a todas as conversas do usuário.
3. Comparar os requisitos com a implementação e com o retorno do usuário. Registrar o que existe, o que está parcial, o que falta e o que ainda não foi validado. Presença no código não equivale a homologação no Windows/OBS.
4. Verificar as ferramentas e plugins disponíveis; usar os pertinentes que tragam benefício concreto. Preferir o plugin GitHub para operações suportadas no repositório. Não declarar uma conexão ou instalação sem evidência.
5. Reaproveitar componentes já existentes quando adequados. Preservar dados, configurações e mídias pessoais.

## Implementação e entrega

- Reproduzir os problemas relatados e testar as regras afetadas, inclusive horários e alternâncias, antes de afirmar que foram corrigidos.
- Atualizar o registro de continuidade com mudanças, verificações, limitações e próximos passos.
- Publicar versões pelo canal GitHub existente, com pacote, manifesto e SHA-256 correspondentes. Confirmar a publicação e testar o atualizador antes de anunciar disponibilidade.
- Nunca apresentar ensaio com dados controlados como sorteio real ou teste com OBS no Windows.
- O repositório público distribui arquivos do programa. Banco, palpites privados, credenciais e mídias privadas ficam fora do pacote público.

## Conexão com o ChatGPT

O plugin GitHub permite consultar e alterar este repositório durante sessões autorizadas. O programa consulta o canal de versões pelo atualizador. Essa ligação não é acesso remoto ao Windows, não executa o ChatGPT continuamente e não gera versões novas sem trabalho de desenvolvimento e validação.

## Prioridades permanentes para novas versões

Priorizar funcionalidades ainda ausentes e reduzir preenchimento manual. Uma versão deve trazer melhorias verificáveis; documentar a diferença em relação à anterior. Na 4.1.0 foram integrados sete prêmios por posição, PDF/BINGO, captura contínua voz/OCR e encerramento audiovisual; consultar ESTUDIO_KIARA_3/CONTINUIDADE_4_1_0.md e RELATORIO_VALIDACAO_4_1_0.md antes de continuar. Captura e testes sintéticos não equivalem à homologação de live real no Windows/OBS.
