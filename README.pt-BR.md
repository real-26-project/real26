# Documentação técnica da REAL-26

A testnet v3 usa ML-DSA-65 para assinatura de transações, SHA-256 duplo para prova de trabalho e ASERT com meta de cinco minutos por bloco. Veja a [instalação da testnet](INSTALL.md), o [guia da carteira](doc/real26/uso.md), o [mapa do código](doc/real26/codigo.md) e a [revisão dos parâmetros de lançamento](doc/real26/revisao-lancamento.md).

Os procedimentos de laboratório e os resultados de medições anteriores estão no [registro técnico da v0.3.2](https://github.com/real-26-project/real26/blob/testnet-v0.3.2/README.pt-BR.md).

## Carteira desktop para a testnet v3

A carteira nativa usa Python com Tk, inicia o nó local quando necessário e verifica o hash do gênese antes de acessar a carteira. O RPC usa autenticação por cookie e fica no endereço local `127.0.0.1:29837`.

### Instalador Windows x64

Baixe o instalador **Windows x64** na [página de versões da REAL-26](https://github.com/real-26-project/real26/releases) e [verifique o download](README.md#verificação-dos-downloads-da-real-26). A instalação inclui Python com Tk, o minerador e os executáveis nativos. O atalho **REAL-26 Carteira Nativa** abre na testnet v3 e tenta conectar automaticamente ao nó inicial. A cadeia e as carteiras ficam em `%LOCALAPPDATA%\REAL-26\No-testnet-ASERT-v3`. A desinstalação preserva esses dados.

### Compilar e empacotar a edição nativa

Use Linux com MinGW-w64 POSIX, CMake e Ninja. Mantenha a árvore de fontes em um sistema de arquivos Linux e confira a revisão da liboqs indicada na seção de dependências. Ajuste `liboqs` para apontar à cópia dessa dependência. [Guia de compilação para Windows do Bitcoin Core](doc/build-windows.md)

```bash
make -C depends HOST=x86_64-w64-mingw32 NO_QT=1 NO_ZMQ=1 -j 8
cmake -S liboqs -B build-oqs-windows -G Ninja \
  -DCMAKE_SYSTEM_NAME=Windows -DCMAKE_SYSTEM_PROCESSOR=x86_64 \
  -DCMAKE_C_COMPILER=x86_64-w64-mingw32-gcc-posix -DCMAKE_BUILD_TYPE=Release \
  -DOQS_USE_OPENSSL=OFF -DOQS_BUILD_ONLY_LIB=ON -DOQS_MINIMAL_BUILD=SIG_ml_dsa_65 \
  -DCMAKE_INSTALL_PREFIX="$PWD/build-oqs-windows/install"
cmake --build build-oqs-windows -j 5
cmake --install build-oqs-windows
cmake -S . -B build-native -G Ninja \
  --toolchain depends/x86_64-w64-mingw32/toolchain.cmake \
  -DBUILD_GUI=OFF -DBUILD_TESTS=OFF -DREAL26_EXPERIMENTAL_MLDSA65=ON \
  -Dliboqs_DIR="$PWD/build-oqs-windows/install/lib/cmake/liboqs" \
  -DCMAKE_BUILD_TYPE=RelWithDebInfo -DCMAKE_EXE_LINKER_FLAGS=-static
cmake --build build-native --target bitcoind bitcoin-cli -j 7
```

No Windows, use Python x64 com Tcl/Tk e o NSIS. Passe a pasta com `bitcoind.exe` e `bitcoin-cli.exe` ao gerador. O instalador distribui os binários como `real26d.exe` e `real26-cli.exe` e grava o instalador e seu SHA-256 em `releases`.

```powershell
python carteira-desktop/testar_windows.py --binarios 'C:\compilacao\bin'
python carteira-desktop/gerar_instalador.py --binarios 'C:\compilacao\bin' --makensis 'C:\Program Files (x86)\NSIS\makensis.exe'
```

O teste usa perfis temporários, bloqueia chamadas ao WSL e verifica pagamentos, recuperação por 24 palavras após interrupção, leitura de backups legados e conexão da testnet entre dois nós.

### Executar a partir do código-fonte

```powershell
python carteira-desktop/carteira.py --testnet --binarios 'C:\compilacao\bin'
```

As novas carteiras derivam as chaves das 24 palavras e usam uma senha local de pelo menos 12 caracteres. Use **Sair da carteira** antes de abrir outra. Ao enviar, confira o endereço `r26v1z`, o valor e a taxa estimada. A senha passa pela entrada padrão do cliente RPC. O envio autoriza a operação sem desbloquear a carteira para outras chamadas RPC.

A tela de atividades começa com as 50 operações mais recentes. Use **Carregar anteriores** para expandir a lista. O [guia de uso](doc/real26/uso.md) explica criação, recuperação e mineração. Para executar outro nó local de teste, use uma pasta diferente com `--datadir` e uma porta RPC diferente com `--rpcport`.

### Perfil legado no WSL

Para abrir o perfil existente da edição anterior pelo código-fonte, execute `python carteira-desktop/carteira.py --wsl`. Esse modo usa a distribuição `REAL26-Dev`, a conta restrita `real26-wallet`, os dados em `/var/lib/real26-wallet/no` e a porta 29797. Para preparar a conta de serviço, execute a partir da raiz do projeto:

```powershell
Get-Content carteira-desktop/preparar_wsl.py -Raw | wsl -d REAL26-Dev -u root --exec python3 -
```

Se a carteira já foi usada no perfil antigo, pare a mineração e feche a janela. Encerre o nó anterior e copie a carteira e a cadeia para o perfil protegido:

```powershell
wsl -d REAL26-Dev -u root --exec /opt/real26/build/bin/bitcoin-cli -testnet4 -real26test -real26testrefs -real26ensaio -datadir=/var/lib/real26-desktop -rpcport=29797 stop
Get-Content carteira-desktop/preparar_wsl.py -Raw | wsl -d REAL26-Dev -u root --exec python3 - --migrar
```

A cópia exige o bloqueio exclusivo do perfil, preserva o original e recusa substituir um destino existente. Reabra a carteira depois da confirmação da cópia. O perfil protegido usa permissões restritas de leitura e gravação no WSL. Mantenha um backup criptografado e sua senha antes de migrar.

Esta seção se refere ao perfil de ensaio legado. As carteiras antigas que usam chaves aleatórias dependem do arquivo de backup e da senha original. A recuperação por 24 palavras da v3 se aplica às carteiras criadas com frase.

### Mineração por CPU ou GPU na carteira

O painel **Mineração** permite escolher **CPU**, **GPU** ou **Automático** antes de iniciar. Em CPU, cada thread selecionada usa um processo de busca. Em GPU, a carteira usa OpenCL. O modo automático verifica a GPU e passa para CPU caso ela falhe na inicialização. A carteira só começa a minerar ao clicar em **Iniciar**. Use **Encerrar** antes de trocar de modo. O painel mostra o dispositivo em uso, a taxa de hashes e quantos blocos foram aceitos na sessão.

Os dois modos usam o alvo informado pelo nó. A GPU filtra pelo prefixo do alvo, e a CPU confere o hash completo antes da submissão. O bloco parte do modelo do nó, inclui as transações selecionadas por ele e é submetido via `submitblock`. As recompensas aparecem em **Recompensas a amadurecer**. Ao fechar a carteira, a busca é encerrada.

## Compilação e verificação

Use Ubuntu 24.04 com as dependências do [guia de compilação para Unix](doc/build-unix.md). Execute os comandos a partir da raiz do repositório.

Com a liboqs instalada conforme a seção abaixo e o pacote `libssl-dev` disponível no Ubuntu, compile os executáveis de linha de comando no Linux e rode o teste funcional:

```bash
cmake -S . -B build -G Ninja -DBUILD_GUI=OFF -DENABLE_IPC=OFF -DWITH_ZMQ=OFF \
  -DCMAKE_BUILD_TYPE=Debug -DCMAKE_CXX_FLAGS_DEBUG=-g0 -DCMAKE_C_FLAGS_DEBUG=-g0 \
  -DREAL26_EXPERIMENTAL_MLDSA65=ON -Dliboqs_DIR="$PWD/liboqs/mldsa65/lib/cmake/liboqs"
cmake --build build --target bitcoind bitcoin-cli real26_mldsa65_sign_test -j 4
bash experimentos/verificar-candidata.sh build
```

O teste parte de dois nós no gênese da REAL-26 e de um nó no regtest do Bitcoin. Exige que os nós REAL-26 sincronizem três blocos e verifica que o nó Bitcoin rejeita o endereço, o bloco e a identificação P2P da REAL-26. No mesmo teste, os nós aceitam e confirmam um gasto ML-DSA-65 válido. Um nó também recebe diretamente um bloco com o gasto adulterado e verifica sua rejeição pelo consenso.

## Dependência ML-DSA-65

A rede de desenvolvimento usa ML-DSA-65 nas saídas pós-quânticas, conforme [FIPS 204](https://csrc.nist.gov/pubs/fips/204/final). A implementação de desenvolvimento usa `mldsa-native` através da [liboqs 0.16.0](https://github.com/open-quantum-safe/liboqs/releases/tag/0.16.0), revisão `5a1a854b0dc9f2141bdc771c555ee60c37950183`, compilada apenas com esse algoritmo. A chave pública tem 1.952 bytes e a assinatura tem 3.309 bytes.

```bash
git clone --depth 1 --branch 0.16.0 https://github.com/open-quantum-safe/liboqs.git liboqs
test "$(git -C liboqs rev-parse HEAD)" = 5a1a854b0dc9f2141bdc771c555ee60c37950183
cmake -S liboqs -B liboqs/build-mldsa65 -G Ninja -DCMAKE_BUILD_TYPE=Release \
  -DOQS_USE_OPENSSL=OFF -DOQS_BUILD_ONLY_LIB=ON \
  -DOQS_MINIMAL_BUILD=SIG_ml_dsa_65 -DCMAKE_INSTALL_PREFIX="$PWD/liboqs/mldsa65"
cmake --build liboqs/build-mldsa65 -j 4
cmake --install liboqs/build-mldsa65
```

A testemunha da saída versão 2 inclui a assinatura e a chave pública. O compromisso da saída, o domínio da assinatura e o gênese são verificados na regra de gasto. Use uma nova carteira para a rede ML-DSA-65.
