# Instalação da REAL-26

## Carteira nativa no Windows

Para instalar e usar a carteira na testnet, siga o [guia da REAL-26](doc/real26/uso.md). O instalador inclui o nó nativo e o minerador.

## Nó da testnet no Ubuntu 24.04 x86_64

Baixe o pacote Ubuntu na [release da testnet v3](https://github.com/real-26-project/real26/releases) e [verifique o download](README.md#verificação-dos-downloads-da-real-26). As versões da testnet v2 usam outra cadeia. Tenha a biblioteca de execução `libsqlite3-0` instalada. Depois, extraia o pacote e entre no diretório de extração.

Use uma pasta de dados própria para o nó. O exemplo abaixo usa a lista de pares publicada no repositório. Copie o endereço atual do [arquivo de pares iniciais](carteira-desktop/pares-testnet.txt) para a variável `PAR`.

```bash
PAR=18.119.28.41:29838
DADOS="$HOME/.real26-testnet-v3"
mkdir -p "$DADOS"

./real26d -testnet4 -real26test -real26testrefs -real26testasert \
  -noconf -datadir="$DADOS" -addnode="$PAR" -listen=0 \
  -rpcbind=127.0.0.1 -rpcport=29837 -disablewallet=1 -daemon

./real26-cli -testnet4 -real26test -real26testrefs -real26testasert \
  -noconf -datadir="$DADOS" -rpcport=29837 -rpcwait getblockchaininfo

./real26-cli -testnet4 -real26test -real26testrefs -real26testasert \
  -noconf -datadir="$DADOS" -rpcport=29837 stop
```

O pacote também inclui `real26-testnet.service` para implantação como serviço. Para aceitar conexões de outros nós, use a porta **P2P TCP 29838**. Mantenha a porta **RPC 29837** restrita ao loopback e autenticada pelo cookie.

## Operar um nó público da testnet

Um nó público pode sincronizar e retransmitir blocos e transações com a carteira desativada. Use um servidor que aceite conexões externas na porta **P2P TCP 29838**. No comando da seção anterior, use `-listen=1` e mantenha `-disablewallet=1`. Libere a porta P2P no firewall do servidor e do provedor. Mantenha a porta RPC **29837** acessível apenas localmente.

Depois que o nó sincronizar, confira a altura e o hash do último bloco com `getblockchaininfo`. A partir de outra conexão de internet, abra **Adicionar nó** na carteira, informe `host:29838` ou `[IPv6]:29838` e confirme que a conexão P2P foi estabelecida. Envie ao projeto apenas o endereço público e a família de rede testada (IPv4 ou IPv6). O teste dispensa credenciais do servidor e palavras de recuperação.

A lista de pares iniciais deve incluir apenas endereços estáveis, com conexão P2P e sincronização verificadas externamente. Prefira operadores e provedores independentes. A validação final usa uma instalação limpa e simula a indisponibilidade dos pares iniciais no próprio cliente, mantendo os servidores públicos em funcionamento.

[Integração para depósitos e saques na testnet](doc/real26/integracao.md).

## Compile e teste

- [Compilação e verificação da REAL-26 no Linux](README.pt-BR.md#compilação-e-verificação)
- [Dependência ML-DSA-65](README.pt-BR.md#dependência-ml-dsa-65)
- [Compilação e empacotamento da carteira Windows](README.pt-BR.md#compilar-e-empacotar-a-edição-nativa)

Após compilar com ML-DSA-65 e com o limite normal de peso, rode as nove suítes funcionais da REAL-26 a partir da raiz do repositório.

```bash
bash experimentos/verificar-candidata.sh build
```

Para validar a edição nativa, use no Windows `python carteira-desktop/testar_windows.py --binarios DIRETORIO_DOS_EXECUTAVEIS`.

## Gere o pacote Ubuntu

Depois de compilar o nó e conferir a suíte da REAL-26, gere o pacote com o serviço, os avisos de licença e o SHA-256.

```bash
python3 contrib/real26/gerar_pacote_ubuntu.py --binarios build/bin \
  --saida releases/REAL-26-No-Testnet-Ubuntu-24.04-x86_64.tar.gz
```

A automação [REAL-26](.github/workflows/real26.yml) executa as nove suítes com ML-DSA-65 e valida o pacote no Ubuntu 24.04. As execuções publicam o relatório de testes e o pacote de validação como artefatos do GitHub Actions.
