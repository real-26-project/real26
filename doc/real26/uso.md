# Use a carteira REAL-26

## Abra a testnet v3

1. Baixe e [verifique o instalador Windows x64](../../README.md#verificação-dos-downloads-da-real-26).
2. Abra **REAL-26 Carteira Nativa** pelo atalho. A carteira abre na testnet v3 e tenta se conectar ao nó inicial.
3. Aguarde a conexão e a sincronização antes de minerar.

No teste compartilhado, se precisar conectar a outro nó, escolha **Adicionar nó** e informe `host:29838`. Para IPv6, use `[IPv6]:29838`. Seu endereço IP fica visível aos pares com os quais você se conecta.

## Crie ou recupere uma carteira

Em **Criar carteira**, defina uma senha de pelo menos 12 caracteres, guarde as 24 palavras em ordem e confirme a frase. Use **Copiar 24 palavras** se preferir colar a frase em um local seguro. A carteira limpa a área de transferência após um minuto se ela ainda contiver a frase. Quem tiver as palavras poderá recuperar e gastar os fundos. A carteira tem 16 endereços de recebimento e um endereço de troco derivados da frase.

Para recuperar, selecione a mesma rede, escolha **Recuperar com 24 palavras**, informe um novo nome e defina uma senha local. A carteira verifica os blocos para localizar seus pagamentos. Após recuperar a frase ou reservar os 16 endereços, o botão **Receber** apresenta o endereço principal.

A interface da v3 oferece recuperação pelas 24 palavras. Arquivos de backup legados podem ser restaurados com a senha original usando a versão e a rede correspondentes.

## Receba, envie e minere

- **Receber.** Informe a senha para gerar um novo endereço. Copie o endereço exibido e envie-o a alguém usando a mesma rede. Endereços da testnet compartilhada começam com `r26v1z`.
- **Enviar.** Informe o endereço e o valor. A carteira estima a taxa automaticamente. Confira os dados e confirme com sua senha. A confirmação chega quando um bloco inclui a transferência.
- **Minerar.** Na área de mineração, escolha **Automático**, **CPU** ou **GPU** e inicie. A testnet compartilhada exige conexão a pelo menos um outro nó. A meta de cinco minutos vale para a média da rede. A recompensa do bloco aparece primeiro como saldo a amadurecer.

Para relatar um erro, consulte [Como contribuir](../../CONTRIBUTING.md).
