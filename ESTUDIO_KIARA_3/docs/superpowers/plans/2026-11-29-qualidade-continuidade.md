# Qualidade e continuidade — 4.2.1

Objetivo: corrigir defeitos reproduzidos na4.2.0, sem reconstruir o painel ou núcleos.
Base:V7,55 arquivos,157 testes locais(156pass+1skipWindows),mainb7c0a67308d61b45f2e04a8604be672972421e2a.
Plugin:GitHub usado para AGENTS,LATEST,versões,publicação eCI. Uma branchmain,sem versão posterior à4.2.0; comparação adicional com linhas antigas locais.

## Achados e plano
- [x] Palpites/BINGO:guardar critério histórico de confirmação; conflito não torna elegível um registro posterior. predictions.py/test_predictions_eligibility.py.
- [x] Parser:ternos rotulados com barras não devem sumir como datas; datas sem contexto continuam ignoradas. predictions.py/testessemânticos.
- [x] Esperar:contagem deve usar a extração futura mais próxima,inclusive na janelaT−10; não usar apenas presentation.next que exclui extrações jáativas. live.js/testespera.
- [x] Instalação:falha ao promover ponteiro deve desfazer cópia do código. instalar_kiara.py/test_installer.py.
- [x] Atualização:preservar assets particulares e mídia substituída, além de banco/modelos/config. updater.py/test_updater.py.
- [x] Backup:duas cópias no mesmo segundo não podem se sobrescrever; rotação mantém a mais recente. backup.py/test_backup_collision.py.
- [x] OBS:automático deve conferir cena real e corrigir após reinício na mesma fase; mapa vazio ou modo manual não força cena. server.py/test_obs_recovery.py.
- [ ] Regressões+revisão:suíte completa,Node/navegador eCIWindows; pacote único4.2.1 sequência8,hash e atualização remota.

## Comparação com linhas anteriores
Editor antigo layout.py possui geometria/regiões,fontes ecores; não substituir o editor4.2 nem chamar parcial de concluído.
Recuperação antiga usa nomes únicos em backup; reaproveitar o princípio no backup atual.
Áudio antigo validava mídia comffprobe; atual aceita assinaturas e deixa decodificação ao navegador. Manter esse limite documentado,não impor motor externo nesta correção.

## Preservação
Não alterar resultado/ofonte/agenda/algoritmo de estatísticas; não refazer composição visual.
Não publicar artes,dados,credenciais,palpites ou modelos particulares.
Ensaios locais/servidorOBSsimulado não homologam transmissões reais.

Adicional comprovado:URLOBSlegadacomraiz/ normalizada; silênciodeemergência cobreBINGOjáativo e música/autoplay. Não alteradaapresentação visual.
