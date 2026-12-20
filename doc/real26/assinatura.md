# Code signing policy

A prévia v0.3.3 usa um manifesto SHA-256 assinado com OpenPGP. O instalador não possui Authenticode. A integração com a SignPath Foundation é uma proposta pendente de aprovação. Nenhum certificado foi concedido ao projeto.

## Responsabilidades

O mantenedor público **Sentinela** é o responsável atual pelo código, pela revisão das contribuições e pela aprovação de lançamentos. Não há segregação independente dessas funções. Toda contribuição externa precisa de revisão antes da integração. Cada solicitação de assinatura exige aprovação humana. O acesso ao repositório e ao portal de assinatura deve usar autenticação multifator.

## Distribuição Windows

1. Compilar a partir de uma revisão identificada da branch principal. Registrar as versões das dependências e os resultados dos testes. Não aceitar executáveis enviados por terceiros para assinatura.
2. Conferir a origem, o produto REAL-26, a versão, a rede testnet e o conteúdo do instalador. A solicitação cobre apenas o instalador, sem reassinar o Python ou bibliotecas de terceiros.
3. Após aprovação, verificar a assinatura Authenticode, o publicador esperado e o carimbo de tempo. Testar a instalação e a recuperação em Windows limpo. Gerar o manifesto SHA-256 e a assinatura OpenPGP sobre os arquivos finais.
4. Publicar o link para esta política nas notas da versão. Só atribuir a assinatura à fundação após sua aprovação e assinatura efetiva. Não substituir arquivos de versões anteriores.

O escopo atual é exclusivo da testnet. Uma versão de rede principal exige revisão de escopo e autorização antes de usar a integração.

[Privacidade](privacidade.md) · [Segurança](../../SECURITY.md) · [Condições da SignPath Foundation](https://signpath.org/terms.html)
