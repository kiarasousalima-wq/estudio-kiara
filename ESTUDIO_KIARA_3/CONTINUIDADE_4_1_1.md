# Continuidade — correção pontual 4.1.1

Base:4.1.0, sem recriar projeto ou descartar recursos. Solicitação de28/11/2026: remover mesa manual duplicada da imagem, corrigir instalação porPython3.15t e acompanhar prêmio por prêmio dos canais YouTube indicados.

## Estado do trabalho

- Removida somente a seção Mesa de resultados (mesa-event/mesa-show) e seu carregamento JS. Entrada avançada por posição e conferência manual permanecem abaixo.
- Implementada seleção automática de CPython3.12x64 comGIL e runtime dedicado comum ao inicializador/instalador. A captura de tela mostrou python3.15t.exe, sem wheelonnxruntime compatível.
- Implementados atalhos dos quatro canais no painel da captura existente. Não reimplementar motorWhisper/OCR. Anúncios individuais são provisórios; os sites validam/corrigem depois.
- Busca dos arquivos disponíveis localizou a captura individual já integrada, mas não um monitor YouTube independente do navegador com homologação comprovada. O motor existente foi preservado; não foi substituído por outra implementação.

## Canais informados pelo usuário

https://www.youtube.com/@CanalFelicidadeJB/streams
https://www.youtube.com/@palpitesdoxerifaojb/streams
https://www.youtube.com/@1palpitesxandejb/streams
https://www.youtube.com/@BomPalpiteOficial/streams

## Antes de publicar

Conferir diff sobre4.1.0, testes de runtime/Windows wheels, regressão sete prêmios/BINGO/modos, navegação sem mesa duplicada e captura individual sem resultado completo. Depois gerar pacote/manifesto, passarCI, verificar atualização e atualizar página de download. Não alegar teste no Windows do usuário nem antecipar informações que ainda não foram narradas/publicadas.

## Verificação já executada

-94 testes Python (um teste de voz real opcional fica sem execução quando o modelo não está configurado); regras das telas via Node.
-Resolver pip para Windows win_amd64/cp312 com --only-binary=:all: baixou24 pacotes, incluindo onnxruntime1.32.0 e PyAV16.1.0. Sem erro de dependência.
-Navegador local: mesa-event ausente; provisional-form preservado; canais carregados e link selecionado correto. MediaStream sintético animado com falaWAV → captura existente → provisórios0001 por voz e558 porOCR. Nenhum resultado completo era necessário; nenhum erroJS. Esse teste não usou uma live real YouTube.
-Workflow agora exige preparador e importação dos motores em runner Windows antes de publicar. Isso não equivale a executar no computador do usuário ou com OBS real.

## Uso no Windows

Fechar o programa, atualizar e abrir a pasta nova. Duplo clique em INSTALAR_CAPTURA.bat agora prepara voz/modelo por padrão e usa o mesmo runtime do inicializador. O Python3.15t do computador permanece instalado; o programa seleciona/instala CPython3.12x64 padrão em paralelo e cria ambiente dedicado fora da pasta da versão. Logs em dados/instalacao_captura.log e dados/inicializacao.log.

Na aba Palpites e captura, escolher canal → Abrir transmissões → abrir a live ativa → escolher extração e compartilhar a aba com áudio. A leitura registra provisórios individualmente; sites confirmam depois. O usuário precisa autorizar o compartilhamento de aba no navegador. Não existe promessa de resultado antes de ser narrado, nem medição de atraso de uma live real nesta entrega.

O primeiro ensaio Windows instalou e importou os motores corretamente, mas o progresso Unicode do winget causou UnicodeEncodeError no consolecp1252. Corrigida a configuração de saída para substituir símbolos não suportados, preservando logUTF8; teste de regressão específico adicionado.

## Entrega verificada

A verificação nativa passou no GitHubActions WindowsServer2025: bootstrapBAT, ambienteCPython3.12x64 em caminho com espaços, instalação de dependências, importaçãoWhisper/ONNX/PyAV/pypdf e instalaçãoTesseract. O modelo de voz foi omitido no CI Windows; inferência real do modelo small já foi verificada em ensaio local com áudio sintético. A transmissão real do usuário/OBS continua sem homologação.

Workflow aprovado: https://github.com/kiarasousalima-wq/estudio-kiara/actions/runs/46206098579 . Release: https://github.com/kiarasousalima-wq/estudio-kiara/releases/tag/kiara3-v6 . Atualizador remoto4.1.1 testado, preservando arquivos de dados, artes, configuração e modelos.

Ponto de retomada: esta correção pontual está publicada. Próxima validação necessária é a execução no Windows do usuário e captura da live selecionada. Não refazer o núcleo, não substituir as telas funcionais, não alegar leitura garantida sem ensaio na narração/layout reais.
