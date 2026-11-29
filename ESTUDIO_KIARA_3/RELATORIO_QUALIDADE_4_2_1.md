# Qualidade e continuidade — Palpites Hoje da Kiara 4.2.1

## Base e comparação antes de alterar
GitHub consultado pelo plugin:main `b7c0a67308d61b45f2e04a8604be672972421e2a`,V7/4.2.0,sem release posterior e sem branch adicional naquele momento. O código correspondia ao pacote público antes das correções. Suíte inicial:157 testes,156 aprovados e1 exclusivoWindows ignorado; dez cenários da saída pública.

Comparação com seis linhas locais antigas (`CONSOLIDACAO`,`FONTES`,`ATUALIZACOES`,`ATRASADOS`,`CONCLUSAO_PALPITES`,`KIARA_V4`):os seis módulos editor/layout,áudio,OBS,recuperação,cópia portátil e editorJS são idênticos entre essas cópias. Não havia seis avanços diferentes a reconstruir. As capacidades úteis continuam registradas abaixo para adaptação na base existente.

## Defeitos reproduzidos e corrigidos
| Fluxo existente | Falha demonstrada na 4.2.0 | Correção pontual |
|---|---|---|
| BINGO | Após confirmação,conflito apagava confirmed_at; cadastro/edição posterior podia virar BINGO na reconfirmação | Elegibilidade considera o histórico já registrado,inclusive confirmação com publicação desligada |
| Parser | Ternos explicitamente rotulados com barras podiam sumir como datas | Contexto da modalidade preservado; datas administrativas continuam descartadas |
| Esperar | Às10h55,Rio11h já na janelaT−10 era ignorado e aparecia Look11h20 | Contagem usa a extração futura mais próxima,não apenas o campo next das extrações fora da janela |
| OBS automático | Reiniciar OBS na mesma fase deixava cena errada e estado antigo “ok” | Conferência da cena real a cada10s no automático,com reconexão/correção; modo manual e desconectado respeitados |
| OBS legado | URL local com uma barra final,aceita antes,impedia inicialização | Canonicalização da raiz local; caminhos,parâmetros,credenciais na URL e hosts remotos continuam recusados |
| Emergência sonora | Música continuava e um efeitoBINGO iniciado permanecia tocando | Pausa imediata,mídias mudas,efeitos bloqueados e retomada controlada; corridas de autoplay/desbloqueio testadas |
| Backup | Duas cópias no mesmo segundo sobrescreviam a anterior | Nome único,criação exclusiva e rotação por criação do arquivo; cópia recém-feita preservada |
| Instalação | Falha ao ativar ponteiro deixava código novo apesar do erro | Ativação participa do rollback,código anterior volta e dados particulares permanecem |
| Atualização | assets particulares e vinhetas/som personalizados podiam se perder | Preservação dessas pastas junto com banco,configuração e modelos; mídias de programa com nomes novos entram quando ausentes |

Oito arquivos operacionais corrigidos:instalador,backup,OBS,palpites,servidor,liveJS,produçãoJS e atualizador. Metadados e referências de cache acompanham a versão. Não foram reconstruídos painel,composições,núcleo de resultados,banco,coletores,agenda ou captura.

## Evidência desta fase
- Antes/depois:regressões novas falharam na reprodução e passaram após as correções.
- Execução local final:179 testes,178 aprovados e1 exclusivoWindows ignorado. Motores locaisOCR/Whisper disponíveis; a amostra de voz é controlada,não um sorteio real.
- Dez cenáriosNode da saída pública aprovados.
- Chromium real:espera mostra a extração mais próxima;música é pausada ao clicar emergência e retoma após liberar;nove áreas permanecem separadas;sem errosJavaScript.
- Revisão independente dos fluxos alterados e comparação com pacoteV7.
- A validação nativaWindows,publicação e teste remoto do atualizador serão registrados na conclusão abaixo.

## Recursos existentes para aproveitar nas próximas fases
| Capacidade antiga | Arquivos de referência | Limitação atual e próximo passo |
|---|---|---|
| Editor por cena com geometria,fontes,cores e redimensionamento | layout.py e web/editor.js da linha CONCLUSAO_PALPITES | Adaptar controles ao editor atual; não substituir seu núcleo |
| Restauração validada,cópia preventiva e cópia portátil | recovery.py e portable_backup.py | Integrar assistente de restauração no painel existente |
| Criar/conferir FonteNavegador e enquadramento/áudioOBS | obs_bridge.py | Reaproveitar operações no clienteOBS atual |
| Validar decodificação,duração e codec de música | audio_media.py | Hoje a importação valida assinatura e o navegador verifica reprodução; arquivos truncados podem entrar no catálogo. Reavaliar motor disponível,sem impor dependência externa arbitrária nesta correção |

## Limites preservados
Não foi demonstrada precisão ou latência em canais reais. OBS simulado não equivale ao OBS do operador. Compartilhamento autorizado de uma aba continua necessário para captura atual; monitoramento independente de várias lives não foi implementado nesta fase. Editor livre completo e mídias artísticas finais continuam pendentes. Os testes não representam conclusão dos163 requisitos.

## Transição do atualizador antigo
A correção de preservação pertence ao código4.2.1. Ela não muda retroativamente o atualizador4.2.0 já instalado. Para preservar mídias personalizadas nesta primeira transição, recomenda-se o instalador novo sobre a instalação padrão existente,com programa fechado. Instalações portáteis exigem conservar/copiar os dados da pasta emuso; não foi adicionada descoberta indiscriminada de bancos.
