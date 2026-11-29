# Palpites Hoje da Kiara 4.2.1 — correções de qualidade
Atualização da 4.2.0 mantendo o painel e os recursos existentes.

Corrigidos:BINGO retroativo em reconfirmação; ternos com barras; contagem da espera; recuperação da cenaOBS e configuração antiga com barra final; silêncio na emergência; colisão debackup; rollback da instalação e preservação de mídias particulares.

Para esta transição, quem já instalou a4.2 com atalhos deve fechar o programa, extrair o pacote completo4.2.1 e executar INSTALAR_KIARA.bat. O instalador novo preserva os dados e mídias da instalação padrão já existente. O atualizador antigo4.2.0 ainda não contém a correção de preservação de vinhetas; não o use nesta transição se personalizou assets/ ou static/media. O atualizador4.2.1 preservará essas pastas nas próximas versões. Em instalação portátil, mantenha sua pasta anterior e transfira dados,configuração,artes,modelos e mídias particulares antes de iniciar a nova pasta; o instalador não adivinha bancos espalhados pelo computador.
Para instalar do pacote completo: extraia e execute INSTALAR_KIARA.bat. Para preparar voz/OCR: INSTALAR_CAPTURA.bat. Painel: http://127.0.0.1:8790/painel; OBS: http://127.0.0.1:8790/live?v=4.2.1 em 1920×1080.

O relatórioRELATORIO_QUALIDADE_4_2_1.md descreve comparação, testes e limites. Precisão/latência em canais reais,editor livre e restauração assistida ainda exigem trabalho específico; esta atualização não declara todos os requisitos concluídos.

No controle automático, a cena real do OBS é conferida periodicamente. Para manter uma escolha manual, selecione a cena pela central; use Retomar cenas automáticas quando quiser devolver o controle ao programa. A senha continua somente na sessão.
