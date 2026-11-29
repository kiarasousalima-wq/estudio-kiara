# Central integrada 4.2 — plano de implementação

**Objetivo:** transformar os controles existentes numa central operacional, corrigindo o leitor de palpites e conectando OBS, testes de reconhecimento, apresentação e instalação.

**Arquitetura:** evoluir a base 4.1.1 no mesmo servidor Python/SQLite. Resultados, publicação, agenda, captura e atualizador continuam no núcleo existente. Cada módulo novo fornece uma API local com token e uma seção funcional do painel; testes de reconhecimento nunca escrevem resultados.

**Tecnologias:** Python 3.12 x64 no Windows, SQLite, HTML/CSS/JavaScript sem build, OBS WebSocket v5, Tesseract e faster-whisper opcionais.

## Regras preservadas
- Sete posições Rio/Look, cinco bilhetes Federal; posição sem fonte permanece sem registro.
- Tela Esperar independente de Resultados; automático mantém agenda, T−10 e confirmação+20 minutos.
- Palpites pós-confirmação não geram BINGO retroativo. Datas e títulos não viram apostas.
- Senha OBS não entra no pacote/config público. Dados, mídias e modelos não são apagados.
- Teste sintético/local não comprova precisão em uma live real.
- Arquivo 2025.txt é material privado de análise, não será incluído no repositório público.

## Inventário comparado
A base 4.1.1 contém servidor, agenda, captura contínua, sete posições, BINGO, atualização e encerramento audiovisual. O leitor atual só possui cinco modalidades genéricas e perde contexto. OBS possui cliente v5 sem formulário de conexão. Não há laboratório isolado. Instalação usa runtime 3.12 mas não cria atalhos. Editor e áudio existem na linha antiga e precisam de integração compatível.

## Tarefas e interfaces
- [x] 1. predictions.py: parse_text -> lista kind/value + metadados; grupo, dupla_grupo, terno_grupo; conferir sem confundir grupos com dezenas. Testes com datas, zeros e texto narrativo.
- [x] 2. obs.py / obs_control.js: configurar porta e senha em sessão, conectar/desconectar, listar e mapear cenas. Endpoints /api/obs/connect, /disconnect, /config. Testar protocolo v5 e recusas.
- [x] 3. recognition_lab.py / recognition_lab.js: /api/capture/test recebe mídia e resultado esperado opcional; retorna transcrição, posições, tempo e comparação. Nenhuma escrita no Store. Testar mídia real local e erros.
- [x] 4. instalar_kiara.py / INSTALAR_KIARA.bat: copiar programa preservando dados, criar atalhos desktop iniciar/atualizar, reutilizar runtime. Testar caminhos com espaços e atualização sobre instalação existente.
- [x] 5. production_settings.py / production_tools.js: preferências de layout e áudio, prévia antes de aplicar, biblioteca musical local e controles efetivos. Validar limites e preservação.
- [x] 6. painel.html / central.css / palpites.js: navegação lateral por tarefa, sem juntar teste com produção; cards de animais/modalidades e resumo pesquisável. Preservar IDs usados pelo núcleo.
- [x] 7. server.py: integrar rotas com validação, token, persistência sem segredos e sincronização OBS dinâmica. Testes HTTP e regressões.
- [x] 8. Verificação: suíte Python, renderização Node, navegador real, regressão sete prêmios/modes/BINGO; validar pacote e atualização, registrar limitações.
- [x] 9. Publicar versão única após verificações e gerar pacote completo com instruções em português.

## Foco da revisão
Datas/anos em narrativa; animal escrito com erro mas grupo explícito; passe em grupos versus dezenas; OBS ausente/autenticação recusada; instalação numa pasta com espaços; laboratório sem motor/modelo; preservar dados reais; prévia sem duplicar áudio.

## Registro de decisões
A autorização do usuário é executar com autonomia: o plano documenta o trabalho, sem nova rodada de aprovação para correções reversíveis. Componentes independentes foram distribuídos conforme a habilidade dispatching-parallel-agents, com propriedade de arquivos separada. Nenhuma alteração nos resultados confirmados ou banco real do usuário é necessária para os testes.
