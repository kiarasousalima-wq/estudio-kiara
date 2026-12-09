# Palpites Hoje da Kiara 4.2.1

Leia **NOVIDADES_4_2_1.md** para instalação e uso das nove áreas do painel. Consulte **RELATORIO_QUALIDADE_4_2_1.md** para saber o que foi testado e o que ainda depende de validação real.

## Instalação
Extraia o pacote, feche a versão antiga e abra `INSTALAR_KIARA.bat`. O assistente prepara CPython 3.12 x64 e cria atalhos para abrir e procurar atualizações. Para usar sem instalar, abra `INICIAR_KIARA_3.bat`. Voz/OCR exigem `INSTALAR_CAPTURA.bat` e o modelo de voz local.

Para atualizar a instalação4.2 criada pelo instalador, feche o programa e execute o novo `INSTALAR_KIARA.bat` do pacote completo4.2.1. Essa transição preserva os dados e mídias da instalação padrão existente. O atualizador antigo4.2.0 ainda tem a falha corrigida de preservação de vinhetas particulares; consulte `NOVIDADES_4_2_1.md` antes de atualizar uma instalação portátil ou com mídia personalizada. Não apague a pasta anterior.

Painel: http://127.0.0.1:8790/painel
Saída OBS: http://127.0.0.1:8790/live?v=4.2.1 — fonte Navegador,1920×1080.
Conexão de controle: área **Conectar OBS**, habilite WebSocket no OBS e informe porta/senha. A senha digitada dura somente a sessão.

A captura ao vivo apresenta prêmios provisórios; a conferência por duas origens confirma/corrige. Teste os motores e as amostras em **Testar voz / OCR**, sem publicar números.

Automático usa a agenda e as janelas existentes. Esperar é a tela de espera; Resultados exibe histórico publicado, inclusive de dias anteriores; Encerrada apresenta a vinheta. TOP5 alterna Rio/Look a cada minuto.

O banco fica em `dados/kiara.sqlite3`; configurações visuais/música em `dados/production.json` e `dados/music`. As artes ficam em `kiara3/static/assets`. Modelos em `modelos`. São dados privados, preservados pelas atualizações e excluídos do repositório público.

## Restaurar uma cópia do banco em outro perfil

Na pasta do programa, com o Python usado pelo Estúdio, execute:

```text
python -m kiara3.backup "dados/backups/ARQUIVO.sqlite3" "dados-recuperados"
```

Escolha um backup real da pasta `dados/backups` e um caminho novo. O comando verifica a integridade do SQLite e a compatibilidade do banco. Ele preserva o backup original e recusa destinos existentes. A cópia restaurada começa em emergência, com a publicação desligada.

Para revisar o perfil separado do banco em uso, abra o supervisor em outra porta:

```text
python SUPERVISOR_KIARA_3.py --port 8791 --data "dados-recuperados"
```

Confira o histórico no painel da porta escolhida antes de usar a cópia. O backup SQLite inclui o histórico, os palpites e as preferências do banco. Músicas, artes, modelos e arquivos de configuração externos precisam de cópias próprias.

Esta é uma evolução da base existente. Não significa que todos os requisitos do planejamento global estejam homologados: fontes reais, OBS no computador do operador, editor livre completo e outras pendências estão discriminados no relatório.
