# Mídias originais (não publicadas)
Os arquivos fornecidos pelo titular devem ser incorporados em assets/kiara/espera.mp4 e assets/kiara/resultados.mp4, sem recompressão. Não fazer commit dos MP4, não usar APK antigo. Hashes SHA-256:
- espera: b8634829788c23a68c2277728bd99c7729653d9605e905ffee63aa4406a72e22
- resultados: 052026c1474204715add85e7e1f65404102a0fac505d1e1583ff5f109f9b61e2
O CI usa mídias sintéticas, nunca distribui seu APK de ensaio. Para atualizar a versão 1.4, use `assemble_from_stable.py`: o script verifica SHA-256 da versão e do relatório, substitui todas as 31 mídias por bytes originais, mantém o código/manifesto da compilação, assina com a mesma chave, confere zipalign e assinatura V2/V3. Use os bytes da Library privada; não inclua mídias, chave ou senha no Git. A compilação no emulador prova reprodução dos fixtures, não execução física dos originais.
