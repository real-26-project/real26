# REAL-26

<img src="carteira-desktop/real26.png" alt="Símbolo da REAL-26" width="144">

A REAL-26 é um projeto brasileiro de moeda digital de código aberto. A **testnet piloto** é uma rede P2P da REAL-26, com assinaturas ML-DSA-65, ajuste de dificuldade ASERT e meta de cinco minutos por bloco. As moedas da testnet são de teste e não têm valor monetário.

## Teste no Windows

1. Baixe o instalador **Windows x64** na [release oficial da REAL-26](https://github.com/real-26-project/real26/releases) e [verifique o download](#verificação-dos-downloads-da-real-26).
2. Abra **REAL-26 Carteira Nativa**. O atalho abre na testnet v3 e a carteira tenta se conectar automaticamente ao nó inicial da REAL-26.
3. Crie uma carteira de teste ou escolha **Recuperar com 24 palavras**. Use **Receber** para copiar seu endereço, **Enviar** para fazer um pagamento de teste ou inicie a mineração na carteira.

A testnet v3 começa em uma cadeia nova e usa endereços que começam com `r26v1z`. Os saldos da v2 pertencem à cadeia anterior. A edição nativa roda diretamente no Windows.

## Documentação da REAL-26

[Code signing policy](doc/real26/assinatura.md) · [Privacidade da carteira Windows](doc/real26/privacidade.md)

- [Guia de uso da carteira e da testnet](doc/real26/uso.md)
- [Instalação do nó, compilação e testes](INSTALL.md)
- [Guia de integração para corretoras e serviços de pagamento](doc/real26/integracao.md)
- [Mapa do código da REAL-26](doc/real26/codigo.md)
- [Documentação técnica e compilação](README.pt-BR.md)
- [Como contribuir](CONTRIBUTING.md) · [Política de segurança](SECURITY.md)

## Verificação dos downloads da REAL-26

Na [release oficial](https://github.com/real-26-project/real26/releases), baixe `SHA256SUMS` e `SHA256SUMS.asc`. Obtenha a [chave pública da REAL-26](REAL-26-RELEASE-KEY.asc) e confirme que a impressão digital é `664C 4DC1 643E 5D81 1047 8725 40E7 32CF 8DE9 E30D`.

A chave mudou na v0.3.3. Para verificar a v0.3.2 e versões anteriores assinadas com a chave anterior, use a [chave histórica](doc/real26/REAL-26-RELEASE-KEY-v0.3.2.asc), com impressão digital `8BFA 04DE BE28 8B2B EBBD 3192 AA1B 07B0 3319 8941`.

```sh
gpg --show-keys --fingerprint REAL-26-RELEASE-KEY.asc
gpg --import REAL-26-RELEASE-KEY.asc
gpg --verify SHA256SUMS.asc SHA256SUMS
```

Compare o SHA-256 do download com o manifesto verificado. No PowerShell, use `Get-FileHash -Algorithm SHA256 CAMINHO_DO_ARQUIVO`. No Linux, use `sha256sum CAMINHO_DO_ARQUIVO`. O instalador Windows desta prévia ainda está sem assinatura Authenticode.

## Licença e origem

A REAL-26 deriva do Bitcoin Core 32.1. Consulte [COPYING](COPYING) para a licença MIT e os avisos de autoria, e [licenças do nó](licencas/) para os componentes incorporados.
