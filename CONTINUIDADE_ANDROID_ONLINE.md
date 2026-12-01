# Continuidade oficial — Android online independente
Data: 01/12/2026. Escopo autorizado: iniciar por interface e conexão, com rastro persistente para novas conversas. 
## Decisões vigentes
- Novo projeto Android independente, sem reutilização de código, APKs, builds ou backups Android anteriores. Referência visual/funcional: interface do PC, não antigos APKs. Base desktop somente leitura: main 9cc2940e4b48429b06a94dacdff42a93aff330f8.
- Interface adaptada a celular, cores e identidade Kiara, navegação e telas de resultados/histórico; personagem original se mídia autorizada disponível. Não simular dados reais.
- Conexão como app convencional: abrir e funcionar por internet Wi-Fi ou móvel; endereço HTTPS do serviço integrado, sem configuração de IP, pareamento, PC ligado, Tailscale ou ponte LAN como dependência. A instrução anterior de Wi-Fi exclusivamente local foi substituída explicitamente pelo titular.
- OBS fora desta primeira fase, integração somente no final se autorizada. Não alterar desktop, main ou releases existentes.
- Avaliar frameworks/componentes públicos maduros com licenças compatíveis antes de desenvolver. Não reconstruir soluções prontas desnecessariamente.
## Fontes verificadas
- GitHub https://github.com/kiarasousalima-wq/estudio-kiara: homepage null, has_pages false; main intacta. README descreve canal de distribuição das releases, não hospedagem de backend.
- Página https://chatgpt.com/space/page_ac84854f1d488191966f946a6e376563 consultada: Estúdio Kiara V2 — canal online ativo é atualizador de releases; banco e mídias pessoais não publicados. Não comprova aplicativo online independente.
- Interface PC examinada: ESTUDIO_KIARA_3/kiara3/static/painel.html, central.css, live.html. Paleta rosa claro, magenta, dourado; navegação lateral e prévia separada. Servidor main limitado a loopback 127.0.0.1. Nenhuma URL pública de backend confirmada.
## Estado real
Branch android/interface-pc criada a partir de main. Até esta etapa apenas consulta de fontes e registro, sem novo código Android, APK, implantação, conexão funcional ou aprovação. Não entregar interface desconectada como produto final.
## Próxima ação
Identificar o projeto online específico mencionado pelo titular (URL ou referência exata, caso seja diferente da V2); verificar interface e funcionalidade acessíveis. Selecionar infraestrutura online autorizada e contrato de leitura público/privado seguro conforme escopo. Implementar interface Android independente e conexão HTTPS automática, testar abertura limpa sem parâmetros, perda/retorno de rede, dados válidos e erro sem inventar resultados. Não exigir ao usuário múltiplas instalações. Registrar evidências, commit, testes e limitações antes de qualquer entrega.
## Protocolo de retomada
Ler este arquivo antes de retomar. Atualizar a cada mudança validada, distinguindo decisão, código, compilação, teste, implantação e aprovação. Preservar a decisão de zero reaproveitamento Android registrada na branch antiga em DIRETRIZ_ANDROID_NOVO.md. Não executar tarefas paralelas OBS/desktop.
