# Integração da REAL-26 para corretoras e serviços de pagamento

Este guia usa a **testnet v3**, com moedas de teste sem valor monetário. Ele descreve o que pode ser integrado e ensaiado com a prévia v0.3.1. Um serviço que opere com recursos reais deve aguardar a definição da rede principal, a auditoria e a revisão do seu próprio modelo de custódia e confirmações.

## 1. Instale e identifique o nó

Baixe o pacote Ubuntu x86_64 e o manifesto PGP na [prévia v0.3.1](https://github.com/real-26-project/real26/releases/tag/testnet-v0.3.1). Siga as [instruções de verificação](../../README.md#verificação-dos-downloads-da-real-26) e o [guia de instalação](../../INSTALL.md#nó-da-testnet-no-ubuntu-2404-x86_64).

Para este ensaio, execute o nó com suporte à carteira. Use o comando de instalação com `-disablewallet=0`, uma pasta de dados dedicada e histórico completo. Mantenha o RPC em `127.0.0.1:29837`, com autenticação por cookie. A porta pública entre nós é a **P2P TCP 29838**. Restrinja o acesso à pasta de dados e ao cookie ao usuário de serviço.

No diretório que contém os binários, ajuste `DADOS` para o caminho que você usou ao iniciar o nó.

```bash
DADOS="$HOME/.real26-testnet-v3"
rpc() {
  ./real26-cli -testnet4 -real26test -real26testrefs -real26testasert \
    -noconf -datadir="$DADOS" -rpcconnect=127.0.0.1 -rpcport=29837 "$@"
}
rpc getblockhash 0
rpc getblockchaininfo
rpc getpeerinfo
```

O gênese esperado é `0000002216374c79ebaf24f2070908062cbf05f69091c72e92acdd782f61efc7`. Os endereços desta rede começam com `r26v1z`. Confira o gênese ao iniciar a integração. Antes de creditar depósitos ou liberar saques, verifique se o nó terminou a sincronização, se tem pares ativos e se a ponta acompanha fontes independentes. Altura local igual à dos cabeçalhos ajuda a detectar atraso. Um nó isolado também pode reportar alturas iguais.

## 2. Prepare uma carteira de teste

Com uma carteira criada com 24 palavras no mesmo nó, carregue-a pelo RPC se necessário. A partir deste ponto, `CARTEIRA` identifica a carteira **deste nó**, não um arquivo de outra instalação.

```bash
CARTEIRA="integracao-teste"
rpc listwalletdir
rpc listwallets
# Use loadwallet apenas se o nome existir no diretório e ainda não estiver carregado.
rpc loadwallet "$CARTEIRA"
carteira() { rpc -rpcwallet="$CARTEIRA" "$@"; }
carteira getreal26recoverystate
carteira getreal26address
carteira getbalances
```

Um operador que faça todo o ensaio pelo terminal pode criar a carteira com `createwallet` e inicializar com `initreal26seed`. A entropia de inicialização são **32 bytes em hexadecimal**, derivados da frase pela implementação da REAL-26. Para ensaios descartáveis, gere entropia aleatória localmente. Para uma carteira que precise sobreviver ao ensaio, crie e guarde a frase pela interface, ou use a [codificação de recuperação do projeto](../../carteira-desktop/recuperacao.py). A senha é local e deve ser guardada separadamente da frase.

```bash
CARTEIRA="integracao-teste"
carteira() { rpc -rpcwallet="$CARTEIRA" "$@"; }
read -r -s -p 'Senha da carteira de teste: ' SENHA
printf '\n'
ENTROPIA=$(openssl rand -hex 32)
printf '%s\n' "$CARTEIRA" false false "$SENHA" | rpc -stdin createwallet
printf '%s\n' "$ENTROPIA" "$SENHA" false | carteira -stdin initreal26seed
unset ENTROPIA SENHA
```

Use `-stdin` para os segredos e mantenha desativado o rastreamento de comandos do shell. As 24 palavras e a entropia correspondente controlam os fundos. A v3 tem **16 endereços de recebimento e um de troco por carteira determinística**. O endereço principal pode ser consultado sem emitir outro. Para o ensaio, use endereços distintos para contas distintas e registre a associação antes de apresentar o endereço ao cliente. O conjunto finito de endereços precisa ser resolvido no desenho de uma integração em escala. Os exemplos permitem verificar o protocolo e a contabilidade em pequena escala.

```bash
read -r -s -p 'Senha da carteira: ' SENHA
printf '\n'
printf '%s\n' "$SENHA" | carteira -stdin getreal26address
unset SENHA
```

Após esgotar a reserva, a emissão pelo RPC retorna erro. Uma carteira recuperada conserva os endereços derivados, consultáveis com `listreal26addresses`. Use uma carteira com estado `concluida` para a operação. A recuperação da v3 ainda precisa dos blocos antigos para verificar os pagamentos.

## 3. Acompanhe depósitos e reorganizações

1. Guarde a rede, o endereço esperado, o identificador interno da conta e a altura de início do acompanhamento.
2. Consulte `listsinceblock` e persista `lastblock` como cursor. Processe os eventos e o cursor na mesma transação do seu banco. Os eventos podem reaparecer. Use **gênese, txid e vout** como chave de deduplicação.
3. Para cada entrada com categoria `receive`, confira o endereço e a saída específica em `gettransaction`. Valide o valor com aritmética decimal exata ou em unidades inteiras de `10⁻⁸` REAL-26.
4. Trate zero confirmações como pendente. Credite apenas após o número de confirmações definido pela sua política e confira se `blockhash` está na cadeia ativa. **Seis confirmações** servem como exemplo de ensaio, sem equivaler a uma recomendação de produção.
5. Reavalie eventos em `removed` e depósitos cujo bloco deixou a cadeia ativa. Uma transação pode voltar à mempool, ser confirmada em outro bloco ou ficar em conflito. Atualize o estado e aplique a política de estorno ou bloqueio do saldo. A ausência em `gettxout`, sozinha, também pode indicar que a saída foi gasta.

```bash
CURSOR=$(rpc getblockhash 0)
carteira -named listsinceblock blockhash="$CURSOR" target_confirmations=1 include_removed=true
carteira gettransaction "$TXID"
rpc getblockheader "$BLOCO"
```

Nos exemplos, `TXID` e `BLOCO` são os identificadores extraídos dos eventos. O parâmetro `target_confirmations` muda a posição do **cursor retornado**. Filtre a elegibilidade do depósito pelo campo `confirmations` da transação. O campo `confirmations` de `getblockheader` também ajuda a detectar um bloco fora da cadeia ativa.

## 4. Envie e reconcilie saques

Separe a carteira que contém os fundos de saque. Verifique o endereço com `validateaddress`, confira o prefixo da rede e reserve o pedido no sistema antes de enviar. A taxa total precisa ser definida pelo serviço. Os valores abaixo são de teste e podem precisar de ajuste conforme a política da mempool.

```bash
rpc validateaddress "$DESTINO"
read -r -s -p 'Senha da carteira de saques: ' SENHA
printf '\n'
printf '%s\n' "$DESTINO" 1.00000000 0.00010000 "$SENHA" |
  carteira -stdin sendreal26
unset SENHA
carteira gettransaction "$TXID"
```

O RPC retorna o `txid` após a submissão. Guarde esse identificador junto ao pedido, acompanhe as confirmações e reconcilie cada saída pelo par `txid:vout`. Para um lote, `sendreal26many` recebe um objeto JSON de endereços e valores, seguido da taxa total e da senha. Use um endereço por chave JSON e reconcilie as saídas individualmente.

O RPC de saque **não recebe um identificador de idempotência**. Se o cliente perder a resposta, a transação pode ter sido enviada. Coloque o pedido em revisão, confira o histórico da carteira e os dados da transação e só reenvie depois de resolver a ambiguidade. Serializar os pedidos por carteira simplifica a reconciliação. Mantenha um procedimento operacional para diferenciar dois saques de mesmo valor ao mesmo endereço.

### Confirmação e maturação

Um pagamento comum pode aparecer com uma confirmação no primeiro bloco que o contém. A **recompensa de mineração** é um tipo de saída separado. Na v3, a regra de consenso permite gastar uma recompensa do bloco `H` em um bloco na altura `H + 100` ou posterior. A seleção de moedas da carteira exige **101 confirmações** da recompensa antes de selecioná-la automaticamente. Exiba esse saldo à parte e mantenha sua política de confirmações para depósitos comuns.

## 5. Valide antes de operar

Use a v3 pública para observar sincronização e transações normais. Faça testes de reorganização em laboratório, com nós e dados descartáveis. A [suíte da REAL-26](../../INSTALL.md#compile-e-teste) inclui os [testes de pagamento e reorganização](../../test/functional/feature_real26_testnet.py).

- Conecte um nó novo e confira gênese, pares e ponta antes de registrar depósitos.
- Confirme o mesmo depósito em dois nós. Reprocesse o cursor e confira que o valor é creditado uma única vez.
- Em laboratório, mova um depósito confirmado para fora da cadeia ativa, confira o evento em `removed` e verifique a reconciliação quando ele voltar a confirmar.
- Envie um saque simples e um lote de teste. Interrompa o cliente no momento da resposta e revise o pedido antes de qualquer reenvio.
- Separe uma recompensa imatura, confirme que ela fica fora da seleção de moedas e repita após a maturação.
- Restaure uma carteira a partir da frase em um nó com histórico completo e confira que consegue gastar o saldo recuperado.

Para a rede principal, ainda será preciso publicar o gênese, os identificadores, os parâmetros finais de consenso, os binários verificados e o procedimento de atualização. O integrador também precisa definir sua política de confirmações, recuperação, limites de saque, custódia e resposta a reorganizações. A v3 fornece um ambiente para testar esses processos.
