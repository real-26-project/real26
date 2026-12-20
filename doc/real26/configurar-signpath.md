# Preparação da assinatura Windows da testnet

A assinatura está desativada por padrão. A execução em pull request não solicita assinatura. A execução manual sem a opção de solicitação serve apenas para compilar e testar. Não há publicação automática.

## Antes da solicitação

- Conferir os [termos](https://signpath.org/terms.html) e o [conector do GitHub](https://docs.signpath.io/trusted-build-systems/github). Informar que o projeto deriva do Bitcoin Core, usa um repositório próprio, tem um mantenedor e inclui mineração opcional por CPU e GPU. Pedir confirmação de elegibilidade e do escopo do instalador antes de conceder acessos.
- Manter os créditos e licenças. Exibir [Code signing policy](assinatura.md) no site e nas notas de distribuição. Após aprovação, acrescentar a atribuição exigida pela fundação e conferir a lista de responsáveis.
- Exigir autenticação multifator no GitHub e na SignPath. Vincular somente o repositório do projeto ao conector autorizado. Configurar revisão e aprovação manual na SignPath para cada solicitação.

## Configuração após aprovação

1. Criar o ambiente GitHub `signpath-testnet`, restringir implantações à branch protegida `main` e definir revisores. Não inserir o token nos arquivos do projeto.
2. Cadastrar no ambiente o segredo `SIGNPATH_API_TOKEN` de um usuário com permissão apenas de submissão. Definir as variáveis `SIGNPATH_ORGANIZATION_ID`, `SIGNPATH_PROJECT_SLUG`, `SIGNPATH_POLICY_SLUG` e `SIGNPATH_ARTIFACT_SLUG` com os dados atribuídos pela SignPath.
3. Validar o certificado com a fundação por canal independente. Em `SIGNPATH_CERT_SHA256`, informar o SHA-256 do certificado em hexadecimal sem espaços. Revalidar esse valor a cada renovação.
4. Na configuração do artefato, aceitar um ZIP contendo somente `REAL-26-Testnet-Windows-x64.exe`. Restringir o produto a REAL-26, a descrição à testnet e a versão ao valor de quatro componentes definido no NSIS. Não assinar recursivamente arquivos de terceiros.
5. Executar o fluxo em `main` sem solicitar assinatura. Após conferir o resultado, definir a variável de repositório `REAL26_SIGNPATH_ATIVO` como `sim`. Selecionar explicitamente a solicitação manual. Aprovar na SignPath após revisar o commit, a origem, a versão e o arquivo. A espera automática é de 55 minutos.
6. Verificar o resultado em Windows limpo, testar a recuperação e só então gerar e assinar o manifesto de distribuição com a chave OpenPGP do projeto. Não usar a soma do instalador anterior à assinatura. Para suspender novos pedidos, remover a variável de ativação e revogar o token no provedor.

A aprovação para testes não autoriza automaticamente outro produto ou uma rede principal.
