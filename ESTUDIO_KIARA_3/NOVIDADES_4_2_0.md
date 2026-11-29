# Palpites Hoje da Kiara 4.2.0

Esta versão evolui a 4.1.1. O banco, a agenda, os sete prêmios, a captura e a publicação continuam no mesmo núcleo.

## Como instalar no Windows
1. Feche o programa antigo e extraia o pacote completo. Não execute arquivos de dentro do ZIP.
2. Abra **INSTALAR_KIARA.bat**. Ele usa CPython 3.12 x64, prepara as dependências principais e instala o programa em `%LOCALAPPDATA%\PalpitesHojeDaKiara\programa`.
3. Use o atalho **Palpites Hoje da Kiara** na Área de Trabalho. O segundo atalho procura atualizações. A atualização preserva a pasta anterior e muda o destino dos atalhos após a instalação.
4. Para voz/OCR, execute **INSTALAR_CAPTURA.bat**. O modelo de voz é um download separado; não vem no ZIP. Depois abra **Testar voz / OCR** e confira os motores.

Se já usava uma pasta anterior: instale a versão nova pelo atualizador daquela pasta para carregar os dados e artes existentes. O instalador cria os atalhos a partir do pacote extraído; não procura sozinho bancos em outras pastas do computador. Nunca apague a pasta anterior antes de conferir seus dados.

## As áreas do painel
- **Transmissão:** prévia silenciosa, modos Automático/Esperar/Resultados/Encerrada, composições individuais e controles de emergência. A intervenção manual fica recolhida e disponível.
- **Agenda:** horários semanais, extrações e exceções.
- **Meus palpites:** PDF/texto organizado por animal, grupo, dezenas fortes, milhares, centenas, ternos de dezenas/grupos e duplas de passe. Busca, seleção, revisão e conferência automática.
- **Captura ao vivo:** acompanhar áudio/tela compartilhados de uma origem selecionada. O navegador pede permissão para compartilhar; os números continuam provisórios até conferência.
- **Testar voz / OCR:** arquivo PNG/WAV/WebM, texto reconhecido, posições, comparação com gabarito e relatório JSON. Não publica números na transmissão.
- **Conectar OBS:** porta local, senha de sessão, conexão, cenas e mapa de alternância automática. No OBS, habilite o servidor em Ferramentas → Configurações do servidor WebSocket. Use a senha e a porta mostradas ali.
- **Visual e áudio:** temas Neon/Vidro lilás, prévia, arrastar Kiara, números, brilho, componentes e música local MP3/WAV/OGG. Aplicar altera a live; a prévia fica silenciosa. Mídias autorizadas são fornecidas pelo operador.
- **Fontes e histórico:** disponibilidade, conferências, publicações e auditoria.
- **Instalação e sistema:** orientações, backup e consulta de atualização.

## Regras dos palpites
Datas e horários não são apostas. Grupo é uma modalidade distinta de dezena. “Milhares e/com centena” produz também os três últimos algarismos, marcados como derivados. Duplas de passe usam grupos nesta versão; confira essa modalidade na revisão antes de registrar. O arquivo precisa de rótulos compreensíveis; PDF escaneado sem texto ainda exige OCR prévio.

BINGO exige confirmação publicada: milhar/centena/dezena/grupo no primeiro prêmio; combinações precisam conter o primeiro e os outros componentes entre os cinco primeiros. Palpite registrado após confirmação é consulta, sem acerto retroativo. A posição 7 do resultado pode ser centena, sem inventar zero inicial.

## Limites verificados
Os testes locais de voz e OCR são reais sobre amostras controladas; não homologam a qualidade dos canais ao vivo. A conexão OBS foi exercitada por HTTP com servidor WebSocket v5 simulado; o OBS do seu Windows precisa do teste local. A senha digitada não é gravada: reabra a conexão após reiniciar o programa. Captura independente de vários canais sem compartilhamento do navegador ainda não foi implementada.

O editor cobre composição, posição da Kiara, escala dos números e componentes; não substitui um editor livre de todos os quadros/animais. A biblioteca depende de codecs aceitos pelo navegador. O controle contra áudio duplicado cobre abas do mesmo perfil; a prévia administrativa fica muda.
