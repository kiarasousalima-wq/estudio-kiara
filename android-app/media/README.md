# Mídias originais (não publicadas)
Os arquivos fornecidos pelo titular devem ser incorporados em assets/kiara/espera.mp4 e assets/kiara/resultados.mp4, sem recompressão. Não fazer commit dos MP4, não usar APK antigo. Hashes SHA-256:
- espera: b8634829788c23a68c2277728bd99c7729653d9605e905ffee63aa4406a72e22
- resultados: 052026c1474204715add85e7e1f65404102a0fac505d1e1583ff5f109f9b61e2
O CI usa vídeos sintéticos de movimento, nunca distribui seu APK de ensaio. A montagem privada substitui os dois assets de ensaio e assina novamente com chave de distribuição controlada. Validar hashes, ausência de mídia de ensaio, zipalign e assinatura antes da entrega. Teste de emulador do CI prova reprodução dos fixtures, não execução dos originais.