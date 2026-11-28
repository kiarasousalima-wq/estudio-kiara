# Estúdio Kiara

Canal público de versões do Estúdio Kiara. O código está na pasta `ESTUDIO_KIARA/`; o ZIP para atualização está em `publicacao/`. Banco de dados, palpites, mídias pessoais, modelos de voz e credenciais não entram neste repositório.

A [página de entrega](https://chatgpt.com/space/page_ac84854f1d488191966f946a6e376563) contém o pacote pessoal, com os arquivos de mídia para a primeira instalação. O atualizador consulta as Releases públicas deste repositório, verifica SHA-256 e o manifesto interno e instala a versão seguinte em uma pasta separada, com o servidor parado.

A publicação de cada versão usa `publicacao/LATEST.json` e o fluxo `.github/workflows/publicar.yml`. Cada versão recebe a tag `kiara-vN` e o asset `ESTUDIO_KIARA_VN.zip`.
