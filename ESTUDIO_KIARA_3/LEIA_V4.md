# Palpites Hoje da Kiara 4.1.1

Leia CONTINUIDADE_4_1_1.md para mudanças e limitações verificadas.

## Atualizar sem perder dados

Feche o programa e execute ATUALIZAR_KIARA_3.bat na pasta atual. Depois abra INICIAR_KIARA_3.bat na NOVA pasta ESTUDIO_KIARA_3_V6. O nome técnico V5 é a sequência do atualizador; a versão é 4.1.1. Banco, configuração, artes e modelos locais são preservados. Feche a instância antiga antes de iniciar a nova.

Instalação nova: extraia o pacote completo em pasta separada e abra INICIAR_KIARA_3.bat. Na primeira abertura poderá ser instalado o leitor PDF pypdf.

Painel: http://127.0.0.1:8790/painel. OBS: http://127.0.0.1:8790/live?v=4.1.1, 1920 × 1080.

## Sete prêmios

Rio e Look consultam dois portais e conferem cada posição. O sétimo pode vir com três dígitos; isso é a centena publicada e não deve receber zero inventado. Se faltarem posições nas fontes ou houver conflito, o programa indica o estado em vez de criar números. Uma captura de voz/OCR pode antecipar posições como PROVISÓRIO; os sites confirmam/corrigem depois.

## Palpites e BINGO

Na aba Palpites e captura, escolha a extração, importe PDF de texto ou cole suas análises, leia e revise. Clique Registrar palpites revisados. A conferência subsequente é automática. Marque Mostrar meus palpites para exibir na transmissão. O BINGO usa resultados confirmados/publicados e exige presença no primeiro prêmio; não acerta retroativamente palpites registrados depois. PDF escaneado sem camada de texto ainda não é lido por este importador. Grupos em duplas/ternos não são tratados como dezenas.

## Captura autônoma por voz/OCR

Execute INSTALAR_CAPTURA.bat por duplo clique: prepara Python3.12x64 compatível, dependências e modelo de voz. Não usa o Python3.15t incompatível. Na mesma aba, escolha um dos quatro canais indicados e clique Abrir transmissões do canal. Abra a live ativa; selecione uma extração vigente de hoje, identifique a origem e use Compartilhar aba/janela. Habilite áudio da aba no seletor do navegador para usar voz. Ajuste o recorte percentual para a área dos números. Depois de iniciada, a captura processa trechos/quadros continuamente e pode seguir a próxima extração da mesma modalidade no mesmo dia. A confirmação dos sites permanece independente.

A leitura exige posição explícita e quantidade de dígitos válida; leituras ambíguas são recusadas. Ela não adivinha números nem a loteria pelo contexto. Esta é integração experimental: testar seu canal/fonte em ensaio antes do uso real. A seleção da aba e permissão do sistema não podem ser feitas silenciosamente pelo programa. A captura para se fechar o painel; o coletor dos sites continua no servidor.

## Encerramento

Em Ao vivo, escolha Encerrada. A vinheta tem vídeo e trilha original em loop. Se o navegador bloquear áudio automático, use o controle de reprodução; no OBS habilite o áudio da fonte Navegador. Evite abrir a mesma live com som em duas fontes. O toque de BINGO também depende da permissão de áudio. A personagem ainda não possui animação facial natural.

## Correção pontual 4.1.1

A mesa duplicada foi removida; a entrada avançada e a conferência manual foram preservadas. Captura e programa usam o mesmo ambiente dedicado CPython3.12x64, separado do Python do Windows. O instalador registra o erro detalhado em dados/instalacao_captura.log. Há atalhos dos quatro canais indicados; a captura continua funcionando por prêmio, antes da lista completa.
