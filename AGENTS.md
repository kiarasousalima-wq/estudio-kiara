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

## Evoluir a base existente — orientação expressa do proprietário

- A base de continuidade atual é a 4.2.0 publicada (sequência7), evolução da 4.1.1. Trabalhar sobre o código existente e seus dados; não reiniciar o projeto nem substituir a base por um protótipo de outra implementação a cada atualização.
- Preservar as funções, telas e configurações que já funcionam. Mudar somente o necessário para corrigir um defeito comprovado, integrar uma funcionalidade pendente ou melhorar estabilidade/desempenho dentro do pedido do usuário.
- Antes de editar, comparar a versão publicada com o código disponível e registrar os arquivos e comportamentos que a tarefa realmente precisa alterar. Depois, conferir o diff e explicar as mudanças concretas.
- Um novo visual solicitado deve usar o núcleo existente de resultados, captura, palpites, agenda e persistência. Os modelos A e C devem ser opções de apresentação do mesmo programa; não criar núcleos independentes nem refazer recursos funcionais para implementá-los.
- Alterar schema apenas com migração que preserve os registros. Não apagar banco, configurações, mídias ou modelos para fazer uma versão nova funcionar.
- Executar verificações das funções afetadas e de continuidade: sete prêmios, conferência, modos de tela, temporização, alternâncias, palpites/BINGO, captura, áudio e atualização, conforme o alcance da mudança. Não encobrir falhas novas com mudanças de aparência.
- Uma atualização corretiva pode conter apenas correções e estabilidade. A busca por novidades não autoriza reconstruções nem mudanças arbitrárias no que o usuário já utiliza.
- Pasta separada de atualização serve para instalação reversível e preservação da versão anterior; não representa um novo projeto nem autoriza reescrever a aplicação.

## Ponto de continuidade 4.2.0

Consultar ESTUDIO_KIARA_3/CONTINUIDADE_4_2_0.md, RELATORIO_VALIDACAO_4_2_0.md e docs/superpowers/plans/2026-11-28-central-integrada.md antes da próxima mudança. Painel por tarefas, OBS, laboratório, parser contextual, visual/áudio e instalador estão integrados. Preservar a arquitetura e corrigir apenas as pendências demonstradas. Release kiara3-v7 e CI 46217711581 aprovados; homologação de canais reais/OBS do operador e editor livre completo continuam pendentes. Arquivos privados e modelo de voz ficam fora do pacote público.
