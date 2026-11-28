# Palpites Hoje da Kiara 4.0.2 — correção das telas

Esta entrega corrige a apresentação. O projeto completo ainda tem pendências no relatório AUDITORIA_FUNCIONALIDADES_4_0_2.md.

- Automático: resultados abrem 10 minutos antes e retornam à espera 20 minutos após confirmação. Sem confirmação, a janela de diagnóstico termina 90 minutos após o horário previsto. Outras extrações simultâneas podem manter resultados na tela.
- Esperar: tela de espera imediata. Resultados: mostra publicações anteriores inclusive sem resultado hoje; histórico gira a cada 15 segundos, pausando durante apuração pendente. Encerrada: chamada de encerramento com efeito visual; sem vinheta de vídeo/áudio.
- Alternar: composição pela agenda; Rio e Look: individuais; Federal: Federal + Look. A seleção da composição não troca o modo da tela: escolha Resultados para manter resultados fora da janela automática.
- TOP 5 Rio/Look alterna a cada 60 segundos independentemente da composição. Ranking por horário ainda não está integrado.
- Faixa 1º PRÊMIO DO DIA alterna a cada 10 segundos entre publicações de hoje. Na ausência, mostra aviso sem criar dados.
- Identificação da extração e horário no cabeçalho. Cores rosa vivo, lilás e dourado.

## Instalar

Para preservar sua instalação, feche o programa e use ATUALIZAR_KIARA_3.bat na pasta atual. Depois abra INICIAR_KIARA_3.bat na NOVA pasta ESTUDIO_KIARA_3_V4. Essa identificação técnica da pasta é a sequência do atualizador; a versão do programa é 4.0.2. Dados, configuração e artes existentes são copiados.

Para instalação nova, extraia o pacote completo em pasta separada e execute INICIAR_KIARA_3.bat. Painel: http://127.0.0.1:8790/painel. OBS: http://127.0.0.1:8790/live?v=4.0.2, 1920 × 1080. Feche a instância antiga antes de abrir a nova; duas instâncias na mesma porta não funcionam.

## Validação e limites

Testes locais Python, regras JavaScript e cliques em Chromium com dados isolados de ensaio. Nenhum teste foi executado no Windows do usuário ou em OBS real nesta etapa. A captura autônoma de voz/OCR, PDF/BINGO, editor visual, música e animações naturais ainda precisam integração/homologação. A Federal continua dependendo de segunda confirmação manual. As fontes atuais Rio/Look confirmam cinco posições; sexto e sétimo continuam provisórios quando inseridos pelo operador.
