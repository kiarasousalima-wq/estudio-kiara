# Palpites Hoje da Kiara 4.0.1

Esta versão continua a base 3.0.6, com coleta Rio/Look em duas fontes, mesa de
resultados progressivos, agenda, TOP 5, OBS, supervisor e backup. A interface
pública usa rosa, magenta e dourado. A Federal aparece quando selecionada ou
quando é a extração ativa, sem quadro fixo no rodapé.

## Telas

Na central, em **Ao vivo > Tela da transmissão**, escolha:

- **Automático**: conserva a escolha da apresentação pela agenda e pelos
  resultados, como na 3.0.6. O foco Rio/Look/Federal é um controle separado.
- **Esperar**: mostra somente a apresentação de espera, com a próxima
  extração, quando houver. Os números ficam fora dessa tela.
- **Resultados**: mantém Rio e Look nas colunas e mostra o resultado publicado
  mais recente de cada um, mesmo se nenhuma extração tiver ocorrido hoje.
  Cada coluna mostra a data original. Resultados mais antigos alternam com o
  último a cada 15 segundos; durante a espera de uma nova extração, a rotação
  pausa no mais recente. A escolha Federal continua disponível.

A pausa de emergência sempre prevalece. Conflitos, publicações retiradas e
resultados ainda não publicados não entram no histórico da live. O TOP 5 só
mostra dados externos válidos ou histórico local suficiente; não inventa
estatísticas.

## Instalação e atualização

Para uma instalação inicial, use o pacote pessoal com as artes e execute
`INICIAR_KIARA_3.bat` no Windows. O painel abre em
`http://127.0.0.1:8790/painel`; a fonte OBS usa `/live` em 1920 × 1080.

Para atualizar a versão 3 já instalada, feche o programa e use
`ATUALIZAR_KIARA_3.bat` após a publicação do pacote V4 no canal online.
A atualização instala uma pasta nova e preserva banco, artes e `config.json`.
Não copie um banco da versão 2 para esta implementação.

## Limites ainda em aberto

A captura ao vivo do YouTube e uma segunda fonte automática para a Federal
não estão comprovadas. Os resultados anunciados pelo operador aparecem
imediatamente como provisórios, e os sites corrigem os cinco primeiros após
concordância. Falta medir a latência real durante extrações novas e testar
longamente no Windows com OBS e transmissão privada. As animações individuais
da personagem e dos 25 bichos ainda exigem artes animadas. A V4 preserva as
proteções de fonte e não promete números antes de existirem em uma fonte.

## Correção 4.0.1

A central agora coloca as três telas em uma faixa magenta e dourada de destaque, mostra os últimos resultados conferidos para acesso rápido e separa a direção da tela do foco das loterias. A versão dos arquivos CSS/JS foi alterada e o servidor impede cache antigo. Após instalar, feche as abas anteriores e abra novamente `http://127.0.0.1:8790/painel`. Se o OBS mantiver a página antiga, atualize a fonte Navegador com `/live?v=4.0.1`.
