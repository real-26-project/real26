# Revisão de lançamento da REAL-26

Estado em 29 de novembro de 2026. Esta revisão cobre a candidata da testnet. Nenhuma configuração de rede principal foi ativada.

## Parâmetros revisados

A proposta tem intervalo-alvo de 300 segundos, peso de 4 milhões, SHA-256 duplo, assinaturas ML-DSA-65 e subsídio de 25 REAL-26 a partir da altura 1. Com reduções a cada 420.000 blocos, gênese sem subsídio e divisão inteira, o teto proposto é **20.999.974,95380000 REAL-26**. O primeiro bloco sem subsídio é o de altura 13.440.000.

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

O alvo inicial deve ser calculado com a taxa agregada sustentada medida no ensaio. A identificação da rede principal depende ainda do gênese final, do domínio de assinatura, do identificador P2P, dos prefixos e dos pares iniciais próprios. O ensaio de lançamento deve verificar que a rede pode ser descoberta por mais de uma entrada independente e que um nó limpo sincroniza a cadeia correta.

## Recuperação de carteira

A carteira v3 usa 24 palavras para reconstruir 16 endereços de recebimento e um endereço de troco. Os testes restauraram pagamentos no Windows e confirmaram um gasto assinado pela carteira restaurada no Linux. A geração de chaves usa a função determinística do mldsa-native da revisão fixada de liboqs e uma derivação versionada da REAL-26. A auditoria deve revisar a derivação e a recuperação entre instalações. Carteiras legadas com chaves aleatórias dependem de seus backups originais.

## Escopo da auditoria independente

Priorizar consenso ML-DSA e ASERT, isolamento de redes, seleção concorrente de moedas, migração da chave legada, integridade das chaves armazenadas, backup, restauração e distribuição das versões Windows e Ubuntu.

```sh
bash experimentos/verificar-candidata.sh build
```

No Windows, repetir `python carteira-desktop/testar_windows.py --binarios DIRETORIO_DOS_EXECUTAVEIS`. A aprovação das suítes é evidência de regressão. A auditoria independente e o certificado Authenticode para o instalador Windows seguem pendentes.
