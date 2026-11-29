# Validação e rastreabilidade — 4.2.0

## Comparação com 4.1.1
O pacote V6 foi usado como base de comparação. 34 dos 47 arquivos de programa existentes permaneceram idênticos antes do empacotamento final. Alterações concentram-se nas integrações de painel, parser, OBS, atualização e preparação. `core.py`, `storage.py`, `sources.py`, `capture.py`, agenda e estatísticas foram preservados.

## Evidência local nesta sessão
- Suíte Python: 157 testes executados, 156 passaram e um teste Windows/COM foi ignorado no Linux. Execução com motores OCR/voz e fixture TTS local.
- Dez cenários de renderização pública Node: sete posições, modos e centena final sem zero inventado.
- Navegador Chromium: nove áreas separadas, importação contextual, registro, OCR com arquivo PNG, prévia e telas pequenas de 390 px; zero erros de JavaScript.
- OCR local: arquivo PNG → Tesseract → parser → HTTP → comparação exata; banco/auditoria inalterados pelo laboratório.
- Voz local: arquivo WAV de fala sintetizada → faster-whisper small → parser → HTTP → comparação exata. Relatório `RELATORIO_VOZ_LAB_4_2_0.json`. Não é áudio de sorteio real.
- OBS: 12 testes incluindo servidor WebSocket v5 simulado em socket local, autenticação, IDs de requisição, mapa de cenas, senha errada, desconexão e rotas com token. Não é validação com OBS Studio real.
- Instalador: preservação de dados, caminhos com espaços, rollback de cópia e ponteiro dos atalhos. A validação Windows fica registrada pelo workflow da versão.

## Implementado nesta versão
| Área | Entrega funcional | Onde verificar |
|---|---|---|
| Central | Navegação por tarefa, controles preservados e prévia silenciosa | Painel, nove áreas |
| OBS | Formulário de porta/senha, conectar/desconectar, cenas e mapa | Conectar OBS |
| Laboratório | Upload, motores, texto/números, gabarito e exportação | Testar voz / OCR |
| Palpites | Animais/grupos, dezenas, centenas derivadas, TG/passe | Meus palpites |
| Visual | Temas, arrastar Kiara, escala, componentes e aplicar | Visual e áudio |
| Áudio | Biblioteca, importação, escuta, loop, volumes e efeitos | Visual e áudio |
| Instalação | Runtime existente, cópia preservadora e atalhos estáveis | INSTALAR_KIARA.bat |
| Continuidade | Manifesto, comparação, plano e limitações | Documentos desta versão |

## Parcial ou ainda pendente no projeto completo
- Homologação com as fontes reais de YouTube, qualidade variável de áudio/imagem e OBS do operador; rapidez real ponta a ponta não demonstrada por testes sintéticos.
- Descoberta e monitoramento totalmente independente de várias lives: atualmente usa seleção/compartilhamento de uma origem autorizada.
- Editor livre de todos os quadros, animais, fontes e tamanhos: a versão entrega controles específicos, não todas as funções 111–121.
- Vinhetas completas com animação natural da personagem e identidade sonora final: há encerramento audiovisual e efeitos, não todos os itens artísticos do planejamento.
- Restauração de backup por assistente e diagnósticos prolongados no computador do operador.
- PDFs escaneados sem texto e narrativas sem rótulos exigem revisão/OCR anterior.
- Importação automática de dados espalhados em instalações antigas: a atualização preserva a pasta em uso; o instalador não adivinha qual banco particular deve importar.

Não declarar todos os 163 requisitos concluídos. A evidência acima comprova os fluxos especificados, com os limites indicados.

Revisão independente: corrigidas listas rotuladas de grupos, duplicidade/sobreposição do áudio de encerramento e recuperação de configuração visual corrompida com preservação do arquivo original.
