# Revisão de lançamento da REAL-26

Proposta de trabalho de 2 de dezembro de 2026. A testnet v3 continua sendo a rede pública de testes. A definição da rede principal depende dos ensaios e decisões abaixo.

## Parâmetros candidatos da mainnet

| Parâmetro | Proposta e validação |
| --- | --- |
| Consenso de gastos | ML-DSA-65 em SegWit v2 nativo. Revisar de forma independente o caminho completo de assinatura e verificação e a proteção contra repetição entre redes. |
| Prova de trabalho | SHA-256 duplo, com meta de 300 segundos e limite de 4 milhões de unidades de peso. Medir propagação e custo de validação de blocos cheios em máquinas mais lentas. |
| Emissão | Gênese sem subsídio, 25 REAL-26 a partir do bloco 1 e reduções a cada 420.000 blocos. A emissão inicial seria de 7.200 REAL-26 por dia na meta de cinco minutos. |
| Maturação | Manter 100 blocos para a recompensa de mineração, com seleção automática pela carteira após 101 confirmações. Depósitos comuns seguem a política de confirmação de cada serviço. |
| Ajuste de dificuldade | ASERT com meia-vida candidata de 3 horas. Testar a retomada após pausas, limites para queda de dificuldade, mudanças de potência e desvios de horário. Dificuldade 1 é referência da v3. O piso e o alvo inicial da mainnet dependem da potência sustentada no lançamento. |
| Identidade da rede | Reservar gênese, identificador P2P, portas, prefixos, diretórios e domínio de assinatura próprios. Cada nó precisa verificar a rede antes de operar. |
| Entrada de nós | Verificar nós iniciais operados de forma independente e a sincronização de um nó novo com o servidor do projeto fora do ar. Manter fontes independentes de histórico completo. |

Com gênese sem subsídio e divisão inteira, o teto proposto é **20.999.974,95380000 REAL-26**. A primeira redução cairia no bloco 420.000. O primeiro bloco sem subsídio seria o 13.440.000.

```sh
python3 experimentos/parametros_producao.py
python3 experimentos/parametros_producao.py --comparar-dificuldade 500
```

Na simulação, a recuperação é o início de uma sequência de 24 blocos em que o intervalo esperado fica entre 4,5 e 5,5 minutos. As medianas abaixo consideram as rodadas que recuperaram em até sete dias.

| Variação permanente da potência | ASERT 3 h | ASERT 6 h | Janela de 144 blocos |
| --- | ---: | ---: | ---: |
| Dobro da potência | 7,9 h | 14,2 h | 6,2 h |
| Dez vezes a potência | 10,4 h | 19,9 h | 6,1 h |
| Metade da potência | 11,3 h | 20,1 h | 24,8 h |
| 10% da potência inicial | 20,5 h | 39,4 h | 149,7 h (430 de 500 rodadas) |

Com dez vezes a potência, o excesso mediano de emissão em 24 horas foi 2.975 REAL-26 no ASERT de 3 h, 5.800 no de 6 h e 5.300 com janela de 144 blocos. ASERT de 3 h segue como hipótese principal para o ensaio seguinte. O modelo usa intervalos exponenciais e um alvo contínuo. Os resultados não incluem todos os limites de consenso, disputa entre cadeias nem comportamento de operadores reais.

Na testnet, uma pausa observada de 15 h 46 min entre os blocos 19 e 20 reduziu a dificuldade seguinte em aproximadamente 38 vezes. Os blocos 20 a 72 chegaram em média a cada 14,7 s. Essa observação limita a conclusão das simulações de mudanças permanentes. Antes de fixar os parâmetros da rede principal, medir pausas e retomadas com mineradores e nós independentes, inclinação sob horários divergentes e estabilidade após perda de potência. Medir também o tempo de propagação, a taxa de blocos descartados e a emissão nas primeiras 24 horas.

O laboratório `-regtest -real26dev -real26asert -real26asertfloor` aplica o piso candidato de dificuldade 1 a partir do primeiro bloco minerável. Ele usa diretório e identificador de rede próprios. O piso corresponde a aproximadamente 4,3 bilhões de hashes por bloco nas condições mais fáceis. A testnet compartilhada v3 usa o mesmo piso ASERT, com gênese próprio e diretório separado. Os dados da v2 continuam disponíveis para o binário anterior.

O piso da v3 implica cerca de 4,3 bilhões de hashes por bloco. Para chegar a cinco minutos nesse piso, a rede precisaria de pelo menos 14,3 MH/s em média no modelo ideal. Com 1 MH/s ela demoraria cerca de 72 minutos por bloco. Com 256 MH/s seriam cerca de 17 segundos até o reajuste. Esses números ignoram propagação e blocos concorrentes. A escolha do piso para a mainnet deve combinar um cenário de pouca potência com a retomada após uma pausa.

O alvo inicial deve ser calculado com a taxa agregada sustentada medida no ensaio. A identificação da rede principal depende ainda do gênese final, do domínio de assinatura, do identificador P2P, dos prefixos e dos pares iniciais próprios. O ensaio de lançamento deve verificar que a rede pode ser descoberta por mais de uma entrada independente e que um nó limpo sincroniza a cadeia correta.

## Recuperação de carteira

A carteira v3 usa 24 palavras para reconstruir 16 endereços de recebimento e um endereço de troco. Os testes restauraram pagamentos no Windows e confirmaram um gasto assinado pela carteira restaurada no Linux. A geração de chaves usa a função determinística do mldsa-native da revisão fixada de liboqs e uma derivação versionada da REAL-26. A auditoria deve revisar a derivação e a recuperação entre instalações. Carteiras legadas com chaves aleatórias dependem de seus backups originais.

### Proposta para ampliar endereços

O primeiro ensaio amplia a busca para 1.024 índices de recebimento e um de troco. O protótipo usa a mesma derivação nos primeiros 16 índices e varre todo o intervalo no conjunto UTXO local. Pular índices sem uso faz parte do teste, pois uma plataforma pode atribuir muitos endereços antes de qualquer depósito. A busca completa evita depender de uma sequência de endereços financiados.

Uma implementação na carteira precisa de um formato versionado com intervalo explícito e um índice de emissão autenticado. Registre cada endereço antes de apresentá-lo. Após restauração, use endereços já atribuídos somente com o mapa de contas do serviço. Para continuar emitindo endereços sem reaproveitar reservas perdidas, a integração precisa de um registro de emissão recuperável ou de uma estratégia de novos conjuntos de endereços. As 24 palavras recuperam as chaves. A associação entre endereços, contas de clientes e pedidos pertence ao banco do integrador.

A candidata nativa usa uma versão autenticada do índice de emissão para novas carteiras, com 1.024 endereços de recebimento. A derivação dos primeiros 16 endereços permanece compatível. Carteiras abertas a partir do banco antigo conservam a reserva original. A restauração por frase pesquisa todos os 1.024 índices e preserva o uso do endereço principal sem reemitir índices possivelmente atribuídos. A recuperação em nó podado continua em ensaio separado.

Os pacotes candidatos Windows e Ubuntu com essa ampliação usam a versão v0.3.2 e permanecem na mesma testnet v3. Para testar a ampliação, crie uma carteira de teste nessa versão, receba no 17º endereço ou posterior e verifique, em um perfil separado, se as 24 palavras recuperam o saldo e permitem gastá-lo.

Para a mainnet, definir um domínio de chaves próprio para evitar que a mesma frase gere as mesmas chaves na testnet e na rede principal. Qualquer formato novo deve ter vetores publicados e um caminho explícito de recuperação de carteiras da v3.

## Escopo da auditoria independente

Priorizar consenso ML-DSA e ASERT, isolamento de redes, seleção concorrente de moedas, migração da chave legada, integridade das chaves armazenadas, backup, restauração e distribuição das versões Windows e Ubuntu.

```sh
bash experimentos/verificar-candidata.sh build
```

No Windows, repetir `python carteira-desktop/testar_windows.py --binarios DIRETORIO_DOS_EXECUTAVEIS`. A aprovação das suítes é evidência de regressão. A auditoria independente e o certificado Authenticode para o instalador Windows seguem pendentes.
