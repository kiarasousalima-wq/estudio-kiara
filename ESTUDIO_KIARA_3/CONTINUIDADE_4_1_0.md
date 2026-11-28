# Continuidade — 4.1.0

Prioridade expressa: diminuir trabalho manual em cada versão. Esta fase integra componentes existentes à base 4.0.2, preserva dados e atualização reversível.

## Comparação antes desta fase

- Adaptadores cortavam listas em 5. HTML real dos dois portais contém 7, mais variantes de 10 que precisavam ser excluídas.
- PDF/BINGO e reconhecimento existiam em uma implementação complementar, ausentes da versão distribuída 4.0.2.
- Encerrada era tela CSS sem vídeo nem áudio.

## Mudanças

- Sete posições Rio/Look com origem e conferência individual entre fontes. Sexto normaliza soma explicitamente rotulada para a milhar; sétimo preserva centena de 3 dígitos. Não calcula nem inventa posições ausentes.
- Base antiga de cinco permanece compatível. Só posições concordantes entre duas origens são confirmadas; divergência bloqueia/retira a publicação.
- Captura contínua de janela/aba autorizada, com voz e recorte OCR, publica somente provisórios. A seleção inicial e a permissão do navegador são necessárias. Opera enquanto o painel permanece aberto. A coleta dos sites continua independente do navegador.
- PDF de texto ou texto colado → revisão → vínculo à extração → conferência automática após publicação confirmada. Palpites registrados após confirmação são identificados e não produzem BINGO retroativo. Modalidades: milhar, centena, dezena, dupla/terno de dezenas com primeiro prêmio obrigatório. Combinações por grupo ainda não integradas.
- Mostrar/ocultar palpites, alternância na faixa da transmissão e alerta BINGO com toque original. Som depende da reprodução permitida no navegador/OBS.
- Vídeo de encerramento 1080p 10s com trilha original. Conteúdo tipográfico e gráfico original; personagem permanece estática no layout. Nada de animação natural da personagem foi alegado.
- Preservação da pasta modelos pelo atualizador. Dependências básicas PDF verificadas no inicializador; instalador de captura inclui OCR e instalação opcional do modelo de voz.

## Fontes e testes

Referências consultadas: https://bichocerto.com/resultados/rj/para-todos/ ; https://bichocerto.com/resultados/lk/look/ ; https://bicholoterias.com.br/resultado-deu-no-poste/ ; https://bicholoterias.com.br/resultado-look-loterias-goias/ . Cópias de seções reais estão nas fixtures de testes (28/11/2026). Isso comprova o parsing das páginas observadas, não mede o instante de publicação original.

Ensaios locais: testes Python, OCR real Tesseract em imagem sintética, PDF real de teste, regras JavaScript e navegador Chromium com sete posições, BINGO e vídeo em reprodução sem reiniciar a cada atualização. Voz local small e tiny reconheceram WAV/WebM sintéticos em testes reais de inferência; não equivale a validação de live real.

## Ainda falta

Homologação no Windows/OBS do usuário, teste de voz/OCR com narração/layout reais, latência em sorteio novo, robustez a mudanças nos sites, segundo coletor Federal, filtro estatístico por horário, editor visual, animações naturais e biblioteca audiovisual centralizada. Consultar matriz histórica 4.0.2 para demais itens; esta fase não fecha os 163 requisitos.
