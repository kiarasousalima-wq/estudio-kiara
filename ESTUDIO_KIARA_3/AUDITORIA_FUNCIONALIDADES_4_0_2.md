# Comparação de funcionalidades — revisão 4.0.2

28/11/2026. Escopo: comparação dos dois anexos com a base 4.0.1/4.0.2. Esta matriz distingue presença no código de homologação real. Não certifica os 17 pacotes históricos nem qualidade artística. Os requisitos mais recentes do usuário prevalecem sobre os anexos.

| Nº | Requisito do anexo | Situação nesta base | Evidência / limite |
|---|---|---|---|
| 01 | Um único programa centralizado. | Parcial / integração pendente | Base contém componentes relacionados; falta completar interface, dados/fontes, qualidade ou validar no Windows/OBS. Não homologado |
| 02 | Interface completamente em português. | Presente no código; ensaio local | core.py, storage.py, server.py, static/, calendar.py, stats.py, updater.py, supervisor; testes locais, sem homologação Windows/OBS |
| 03 | Instalação e inicialização simplificadas no Windows. | Parcial / integração pendente | Base contém componentes relacionados; falta completar interface, dados/fontes, qualidade ou validar no Windows/OBS. Não homologado |
| 04 | Painel administrativo moderno e intuitivo. | Presente no código; ensaio local | core.py, storage.py, server.py, static/, calendar.py, stats.py, updater.py, supervisor; testes locais, sem homologação Windows/OBS |
| 05 | Controle das funcionalidades em uma única interface. | Presente no código; ensaio local | core.py, storage.py, server.py, static/, calendar.py, stats.py, updater.py, supervisor; testes locais, sem homologação Windows/OBS |
| 06 | Prévia da transmissão antes de exibi-la ao público. | Presente no código; ensaio local | core.py, storage.py, server.py, static/, calendar.py, stats.py, updater.py, supervisor; testes locais, sem homologação Windows/OBS |
| 07 | Editor visual interativo. | Pendente nesta base | Não há recurso integrado correspondente nesta instalação; comparar componentes de pacotes anteriores antes de desenvolver |
| 08 | Configuração dos tamanhos, posições e elementos das telas. | Pendente nesta base | Não há recurso integrado correspondente nesta instalação; comparar componentes de pacotes anteriores antes de desenvolver |
| 09 | Controle manual, automático e supervisionado. | Parcial / integração pendente | Base contém componentes relacionados; falta completar interface, dados/fontes, qualidade ou validar no Windows/OBS. Não homologado |
| 10 | Banco de dados centralizado. | Presente no código; ensaio local | core.py, storage.py, server.py, static/, calendar.py, stats.py, updater.py, supervisor; testes locais, sem homologação Windows/OBS |
| 11 | Exibição dos resultados do Rio. | Presente no código; ensaio local | core.py, storage.py, server.py, static/, calendar.py, stats.py, updater.py, supervisor; testes locais, sem homologação Windows/OBS |
| 12 | Exibição dos resultados da Look. | Presente no código; ensaio local | core.py, storage.py, server.py, static/, calendar.py, stats.py, updater.py, supervisor; testes locais, sem homologação Windows/OBS |
| 13 | Exibição dos resultados da Federal. | Presente no código; ensaio local | core.py, storage.py, server.py, static/, calendar.py, stats.py, updater.py, supervisor; testes locais, sem homologação Windows/OBS |
| 14 | Sete prêmios do Rio. | Parcial | 7 posições visíveis e entrada provisória; fontes atuais conferem automaticamente apenas 5 prêmios |
| 15 | Sete prêmios da Look. | Parcial | 7 posições visíveis e entrada provisória; fontes atuais conferem automaticamente apenas 5 prêmios |
| 16 | Cinco prêmios da Federal. | Parcial | 5 posições Federal; fonte Caixa mantém 6 dígitos; segunda confirmação automática pendente |
| 17 | Preenchimento inteligente de milhar, grupo e nome do animal. | Presente no código; ensaio local | core.py, storage.py, server.py, static/, calendar.py, stats.py, updater.py, supervisor; testes locais, sem homologação Windows/OBS |
| 18 | Recebimento progressivo dos resultados, prêmio por prêmio. | Presente no código; ensaio local | core.py, storage.py, server.py, static/, calendar.py, stats.py, updater.py, supervisor; testes locais, sem homologação Windows/OBS |
| 19 | Exibição da data e do horário de cada resultado. | Presente no código; ensaio local | core.py, storage.py, server.py, static/, calendar.py, stats.py, updater.py, supervisor; testes locais, sem homologação Windows/OBS |
| 20 | Identificação do último resultado da Federal nos dias sem extração. | Parcial / integração pendente | Base contém componentes relacionados; falta completar interface, dados/fontes, qualidade ou validar no Windows/OBS. Não homologado |
| 21 | Histórico completo dos resultados. | Presente no código; ensaio local | core.py, storage.py, server.py, static/, calendar.py, stats.py, updater.py, supervisor; testes locais, sem homologação Windows/OBS |
| 22 | Correção de informações incorretas. | Presente no código; ensaio local | core.py, storage.py, server.py, static/, calendar.py, stats.py, updater.py, supervisor; testes locais, sem homologação Windows/OBS |
| 23 | Identificação de resultados provisórios e confirmados. | Presente no código; ensaio local | core.py, storage.py, server.py, static/, calendar.py, stats.py, updater.py, supervisor; testes locais, sem homologação Windows/OBS |
| 24 | Prevenção de informações duplicadas ou desatualizadas. | Presente no código; ensaio local | core.py, storage.py, server.py, static/, calendar.py, stats.py, updater.py, supervisor; testes locais, sem homologação Windows/OBS |
| 25 | Monitoramento das fontes de informação autorizadas. | Presente no código; ensaio local | core.py, storage.py, server.py, static/, calendar.py, stats.py, updater.py, supervisor; testes locais, sem homologação Windows/OBS |
| 26 | Consulta periódica independente do navegador. | Presente no código; ensaio local | core.py, storage.py, server.py, static/, calendar.py, stats.py, updater.py, supervisor; testes locais, sem homologação Windows/OBS |
| 27 | Reconhecimento visual dos números por OCR. | Pendente nesta base | Não há recurso integrado correspondente nesta instalação; comparar componentes de pacotes anteriores antes de desenvolver |
| 28 | Reconhecimento dos números anunciados por voz. | Pendente nesta base | Não há recurso integrado correspondente nesta instalação; comparar componentes de pacotes anteriores antes de desenvolver |
| 29 | Captura contínua de áudio de fontes autorizadas. | Pendente nesta base | Não há recurso integrado correspondente nesta instalação; comparar componentes de pacotes anteriores antes de desenvolver |
| 30 | Captura e reconhecimento visual de fontes autorizadas. | Pendente nesta base | Não há recurso integrado correspondente nesta instalação; comparar componentes de pacotes anteriores antes de desenvolver |
| 31 | Conferência das informações entre diferentes fontes. | Presente no código; ensaio local | core.py, storage.py, server.py, static/, calendar.py, stats.py, updater.py, supervisor; testes locais, sem homologação Windows/OBS |
| 32 | Identificação de divergências. | Presente no código; ensaio local | core.py, storage.py, server.py, static/, calendar.py, stats.py, updater.py, supervisor; testes locais, sem homologação Windows/OBS |
| 33 | Correção automática mediante confirmação. | Presente no código; ensaio local | core.py, storage.py, server.py, static/, calendar.py, stats.py, updater.py, supervisor; testes locais, sem homologação Windows/OBS |
| 34 | Validação da data, loteria, horário e posição do prêmio. | Presente no código; ensaio local | core.py, storage.py, server.py, static/, calendar.py, stats.py, updater.py, supervisor; testes locais, sem homologação Windows/OBS |
| 35 | Cadastro e gerenciamento dos links das fontes. | Pendente nesta base | Fontes estão em config.json; não há gerenciador completo de links na central |
| 36 | Monitoramento da disponibilidade das fontes. | Presente no código; ensaio local | core.py, storage.py, server.py, static/, calendar.py, stats.py, updater.py, supervisor; testes locais, sem homologação Windows/OBS |
| 37 | Calendário automático. | Presente no código; ensaio local | core.py, storage.py, server.py, static/, calendar.py, stats.py, updater.py, supervisor; testes locais, sem homologação Windows/OBS |
| 38 | Relógio em tempo real. | Presente no código; ensaio local | core.py, storage.py, server.py, static/, calendar.py, stats.py, updater.py, supervisor; testes locais, sem homologação Windows/OBS |
| 39 | Identificação do dia da semana. | Presente no código; ensaio local | core.py, storage.py, server.py, static/, calendar.py, stats.py, updater.py, supervisor; testes locais, sem homologação Windows/OBS |
| 40 | Agenda das extrações. | Presente no código; ensaio local | core.py, storage.py, server.py, static/, calendar.py, stats.py, updater.py, supervisor; testes locais, sem homologação Windows/OBS |
| 41 | Contagem regressiva para o próximo resultado. | Presente no código; ensaio local | core.py, storage.py, server.py, static/, calendar.py, stats.py, updater.py, supervisor; testes locais, sem homologação Windows/OBS |
| 42 | Abertura da tela de resultados 10 minutos antes da extração. | Presente no código; ensaio local | core.py, storage.py, server.py, static/, calendar.py, stats.py, updater.py, supervisor; testes locais, sem homologação Windows/OBS |
| 43 | Permanência do resultado durante 20 minutos após sua confirmação. | Presente no código; ensaio local | core.py, storage.py, server.py, static/, calendar.py, stats.py, updater.py, supervisor; testes locais, sem homologação Windows/OBS |
| 44 | Retorno automático à tela de espera. | Presente no código; ensaio local | core.py, storage.py, server.py, static/, calendar.py, stats.py, updater.py, supervisor; testes locais, sem homologação Windows/OBS |
| 45 | Tratamento de extrações simultâneas. | Presente no código; ensaio local | core.py, storage.py, server.py, static/, calendar.py, stats.py, updater.py, supervisor; testes locais, sem homologação Windows/OBS |
| 46 | Configuração de horários especiais e feriados. | Presente no código; ensaio local | core.py, storage.py, server.py, static/, calendar.py, stats.py, updater.py, supervisor; testes locais, sem homologação Windows/OBS |
| 47 | Intervenção manual sem interromper toda a automação. | Presente no código; ensaio local | core.py, storage.py, server.py, static/, calendar.py, stats.py, updater.py, supervisor; testes locais, sem homologação Windows/OBS |
| 48 | Retorno ao modo automático após intervenção manual. | Presente no código; ensaio local | core.py, storage.py, server.py, static/, calendar.py, stats.py, updater.py, supervisor; testes locais, sem homologação Windows/OBS |
| 49 | Quadro TOP 5 de animais mais atrasados. | Presente no código; ensaio local | core.py, storage.py, server.py, static/, calendar.py, stats.py, updater.py, supervisor; testes locais, sem homologação Windows/OBS |
| 50 | Separação das estatísticas por loteria. | Presente no código; ensaio local | core.py, storage.py, server.py, static/, calendar.py, stats.py, updater.py, supervisor; testes locais, sem homologação Windows/OBS |
| 51 | Separação das estatísticas por horário de extração. | Pendente nesta base | Ranking atual por loteria; falta filtro externo/local por horário |
| 52 | Utilização exclusivamente do primeiro prêmio nesse cálculo. | Presente no código; ensaio local | core.py, storage.py, server.py, static/, calendar.py, stats.py, updater.py, supervisor; testes locais, sem homologação Windows/OBS |
| 53 | Alternância dos quadros de atrasados a cada 60 segundos. | Presente no código; ensaio local | core.py, storage.py, server.py, static/, calendar.py, stats.py, updater.py, supervisor; testes locais, sem homologação Windows/OBS |
| 54 | Exibição do quadro junto aos resultados. | Presente no código; ensaio local | core.py, storage.py, server.py, static/, calendar.py, stats.py, updater.py, supervisor; testes locais, sem homologação Windows/OBS |
| 55 | Consulta ao histórico por data, loteria e horário. | Parcial / integração pendente | Base contém componentes relacionados; falta completar interface, dados/fontes, qualidade ou validar no Windows/OBS. Não homologado |
| 56 | Atualização das informações históricas. | Presente no código; ensaio local | core.py, storage.py, server.py, static/, calendar.py, stats.py, updater.py, supervisor; testes locais, sem homologação Windows/OBS |
| 57 | Resumo dos resultados do dia. | Parcial / integração pendente | Base contém componentes relacionados; falta completar interface, dados/fontes, qualidade ou validar no Windows/OBS. Não homologado |
| 58 | Tela animada de abertura. | Pendente nesta base | Não há recurso integrado correspondente nesta instalação; comparar componentes de pacotes anteriores antes de desenvolver |
| 59 | Tela de aguardando resultados. | Presente no código; ensaio local | core.py, storage.py, server.py, static/, calendar.py, stats.py, updater.py, supervisor; testes locais, sem homologação Windows/OBS |
| 60 | Tela de resultados Rio + Look. | Presente no código; ensaio local | core.py, storage.py, server.py, static/, calendar.py, stats.py, updater.py, supervisor; testes locais, sem homologação Windows/OBS |
| 61 | Tela de resultados Federal + Look. | Presente no código; ensaio local | core.py, storage.py, server.py, static/, calendar.py, stats.py, updater.py, supervisor; testes locais, sem homologação Windows/OBS |
| 62 | Tela de destaque do animal e da milhar. | Parcial / integração pendente | Base contém componentes relacionados; falta completar interface, dados/fontes, qualidade ou validar no Windows/OBS. Não homologado |
| 63 | Tela de encerramento animada. | Parcial | Tela Encerrada implementada nesta revisão; vinheta profissional audiovisual ainda pendente |
| 64 | Tela de emergência. | Presente no código; ensaio local | core.py, storage.py, server.py, static/, calendar.py, stats.py, updater.py, supervisor; testes locais, sem homologação Windows/OBS |
| 65 | Transições profissionais entre as telas. | Parcial / integração pendente | Base contém componentes relacionados; falta completar interface, dados/fontes, qualidade ou validar no Windows/OBS. Não homologado |
| 66 | Alternância automática das composições. | Presente no código; ensaio local | core.py, storage.py, server.py, static/, calendar.py, stats.py, updater.py, supervisor; testes locais, sem homologação Windows/OBS |
| 67 | Seleção manual das telas pela central. | Presente no código; ensaio local | core.py, storage.py, server.py, static/, calendar.py, stats.py, updater.py, supervisor; testes locais, sem homologação Windows/OBS |
| 68 | Estilo Neon Glam 3D Premium. | Parcial / integração pendente | Base contém componentes relacionados; falta completar interface, dados/fontes, qualidade ou validar no Windows/OBS. Não homologado |
| 69 | Paleta rosa, magenta e dourado. | Presente no código; ensaio local | core.py, storage.py, server.py, static/, calendar.py, stats.py, updater.py, supervisor; testes locais, sem homologação Windows/OBS |
| 70 | Molduras tridimensionais luminosas. | Presente no código; ensaio local | core.py, storage.py, server.py, static/, calendar.py, stats.py, updater.py, supervisor; testes locais, sem homologação Windows/OBS |
| 71 | Resolução Full HD de 1920 × 1080. | Presente no código; ensaio local | core.py, storage.py, server.py, static/, calendar.py, stats.py, updater.py, supervisor; testes locais, sem homologação Windows/OBS |
| 72 | Números grandes e legíveis. | Presente no código; ensaio local | core.py, storage.py, server.py, static/, calendar.py, stats.py, updater.py, supervisor; testes locais, sem homologação Windows/OBS |
| 73 | Nomes dos animais em destaque. | Presente no código; ensaio local | core.py, storage.py, server.py, static/, calendar.py, stats.py, updater.py, supervisor; testes locais, sem homologação Windows/OBS |
| 74 | Aproveitamento adequado do espaço da tela. | Presente no código; ensaio local | core.py, storage.py, server.py, static/, calendar.py, stats.py, updater.py, supervisor; testes locais, sem homologação Windows/OBS |
| 75 | Identidade visual uniforme em todas as telas. | Presente no código; ensaio local | core.py, storage.py, server.py, static/, calendar.py, stats.py, updater.py, supervisor; testes locais, sem homologação Windows/OBS |
| 76 | Efeitos visuais de atualização. | Presente no código; ensaio local | core.py, storage.py, server.py, static/, calendar.py, stats.py, updater.py, supervisor; testes locais, sem homologação Windows/OBS |
| 77 | Preservação das imagens de referência aprovadas. | Parcial / integração pendente | Base contém componentes relacionados; falta completar interface, dados/fontes, qualidade ou validar no Windows/OBS. Não homologado |
| 78 | Preservação da aparência original da Kiara. | Parcial / integração pendente | Base contém componentes relacionados; falta completar interface, dados/fontes, qualidade ou validar no Windows/OBS. Não homologado |
| 79 | Piscadas naturais dos olhos. | Pendente nesta base | Não há recurso integrado correspondente nesta instalação; comparar componentes de pacotes anteriores antes de desenvolver |
| 80 | Movimentos suaves da cabeça. | Pendente nesta base | Não há recurso integrado correspondente nesta instalação; comparar componentes de pacotes anteriores antes de desenvolver |
| 81 | Movimento natural do cabelo. | Pendente nesta base | Não há recurso integrado correspondente nesta instalação; comparar componentes de pacotes anteriores antes de desenvolver |
| 82 | Simulação de respiração. | Pendente nesta base | Não há recurso integrado correspondente nesta instalação; comparar componentes de pacotes anteriores antes de desenvolver |
| 83 | Movimentos das mãos. | Pendente nesta base | Não há recurso integrado correspondente nesta instalação; comparar componentes de pacotes anteriores antes de desenvolver |
| 84 | Variações naturais de expressão facial. | Pendente nesta base | Não há recurso integrado correspondente nesta instalação; comparar componentes de pacotes anteriores antes de desenvolver |
| 85 | Reações à chegada de novos resultados. | Pendente nesta base | Não há recurso integrado correspondente nesta instalação; comparar componentes de pacotes anteriores antes de desenvolver |
| 86 | Animação contínua sem cortes perceptíveis. | Pendente nesta base | Não há recurso integrado correspondente nesta instalação; comparar componentes de pacotes anteriores antes de desenvolver |
| 87 | Controle de velocidade e intensidade dos movimentos. | Pendente nesta base | Não há recurso integrado correspondente nesta instalação; comparar componentes de pacotes anteriores antes de desenvolver |
| 88 | Ativação e desativação das animações. | Pendente nesta base | Não há recurso integrado correspondente nesta instalação; comparar componentes de pacotes anteriores antes de desenvolver |
| 89 | Ilustrações individuais dos 25 animais. | Parcial / integração pendente | Base contém componentes relacionados; falta completar interface, dados/fontes, qualidade ou validar no Windows/OBS. Não homologado |
| 90 | Animações individuais dos 25 animais. | Pendente nesta base | Não há recurso integrado correspondente nesta instalação; comparar componentes de pacotes anteriores antes de desenvolver |
| 91 | Qualidade visual uniforme. | Parcial / integração pendente | Base contém componentes relacionados; falta completar interface, dados/fontes, qualidade ou validar no Windows/OBS. Não homologado |
| 92 | Acabamento 3D semirrealista. | Parcial / integração pendente | Base contém componentes relacionados; falta completar interface, dados/fontes, qualidade ou validar no Windows/OBS. Não homologado |
| 93 | Movimentos naturais e discretos. | Pendente nesta base | Não há recurso integrado correspondente nesta instalação; comparar componentes de pacotes anteriores antes de desenvolver |
| 94 | Exibição do animal correspondente ao resultado. | Parcial | Milhar, grupo e nome exibidos; arte individual não aparece nas linhas públicas atuais |
| 95 | Biblioteca de imagens PNG. | Parcial / integração pendente | Base contém componentes relacionados; falta completar interface, dados/fontes, qualidade ou validar no Windows/OBS. Não homologado |
| 96 | Biblioteca de vídeos WebM. | Pendente nesta base | Não há recurso integrado correspondente nesta instalação; comparar componentes de pacotes anteriores antes de desenvolver |
| 97 | Importação e substituição de mídias pela central. | Pendente nesta base | Não há recurso integrado correspondente nesta instalação; comparar componentes de pacotes anteriores antes de desenvolver |
| 98 | Pré-visualização individual das animações. | Pendente nesta base | Não há recurso integrado correspondente nesta instalação; comparar componentes de pacotes anteriores antes de desenvolver |
| 99 | Música de fundo durante a transmissão. | Pendente nesta base | Não há recurso integrado correspondente nesta instalação; comparar componentes de pacotes anteriores antes de desenvolver |
| 100 | Biblioteca musical. | Pendente nesta base | Não há recurso integrado correspondente nesta instalação; comparar componentes de pacotes anteriores antes de desenvolver |
| 101 | Importação de novas músicas. | Pendente nesta base | Não há recurso integrado correspondente nesta instalação; comparar componentes de pacotes anteriores antes de desenvolver |
| 102 | Reprodução contínua de música. | Pendente nesta base | Não há recurso integrado correspondente nesta instalação; comparar componentes de pacotes anteriores antes de desenvolver |
| 103 | Controle independente de volume. | Pendente nesta base | Não há recurso integrado correspondente nesta instalação; comparar componentes de pacotes anteriores antes de desenvolver |
| 104 | Efeito sonoro para novos resultados. | Pendente nesta base | Não há recurso integrado correspondente nesta instalação; comparar componentes de pacotes anteriores antes de desenvolver |
| 105 | Identidade sonora da Kiara. | Pendente nesta base | Não há recurso integrado correspondente nesta instalação; comparar componentes de pacotes anteriores antes de desenvolver |
| 106 | Áudio das vinhetas de abertura e encerramento. | Pendente nesta base | Não há recurso integrado correspondente nesta instalação; comparar componentes de pacotes anteriores antes de desenvolver |
| 107 | Escuta administrativa antes da transmissão. | Pendente nesta base | Não há recurso integrado correspondente nesta instalação; comparar componentes de pacotes anteriores antes de desenvolver |
| 108 | Prevenção de duplicidade sonora. | Pendente nesta base | Não há recurso integrado correspondente nesta instalação; comparar componentes de pacotes anteriores antes de desenvolver |
| 109 | Ativação e desativação dos efeitos sonoros. | Pendente nesta base | Não há recurso integrado correspondente nesta instalação; comparar componentes de pacotes anteriores antes de desenvolver |
| 110 | Utilização de músicas e mídias autorizadas. | Pendente nesta base | Não há recurso integrado correspondente nesta instalação; comparar componentes de pacotes anteriores antes de desenvolver |
| 111 | Arrastar e reposicionar elementos. | Pendente nesta base | Não há recurso integrado correspondente nesta instalação; comparar componentes de pacotes anteriores antes de desenvolver |
| 112 | Redimensionar quadros. | Pendente nesta base | Não há recurso integrado correspondente nesta instalação; comparar componentes de pacotes anteriores antes de desenvolver |
| 113 | Alterar fontes e cores. | Pendente nesta base | Não há recurso integrado correspondente nesta instalação; comparar componentes de pacotes anteriores antes de desenvolver |
| 114 | Ajustar o tamanho dos números. | Pendente nesta base | Não há recurso integrado correspondente nesta instalação; comparar componentes de pacotes anteriores antes de desenvolver |
| 115 | Alterar a posição da Kiara. | Pendente nesta base | Não há recurso integrado correspondente nesta instalação; comparar componentes de pacotes anteriores antes de desenvolver |
| 116 | Alterar a posição dos animais. | Pendente nesta base | Não há recurso integrado correspondente nesta instalação; comparar componentes de pacotes anteriores antes de desenvolver |
| 117 | Exibir ou ocultar componentes. | Pendente nesta base | Não há recurso integrado correspondente nesta instalação; comparar componentes de pacotes anteriores antes de desenvolver |
| 118 | Configurar efeitos luminosos. | Pendente nesta base | Não há recurso integrado correspondente nesta instalação; comparar componentes de pacotes anteriores antes de desenvolver |
| 119 | Salvar configurações personalizadas. | Pendente nesta base | Não há recurso integrado correspondente nesta instalação; comparar componentes de pacotes anteriores antes de desenvolver |
| 120 | Restaurar o layout original. | Pendente nesta base | Não há recurso integrado correspondente nesta instalação; comparar componentes de pacotes anteriores antes de desenvolver |
| 121 | Visualizar alterações antes de aplicá-las. | Pendente nesta base | Não há recurso integrado correspondente nesta instalação; comparar componentes de pacotes anteriores antes de desenvolver |
| 122 | Conexão pelo OBS WebSocket. | Presente no código; OBS real pendente | kiara3/obs.py e server.py; conexão e troca de cenas precisam ensaio no OBS Windows |
| 123 | Identificação do estado da conexão. | Presente no código; OBS real pendente | kiara3/obs.py e server.py; conexão e troca de cenas precisam ensaio no OBS Windows |
| 124 | Reconexão automática. | Presente no código; OBS real pendente | kiara3/obs.py e server.py; conexão e troca de cenas precisam ensaio no OBS Windows |
| 125 | Gerenciamento das cenas. | Presente no código; OBS real pendente | kiara3/obs.py e server.py; conexão e troca de cenas precisam ensaio no OBS Windows |
| 126 | Gerenciamento das fontes do navegador. | Pendente nesta base | Não há recurso integrado correspondente nesta instalação; comparar componentes de pacotes anteriores antes de desenvolver |
| 127 | Alternância automática das cenas. | Presente no código; OBS real pendente | kiara3/obs.py e server.py; conexão e troca de cenas precisam ensaio no OBS Windows |
| 128 | Controle audiovisual integrado. | Pendente nesta base | Não há recurso integrado correspondente nesta instalação; comparar componentes de pacotes anteriores antes de desenvolver |
| 129 | Modo de ensaio sem transmissão pública. | Parcial / integração pendente | Base contém componentes relacionados; falta completar interface, dados/fontes, qualidade ou validar no Windows/OBS. Não homologado |
| 130 | Diagnóstico da comunicação com o OBS. | Presente no código; OBS real pendente | kiara3/obs.py e server.py; conexão e troca de cenas precisam ensaio no OBS Windows |
| 131 | Preservação das configurações existentes. | Parcial / integração pendente | Base contém componentes relacionados; falta completar interface, dados/fontes, qualidade ou validar no Windows/OBS. Não homologado |
| 132 | Monitoramento do funcionamento do programa. | Presente no código; ensaio local | core.py, storage.py, server.py, static/, calendar.py, stats.py, updater.py, supervisor; testes locais, sem homologação Windows/OBS |
| 133 | Supervisor de processos. | Presente no código; ensaio local | core.py, storage.py, server.py, static/, calendar.py, stats.py, updater.py, supervisor; testes locais, sem homologação Windows/OBS |
| 134 | Identificação de falhas. | Presente no código; ensaio local | core.py, storage.py, server.py, static/, calendar.py, stats.py, updater.py, supervisor; testes locais, sem homologação Windows/OBS |
| 135 | Recuperação automática controlada. | Presente no código; ensaio local | core.py, storage.py, server.py, static/, calendar.py, stats.py, updater.py, supervisor; testes locais, sem homologação Windows/OBS |
| 136 | Modo de emergência. | Presente no código; ensaio local | core.py, storage.py, server.py, static/, calendar.py, stats.py, updater.py, supervisor; testes locais, sem homologação Windows/OBS |
| 137 | Preservação do último resultado confirmado. | Presente no código; ensaio local | core.py, storage.py, server.py, static/, calendar.py, stats.py, updater.py, supervisor; testes locais, sem homologação Windows/OBS |
| 138 | Aviso de indisponibilidade das fontes. | Presente no código; ensaio local | core.py, storage.py, server.py, static/, calendar.py, stats.py, updater.py, supervisor; testes locais, sem homologação Windows/OBS |
| 139 | Cópias de segurança. | Presente no código; ensaio local | core.py, storage.py, server.py, static/, calendar.py, stats.py, updater.py, supervisor; testes locais, sem homologação Windows/OBS |
| 140 | Restauração de backups. | Parcial | Backup e restauração por cópia manual; falta restauração guiada na central |
| 141 | Proteção do banco de dados. | Presente no código; ensaio local | core.py, storage.py, server.py, static/, calendar.py, stats.py, updater.py, supervisor; testes locais, sem homologação Windows/OBS |
| 142 | Proteção das credenciais. | Parcial / integração pendente | Base contém componentes relacionados; falta completar interface, dados/fontes, qualidade ou validar no Windows/OBS. Não homologado |
| 143 | Separação dos dados reais e de ensaio. | Parcial / integração pendente | Base contém componentes relacionados; falta completar interface, dados/fontes, qualidade ou validar no Windows/OBS. Não homologado |
| 144 | Registro de erros e acontecimentos. | Presente no código; ensaio local | core.py, storage.py, server.py, static/, calendar.py, stats.py, updater.py, supervisor; testes locais, sem homologação Windows/OBS |
| 145 | Diagnóstico das dependências. | Presente no código; ensaio local | core.py, storage.py, server.py, static/, calendar.py, stats.py, updater.py, supervisor; testes locais, sem homologação Windows/OBS |
| 146 | Verificação da integridade dos arquivos. | Presente no código; ensaio local | core.py, storage.py, server.py, static/, calendar.py, stats.py, updater.py, supervisor; testes locais, sem homologação Windows/OBS |
| 147 | Instalação simplificada. | Parcial / integração pendente | Base contém componentes relacionados; falta completar interface, dados/fontes, qualidade ou validar no Windows/OBS. Não homologado |
| 148 | Instalação guiada das dependências necessárias. | Parcial / integração pendente | Base contém componentes relacionados; falta completar interface, dados/fontes, qualidade ou validar no Windows/OBS. Não homologado |
| 149 | Inicialização simplificada do programa. | Presente no código; ensaio local | core.py, storage.py, server.py, static/, calendar.py, stats.py, updater.py, supervisor; testes locais, sem homologação Windows/OBS |
| 150 | Verificação de novas versões pelo GitHub. | Presente no código; ensaio local | core.py, storage.py, server.py, static/, calendar.py, stats.py, updater.py, supervisor; testes locais, sem homologação Windows/OBS |
| 151 | Atualizador integrado. | Presente no código; ensaio local | core.py, storage.py, server.py, static/, calendar.py, stats.py, updater.py, supervisor; testes locais, sem homologação Windows/OBS |
| 152 | Verificação da integridade das atualizações. | Presente no código; ensaio local | core.py, storage.py, server.py, static/, calendar.py, stats.py, updater.py, supervisor; testes locais, sem homologação Windows/OBS |
| 153 | Preservação dos dados e configurações durante a atualização. | Presente no código; ensaio local | core.py, storage.py, server.py, static/, calendar.py, stats.py, updater.py, supervisor; testes locais, sem homologação Windows/OBS |
| 154 | Possibilidade de retornar à versão anterior. | Presente no código; ensaio local | core.py, storage.py, server.py, static/, calendar.py, stats.py, updater.py, supervisor; testes locais, sem homologação Windows/OBS |
| 155 | Preservação das mídias e modelos de reconhecimento existentes. | Parcial / integração pendente | Base contém componentes relacionados; falta completar interface, dados/fontes, qualidade ou validar no Windows/OBS. Não homologado |
| 156 | Importação de documentos PDF com revisão administrativa. | Pendente de integração | Há projetos complementares em /workspace/KIARA_CONCLUSAO_PALPITES; esta instalação ainda não integra PDF/BINGO |
| 157 | Aviso visual BINGO DA KIARA. | Pendente de integração | Há projetos complementares em /workspace/KIARA_CONCLUSAO_PALPITES; esta instalação ainda não integra PDF/BINGO |
| 158 | Grade editável de 14 horários. | Parcial / integração pendente | Base contém componentes relacionados; falta completar interface, dados/fontes, qualidade ou validar no Windows/OBS. Não homologado |
| 159 | Anúncio provisório individual dos prêmios. | Presente no código; ensaio local | core.py, storage.py, server.py, static/, calendar.py, stats.py, updater.py, supervisor; testes locais, sem homologação Windows/OBS |
| 160 | Histórico administrativo de acontecimentos. | Presente no código; ensaio local | core.py, storage.py, server.py, static/, calendar.py, stats.py, updater.py, supervisor; testes locais, sem homologação Windows/OBS |
| 161 | Prévia audiovisual independente. | Parcial / integração pendente | Base contém componentes relacionados; falta completar interface, dados/fontes, qualidade ou validar no Windows/OBS. Não homologado |
| 162 | Aproveitamento dos recursos do projeto 3.0.6. | Presente no código; ensaio local | core.py, storage.py, server.py, static/, calendar.py, stats.py, updater.py, supervisor; testes locais, sem homologação Windows/OBS |
| 163 | Aproveitamento dos recursos do projeto PRO DO ZERO. | Parcial / integração pendente | Base contém componentes relacionados; falta completar interface, dados/fontes, qualidade ou validar no Windows/OBS. Não homologado |

## Regras desta correção

- Automático: quadro de resultados de T−10 min até confirmação+20 min; sem confirmação, diagnóstico de atraso e janela máxima de 90 min. O timeout não representa confirmação.
- Esperar: mostra espera imediatamente. Resultados: recupera resultados publicados inclusive de dias anteriores e gira histórico a cada 15 s. Encerrada: chamada de encerramento.
- Rio e Look individuais; Federal + Look; automática reúne modalidades ativas. TOP 5 Rio/Look troca a cada 60 s independentemente do foco.
- Primeiro prêmio: alterna publicações do mesmo dia a cada 10 s. Não usa números fictícios quando faltam dados.
- Paleta ajustada para rosa vivo/lilás/dourado; aprovação visual final depende do usuário. As artes continuam estáticas.

## Verificação desta etapa

61 testes Python; cenários JavaScript de composição, relógio, histórico e encerramento; cliques reais em navegador local. Dados de ensaio isolados em /tmp. Sem teste no Windows do usuário, sem OBS real e sem medição de latência em sorteio novo.

## Próximas integrações

1. PDF e BINGO dos componentes já existentes, preservando regras de publicação e revisão.
2. Gestão das fontes e filtro dos atrasados por horário.
3. Editor visual, mídias/áudio e biblioteca animada dentro da mesma central.
4. Homologação Windows/OBS, instalação e latência real.
