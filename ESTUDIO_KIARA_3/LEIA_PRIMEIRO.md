# Palpites Hoje da Kiara 4.2.0

Leia **NOVIDADES_4_2_0.md** para instalação e uso das nove áreas do painel. Consulte **RELATORIO_VALIDACAO_4_2_0.md** para saber o que foi testado e o que ainda depende de validação real.

## Instalação
Extraia o pacote, feche a versão antiga e abra `INSTALAR_KIARA.bat`. O assistente prepara CPython 3.12 x64 e cria atalhos para abrir e procurar atualizações. Para usar sem instalar, abra `INICIAR_KIARA_3.bat`. Voz/OCR exigem `INSTALAR_CAPTURA.bat` e o modelo de voz local.

Quem já usa a versão anterior deve primeiro executar `ATUALIZAR_KIARA_3.bat` na pasta atual, para copiar seus dados, artes e configurações para a nova versão. Depois poderá criar os atalhos pelo instalador da pasta nova. Não apague sua instalação anterior.

Painel: http://127.0.0.1:8790/painel
Saída OBS: http://127.0.0.1:8790/live?v=4.2.0 — fonte Navegador,1920×1080.
Conexão de controle: área **Conectar OBS**, habilite WebSocket no OBS e informe porta/senha. A senha digitada dura somente a sessão.

A captura ao vivo apresenta prêmios provisórios; a conferência por duas origens confirma/corrige. Teste os motores e as amostras em **Testar voz / OCR**, sem publicar números.

Automático usa a agenda e as janelas existentes. Esperar é a tela de espera; Resultados exibe histórico publicado, inclusive de dias anteriores; Encerrada apresenta a vinheta. TOP5 alterna Rio/Look a cada minuto.

O banco fica em `dados/kiara.sqlite3`; configurações visuais/música em `dados/production.json` e `dados/music`. As artes ficam em `kiara3/static/assets`. Modelos em `modelos`. São dados privados, preservados pelas atualizações e excluídos do repositório público.

Esta é uma evolução da base existente. Não significa que todos os requisitos do planejamento global estejam homologados: fontes reais, OBS no computador do operador, editor livre completo e outras pendências estão discriminados no relatório.
