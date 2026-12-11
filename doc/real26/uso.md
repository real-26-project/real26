# Use a carteira REAL-26

## Abra a testnet v3

1. Baixe o [instalador Windows x64 da prévia v0.3.2](https://github.com/real-26-project/real26/releases/tag/testnet-v0.3.2) e [verifique o download](../../README.md#verificação-dos-downloads-da-real-26).
2. Abra **REAL-26 Carteira Nativa** pelo atalho. A carteira abre na testnet v3 e tenta se conectar ao nó inicial.
3. Aguarde a conexão e a sincronização antes de recuperar o saldo ou minerar. Se já usa a v3, feche a carteira antes de atualizar. A v0.3.2 mantém a mesma rede e os saldos da v3.

No teste compartilhado, se precisar conectar a outro nó, escolha **Adicionar nó** e informe `host:29838`. Para IPv6, use `[IPv6]:29838`. Seu endereço IP fica visível aos pares com os quais você se conecta.

## Crie ou recupere uma carteira

Em **Criar carteira**, defina uma senha de pelo menos 12 caracteres, guarde as 24 palavras em ordem e confirme a frase. Use **Copiar 24 palavras** se preferir colar a frase em um local seguro. O Windows recebe a instrução para excluir a frase do histórico e da sincronização da área de transferência. Outros aplicativos ainda podem ler o conteúdo copiado. A carteira limpa a frase após um minuto se ela ainda estiver na área de transferência. Quem tiver as palavras poderá recuperar e gastar os fundos. A v0.3.2 cria 1.024 endereços de recebimento e um de troco. As carteiras já criadas na v0.3.1 conservam a reserva original de 16 endereços.

### Recuperação por frase

1. Clique em **Recuperar com 24 palavras**. Informe um novo nome e defina a senha local.
2. Digite ou cole as palavras na ordem original. A recuperação verifica os blocos e requer um nó com histórico completo.
3. Se a busca for interrompida, selecione a mesma carteira em **Abrir carteira** e informe sua senha. A interface pedirá a frase novamente se as chaves ainda não tiverem sido gravadas. Registros de endereços incompletos são recompostos ao abrir. O saldo fica em verificação até o fim da busca.

A interface oferece recuperação por frase. Carteiras de versões antigas criadas sem frase dependem do arquivo de backup, da senha original e da rede correspondente.

## Receba, envie e minere

- **Receber.** Informe a senha para gerar um novo endereço. Copie o endereço exibido e envie-o a alguém usando a mesma rede. Endereços da testnet compartilhada começam com `r26v1z`.
- **Enviar.** Informe o endereço e o valor. A carteira estima a taxa automaticamente. Confira os dados e confirme com sua senha. A confirmação chega quando um bloco inclui a transferência.
- **Enviar em lote (v0.3.3).** Em **Enviar → Enviar em lote**, informe um endereço e um valor por linha, separados por espaço. Confira a lista, o total e a taxa e confirme uma única transação com a senha da carteira. O lote exige pelo menos dois destinatários e rejeita endereços duplicados.
- **Minerar.** Na área de mineração, escolha **Automático**, **CPU** ou **GPU** e inicie. A testnet compartilhada exige conexão a pelo menos um outro nó. A meta de cinco minutos vale para a média da rede. A recompensa do bloco aparece primeiro como saldo a amadurecer.

Para relatar um erro, consulte [Como contribuir](../../CONTRIBUTING.md).
