# Verificação da 4.1.0 — 28/11/2026

## Exercícios executados

- Suíte Python completa com sockets locais habilitados. Leitura de fixtures reais dos dois portais em Rio e Look: sete valores, variantes de dez prêmios excluídas, soma/centena normalizadas pelo rótulo, conflitos na sétima posição retiram publicação.
- API HTTP local: importar PDF de teste real, revisar/registrar palpites, confirmar sete posições com duas fontes, verificar BINGO, ocultar palpites e bloquear upload sem token.
- Chromium 1920×1080/1440×1000: aba Palpites e captura, revisão de três palpites, registro, BINGO após concordância; sete posições visíveis; vídeo Encerrada em reprodução com currentTime crescente entre atualizações, 1920×1080 e muted=false.
- Tesseract real: imagem sintética PNG com 1 premio0001/0012 e7 premio558 → provisórios com origem, sem confirmação final.
- Faster Whisper local CPU int8, checkpoint tiny e voz portuguesa sintética de teste: WAV → texto → provisórios0001/0123. Também WebM Opus → reconhecimento → banco. Tentativa inicial com voz sintética menos clara foi rejeitada e não gerou dados; um caso positivo não garante qualidade para toda voz.
- Fluxo contínuo navegador: getDisplayMedia substituído SOMENTE NO TESTE por MediaStream sintético de canvas animado+áudio WAV. WebAudio capturou durante inferência; frontend→API→OCR e voz→Store, provisórios0001/558, buffer3,2s e descarte0,0s. Nenhum erro JavaScript.
- Vídeo: arquivos MP4 H.264/AAC e WebM VP9/Opus, 1080p30,10s, áudio estéreo original. Decodificação integral e quadro visual verificados. Fundo rosa/magenta; nenhuma imagem privada incorporada na mídia distribuída publicamente.

## Limites

Não foi executada captura de uma live real do YouTube, nem ensaio no Windows/OBS do usuário. Permissões reais do seletor de aba, captura de áudio da aba e desempenho da máquina precisam desse ensaio. A seleção de extração inicial ancora a modalidade; a captura nunca confirma sozinha um resultado. A meta de latência em sorteio real ainda não foi medida. OCR precisa de recorte legível e a voz precisa de posição/números inequívocos.

O ensaio sintético é identificado como tal; screenshots não são resultados oficiais. O atualizador será verificado após publicação e seus dados/modelos/mídias pessoais permanecem fora do canal público.

Teste adicional com o checkpoint small padrão: WAV4,04s (inclui carga do modelo), WebM1,43s, ambos preservando0001/0123 no banco provisório. Áudio sintético claro; estes tempos não são medição de latência de sorteio real. Suíte completa final:87 testesPython aprovados com vozrealfixture configurada.
