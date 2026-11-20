# Sorteio ou divisão por ano, e o papel da variável ANO

Na última reunião, a comparação de modelos e os requisitos foram aprovados, com uma ressalva: a divisão por ano poderia deixar o modelo com viés, prevendo um aumento fixo do abandono a cada ano. A orientação foi avaliar o sorteio dos pacientes entre treino, validação e teste, treinar sem levar em conta o ano e verificar na literatura se o sorteio é a melhor abordagem. Este documento traz os testes feitos e as referências encontradas.

## Resumo

A sugestão tem duas partes, que foram testadas separadamente:

1. **Como medir o modelo:** sorteando os pacientes ou dividindo por ano?
2. **O que o modelo usa:** a variável `ANO` ajuda ou atrapalha?

O que os testes mostraram:

- **O modelo não projeta aumento.** Para os mesmos pacientes, a probabilidade média prevista sobe de 17,0% (com `ANO` = 2015) para 21,4% (com `ANO` = 2022) e fica parada em 21,4% para qualquer ano depois disso, até 2030. Para anos futuros, o modelo usa o nível do último ano do treino.
- **O `ANO` não atrapalha; ajuda um pouco.** Treinando com os anos anteriores e medindo no ano seguinte, de 2016 a 2023, o modelo com `ANO` não ordenou os pacientes pior em nenhum dos 8 anos (a vantagem chega a 0,003 de AUC nos anos recentes) e errou menos o nível de abandono: 0,7 ponto percentual em média, contra 1,7 sem `ANO`.
- **O sorteio superestima o desempenho no ano seguinte.** A estimativa do sorteio ficou acima do resultado real do ano seguinte em 7 dos 7 anos testados, em média 0,010 de AUC. Ela também mostrava o nível de abandono praticamente certo, quando no ano seguinte o modelo errava o nível em −0,7 p.p. em média (−1,9 p.p. sem `ANO`). A estimativa por ano errou menos e para os dois lados.
- **Com todo o processo sorteado e sem `ANO`, o modelo fica um pouco pior.** O processo informaria AUC de 0,789, a mesma do atual, mas em 2023 chegou a 0,786, contra 0,789 do modelo atual, com previsão média de 19,4% para um abandono real de 21,7%. As faixas de risco definidas no sorteio colocariam 34,7% dos pacientes de 2023 nas faixas Alto e Muito alto, e não 30%.
- **A literatura recomenda a divisão por tempo** para modelos que vão prever pacientes futuros e trata o sorteio, nesse caso, como uma forma de vazamento de informação (seção 7).

**Decisão:** manter a divisão por ano e a variável `ANO`. O que muda: a avaliação passa a ser feita ano a ano, em todos os anos de 2016 a 2023, e não só em 2023, e o nível de abandono previsto passa a ser conferido a cada ano novo do SINAN, com retreino quando a diferença passar de 1 ponto percentual (seção 8).

## Perguntas e respostas

### O modelo usa sempre o nível de 2022 para os anos depois do treino, sem aumentar com o passar dos anos?

Sim, na parte que vem do ano. Para qualquer data depois de 2022, o efeito do ano é exatamente o de 2022. Três evidências:

**1. As regras dentro do modelo.** O modelo salvo tem 2.835 regras que usam o `ANO`, em 1.027 das 1.156 árvores. Todas têm a forma "ANO menor que X", e X nunca passa de 2022, o último ano do treino:

| Regra | Quantas vezes aparece |
|---|---|
| ANO menor que 2016 | 274 |
| ANO menor que 2017 | 371 |
| ANO menor que 2018 | 372 |
| ANO menor que 2019 | 458 |
| ANO menor que 2020 | 486 |
| ANO menor que 2021 | 462 |
| ANO menor que 2022 | 412 |

Para 2022, 2023 ou 2030, a resposta a todas essas regras é a mesma ("não é menor que 2022"). O paciente percorre os mesmos caminhos nas árvores e recebe o mesmo valor.

**2. O peso do ANO na conta do modelo.** É a contribuição do `ANO` para o risco (valor SHAP, em log-odds), na média dos 85.618 pacientes de 2023, trocando só o ano. Positivo aumenta o risco; negativo diminui.

| ANO informado | Peso médio do ANO |
|---|---|
| 2015 | −0,187 |
| 2019 | −0,014 |
| 2022 a 2030 | +0,188 (igual em todos) |

**3. A probabilidade prevista.** Os mesmos pacientes ficam com média de 21,4% de 2022 a 2030 (seção 2). O paciente de exemplo fica com 61,1% em qualquer ano desse intervalo.

O que fica parado é o efeito do ano, e não a porcentagem de abandono. A probabilidade de cada paciente continua dependendo das características dele. Com o mesmo efeito de ano (2022), os pacientes de 2022 têm média prevista de 20,4% (abandono real de 20,4%) e os de 2023, 21,4% (real de 21,7%). Esse ponto a mais em 2023 vem do perfil dos pacientes de 2023, e não de uma tendência.

### O peso do ANO não deveria ir aumentando com os anos?

Não, e não aumenta. Ele é o mesmo de 2022 a 2030 (tabela acima). As árvores de decisão dividem os dados em faixas e dão um valor fixo para cada faixa, e o XGBoost soma esses valores (Hastie et al., 2009; Chen e Guestrin, 2016). Por isso o modelo não continua uma tendência além do que viu no treino. Um modelo linear, como a regressão logística, faria o contrário: multiplicaria o ano por um peso, e cada ano novo teria mais risco que o anterior.

O peso do `ANO` só muda quando o modelo é retreinado com anos novos, e aí reflete o que aconteceu de fato. Se o abandono cair em 2024, o modelo retreinado com 2024 passa a usar o nível mais baixo.

### Não seria melhor tirar o ANO do treino, já que a tendência futura é desconhecida?

Não. Tirar o `ANO` não elimina a suposição sobre o futuro, só troca qual é:

| | O modelo supõe que o abandono futuro vai ser... | Previsão média para os pacientes de 2023 (real: 21,7%) |
|---|---|---|
| Com `ANO` | igual ao do último ano do treino (2022) | 21,4% |
| Sem `ANO` | uma mistura de 2015 a 2022, puxada para baixo pelos anos antigos | 19,4% |

Evidências:

- **Nos 8 anos testados (seção 3),** o modelo com `ANO` nunca ordenou os pacientes pior e errou menos o nível: 0,7 ponto percentual em média, contra 1,7 sem `ANO`.
- **O sem `ANO` só erraria menos o nível se o abandono caísse abaixo de 20,4% (seção 4).** Na base, o abandono subiu todos os anos.
- **Sem `ANO`, a tendência não some.** Variáveis que mudaram com o tempo absorvem parte dela. Por isso a previsão sem `ANO` fica em 19,4%, e não nos 17,1% da média do treino. A tendência continua lá, só que escondida.
- **A versão sem `ANO` recalibrada no último ano do treino** acerta o nível como a com `ANO` (0,7 p.p. de erro médio), mas ordena um pouco pior. E ela supõe o mesmo que o `ANO`: que o futuro fica no nível do último ano.

O que protege contra uma mudança de tendência é conferir o nível a cada ano novo do SINAN e retreinar quando ele sair do lugar (seção 8). É o que a literatura indica para modelos usados ao longo do tempo: acompanhar a calibração e atualizar o modelo quando ela se perde (Davis et al., 2017; Janssen et al., 2008; Guo et al., 2021).

### Se é um problema de classificação, por que não sortear?

Porque, no sorteio, o teste tem pacientes dos mesmos anos do treino. O modelo já conhece o nível de abandono de cada ano e o que mudou em cada período (a ficha nova de 2018, a pandemia, o preenchimento dos campos). É avaliado numa situação que não acontece no uso real, em que todo paciente é de um ano posterior ao treino. Ser classificação não muda isso. O sorteio supõe que os pacientes futuros vêm da mesma distribuição dos pacientes do passado, e essa suposição não vale quando a distribuição muda com o tempo (Moreno-Torres et al., 2012). Nesse caso, avaliar o modelo com pacientes de antes do fim do treino é vazamento temporal (Kapoor e Narayanan, 2023). Com base grande, o guia TRIPOD, de modelos de predição em saúde, recomenda dividir por tempo em vez de sortear (Moons et al., 2015), e Steyerberg (2018) defende abandonar o sorteio na validação de modelos de predição.

Evidências:

- **O sorteio foi otimista em 7 de 7 anos (seção 5):** em média 0,010 de AUC e 2,8 pontos percentuais de recall acima do que aconteceu no ano seguinte. A divisão por ano errou para os dois lados, 0,005 em média.
- **O sorteio mostra o nível certo porque já conhece o ano:** −0,1 p.p. no teste sorteado, contra −0,7 p.p. no ano seguinte com `ANO` e −1,9 p.p. sem `ANO`.
- **Não é só o `ANO`:** sem a variável, o sorteio também foi otimista em 7 de 7 anos. O modelo conhece o período pelas outras variáveis.
- **Com todo o processo sorteado (seção 6),** a AUC informada foi 0,789, mas em 2023 o modelo entregou 0,786. As faixas de risco colocariam 34,7% dos pacientes de 2023 nas faixas Alto e Muito alto, em vez de 30%.

## 1. Duas perguntas diferentes

O sorteio e a variável `ANO` costumam aparecer juntos, mas resolvem coisas diferentes:

| | Divisão dos dados | Variável `ANO` |
|---|---|---|
| Pergunta | Como medir se o modelo funciona? | O modelo deve saber o ano da notificação? |
| Onde age | Na avaliação | Nas previsões |
| O que muda | A nota dada ao modelo e as escolhas feitas com ela (hiperparâmetros, número de árvores, faixas de risco) | A probabilidade calculada para cada paciente |

Sortear não tira o ano do modelo. Com `ANO` entre as variáveis, o modelo aprende o efeito do ano do mesmo jeito, e no sorteio vê todos os anos no treino. E tirar o `ANO` não exige sortear. Por isso as duas perguntas foram testadas em separado: com e sem `ANO`, nas duas formas de divisão.

Nas duas formas, o modelo final é treinado com todos os pacientes de 2015 a 2022. A divisão serve para medir e para escolher, não para treinar o modelo que vai para o sistema.

## 2. O modelo projeta aumento a cada ano?

O teste usa o próprio modelo do sistema e os 85.618 pacientes de 2023, trocando só o valor do `ANO`, de 2015 a 2030. Tudo o mais fica igual.

| ANO informado | Probabilidade média prevista | Pacientes nas faixas Alto e Muito alto |
|---|---|---|
| 2015 | 17,0% | 23,1% |
| 2016 | 17,2% | 23,4% |
| 2017 | 17,9% | 24,8% |
| 2018 | 18,3% | 25,8% |
| 2019 | 19,0% | 27,3% |
| 2020 | 20,6% | 30,3% |
| 2021 | 21,0% | 31,3% |
| 2022 | 21,4% | 32,0% |
| 2023 a 2030 | 21,4% | 32,0% |

![Probabilidade prevista com o ANO trocado](../resultados/divisao_e_ano/projecao_ano.png)

**Depois de 2022, a previsão não muda.** As árvores do XGBoost dividem os pacientes por limites vistos no treino, como "ANO menor que 2022", e nenhum limite passa de 2022 (tabela de regras em *Perguntas e respostas*). Um ano acima do maior valor visto cai sempre do mesmo lado que 2022. Por isso, qualquer paciente notificado depois de 2022 é tratado como de 2022: o modelo não continua a tendência, ele usa o nível mais recente que conheceu.

**O que o `ANO` faz é separar o efeito do período.** Os mesmos pacientes teriam 17,0% de risco médio se fossem notificados em 2015 e 21,4% em 2022. São 4,4 pontos percentuais que vêm só do período, e não das características dos pacientes.

Isso também explica uma linha da explicação que a API devolve, como "Data da notificação: +5,1 p.p.". Esse valor não é um aumento previsto para o ano da notificação. Ele mede quanto o risco daquele paciente cairia se o período fosse o de um ano médio do treino, e não o de 2022, que é o usado para qualquer data depois de 2022. O ponto de partida da explicação (17,1%) é justamente a média dos anos de treino. Para qualquer data depois de 2022 o valor dessa linha é o mesmo; ele só varia de um paciente para outro com o mês da notificação e com o risco total do paciente.

Com o paciente de exemplo do projeto (`exemplos/paciente_exemplo.json`), mudando só o ano das três datas:

| Ano das datas | Probabilidade | Linha "Data da notificação" na explicação |
|---|---|---|
| 2015 | 53,1% | −3,3 p.p. |
| 2019 | 57,7% | fora dos cinco fatores que mais pesaram |
| 2022 a 2030 | 61,1% | +5,1 p.p. |

## 3. O ANO ajuda ou atrapalha?

O teste simula o uso real várias vezes. Para cada ano de corte, de 2015 a 2022, o modelo é treinado com os anos até o corte e medido no ano seguinte, que ele nunca viu. Cada teste foi feito em três versões, com os mesmos hiperparâmetros do modelo do sistema:

- **com ANO**, como o modelo atual;
- **sem ANO**, como sugerido;
- **sem ANO recalibrado**: sem `ANO`, mas com a probabilidade ajustada para que a média prevista no último ano do treino seja igual ao abandono real daquele ano. É uma forma de dar ao modelo o nível mais recente sem usar o ano como variável.

O nível é a probabilidade média prevista menos o abandono real, em pontos percentuais. Negativo quer dizer que o modelo previu menos abandono do que aconteceu. Os hiperparâmetros vieram da validação de 2022, o que pode favorecer um pouco os anos mais recentes, mas favorece igualmente as três versões e não muda a comparação entre elas.

### Um ano à frente

| Ano medido | Treino | Abandono real | AUC com ANO | AUC sem ANO | Diferença | Nível com ANO | Nível sem ANO | Nível sem ANO recalibrado |
|---|---|---|---|---|---|---|---|---|
| 2016 | 2015 | 14,8% | 0,776 | 0,776 | 0,000 | −0,2 | −0,2 | −0,2 |
| 2017 | 2015 a 2016 | 15,3% | 0,780 | 0,780 | 0,000 | −0,8 | −0,9 | −0,8 |
| 2018 | 2015 a 2017 | 16,0% | 0,786 | 0,786 | 0,000 | −0,5 | −1,0 | −0,6 |
| 2019 | 2015 a 2018 | 16,9% | 0,782 | 0,782 | +0,001 | −0,8 | −1,5 | −0,9 |
| 2020 | 2015 a 2019 | 18,7% | 0,781 | 0,781 | 0,000 | −1,6 | −2,4 | −1,5 |
| 2021 | 2015 a 2020 | 19,7% | 0,774 | 0,773 | +0,001 | −0,5 | −2,5 | −0,5 |
| 2022 | 2015 a 2021 | 20,4% | 0,784 | 0,781 | +0,003 | −0,5 | −2,4 | −0,4 |
| 2023 | 2015 a 2022 | 21,7% | 0,789 | 0,786 | +0,003 | −0,3 | −2,3 | −0,3 |
| **Média** | | | **0,781** | **0,780** | **+0,001** | **0,7** | **1,7** | **0,7** |

Na linha da média, o nível é a média dos erros sem o sinal.

![AUC e nível no ano seguinte ao treino](../resultados/divisao_e_ano/origem_movel.png)

**Ordenação dos pacientes.** Com `ANO`, a AUC não ficou abaixo da versão sem `ANO` em nenhum dos 8 anos. A diferença é nula nos primeiros anos, quando o treino tem poucos anos, e cresce nos mais recentes, chegando a 0,003. Priorizando 30% dos pacientes, o recall médio foi de 63,9% com `ANO` e 63,8% sem. Uma explicação provável é que o `ANO` deixa o modelo separar o que mudou com o tempo (a ficha nova de 2018, a pandemia, o preenchimento da data de início do tratamento, que piorou de 1,1% para 2,6% de vazios) do que é característica do paciente. Sem `ANO`, variáveis que mudaram com o tempo absorvem parte da tendência.

**Nível de abandono.** Como o abandono subiu todos os anos, as três versões preveem um pouco menos do que acontece. Com `ANO`, o erro ficou entre −0,2 e −1,6 p.p.; sem `ANO`, chegou a −2,5 p.p. A versão recalibrada chega ao mesmo erro médio de nível da versão com `ANO` (0,7 p.p.), mas continua com a AUC da versão sem `ANO`: reproduz, com um passo a mais, o que o `ANO` já faz, e perde na ordenação. Nos anos mais recentes, as probabilidades com `ANO` também ficaram mais bem distribuídas: a inclinação de calibração, que é 1 quando as probabilidades altas e baixas estão na medida certa, foi de 0,98 em 2022 e 0,98 em 2023 com `ANO`, contra 0,93 e 0,94 sem.

### Dois anos à frente

Os casos de um ano só fecham no SINAN depois que o tratamento termina. Na prática, o modelo será usado um ou dois anos depois do último ano de treino. Medindo dois anos à frente:

| Ano medido | Treino | Abandono real | AUC com ANO | AUC sem ANO | Diferença | Nível com ANO | Nível sem ANO | Nível sem ANO recalibrado |
|---|---|---|---|---|---|---|---|---|
| 2017 | 2015 | 15,3% | 0,771 | 0,771 | 0,000 | −1,0 | −1,0 | −1,0 |
| 2018 | 2015 a 2016 | 16,0% | 0,778 | 0,778 | 0,000 | −1,2 | −1,3 | −1,2 |
| 2019 | 2015 a 2017 | 16,9% | 0,777 | 0,776 | +0,001 | −1,3 | −1,8 | −1,3 |
| 2020 | 2015 a 2018 | 18,7% | 0,776 | 0,777 | 0,000 | −2,3 | −2,9 | −2,3 |
| 2021 | 2015 a 2019 | 19,7% | 0,771 | 0,770 | +0,001 | −2,0 | −3,0 | −2,0 |
| 2022 | 2015 a 2020 | 20,4% | 0,778 | 0,777 | +0,001 | −0,9 | −2,9 | −0,9 |
| 2023 | 2015 a 2021 | 21,7% | 0,785 | 0,782 | +0,003 | −0,7 | −2,7 | −0,7 |
| **Média** | | | **0,777** | **0,776** | **+0,001** | **1,4** | **2,2** | **1,4** |

Na linha da média, de novo, o nível é a média dos erros sem o sinal.

O resultado se repete: a diferença de AUC vai de 0,000 a +0,003, sempre empate ou vantagem do `ANO`, e o erro médio de nível é de 1,4 p.p. com `ANO`, contra 2,2 p.p. sem. O erro de nível cresce com a distância, para as três versões, o que mostra a importância de retreinar com os anos novos.

## 4. E se o abandono parar de subir ou cair?

Nenhum ano da base teve queda do abandono, então esse cenário não pode ser testado com dados reais. Ele pode ser calculado. Para os pacientes de 2023, o modelo com `ANO` prevê em média 21,4% de abandono, e o modelo sem `ANO`, 19,4%. Se o abandono do ano em que o modelo for usado for outro, o erro de nível é a diferença:

| Abandono no ano em que o modelo é usado | Cenário | Erro com ANO | Erro sem ANO |
|---|---|---|---|
| 14,8% | volta ao nível de 2015 | +6,6 p.p. | +4,7 p.p. |
| 17,7% | volta à média de 2015 a 2023 | +3,7 p.p. | +1,7 p.p. |
| 20,4% | volta ao nível de 2022 | +1,0 p.p. | −1,0 p.p. |
| 21,7% | fica no nível de 2023 | −0,3 p.p. | −2,3 p.p. |
| 23,0% | continua subindo como de 2022 para 2023 | −1,6 p.p. | −3,5 p.p. |

**Todo modelo supõe algum nível para o futuro.** Com `ANO`, o nível do último ano do treino. Sem `ANO`, um nível mais antigo, puxado pela média dos anos do treino, que inclui 2015. O modelo sem `ANO` só erraria menos se o abandono do ano de uso ficasse abaixo de 20,4%, isto é, se caísse para baixo do nível de 2022. Na base, o abandono subiu todos os anos, e o abandono do ano anterior sempre esteve mais perto do ano seguinte do que a média dos anos anteriores (só em 2016 houve empate).

**A ordenação não depende desse nível.** Todos os pacientes de um mesmo ano futuro recebem o mesmo valor de `ANO`, então ele não muda quem fica à frente de quem na fila. Os 30% priorizados continuam os mesmos, mesmo que o nível mude.

**O que protege contra a mudança de tendência é acompanhar o nível.** A cada ano novo no SINAN, compara-se a probabilidade média prevista com o abandono real daquele ano. Se a diferença passar de 1 ponto percentual, o modelo é retreinado com o ano novo, e as faixas de risco são recalculadas junto. Essa é a recomendação da literatura para a mudança de nível ao longo do tempo (seção 7). No teste ano a ano, o modelo com `ANO`, retreinado a cada ano, ficou dentro de 1 ponto percentual em 7 dos 8 anos; a exceção foi 2020, o primeiro ano da pandemia.

## 5. O sorteio estima bem o ano seguinte?

Antes de usar o modelo no ano seguinte, cada forma de divisão dá uma estimativa de como ele vai se sair. O teste compara as duas estimativas com o que aconteceu de fato, usando só os dados disponíveis até cada ano:

- **sorteio:** treina com 85% dos pacientes sorteados entre 2015 e o ano de corte e mede nos outros 15%;
- **por ano:** treina com os anos até o anterior ao corte e mede no ano de corte;
- **real:** o modelo treinado com todos os anos até o corte, medido no ano seguinte.

| Ano seguinte | AUC estimada pelo sorteio | AUC estimada por ano | AUC real | Nível que o sorteio mostra | Nível que a divisão por ano mostra | Nível real |
|---|---|---|---|---|---|---|
| 2017 | 0,788 | 0,776 | 0,780 | −0,2 | −0,2 | −0,8 |
| 2018 | 0,794 | 0,780 | 0,786 | −0,1 | −0,8 | −0,5 |
| 2019 | 0,793 | 0,786 | 0,782 | −0,2 | −0,5 | −0,8 |
| 2020 | 0,793 | 0,782 | 0,781 | 0,0 | −0,8 | −1,6 |
| 2021 | 0,795 | 0,781 | 0,774 | 0,0 | −1,6 | −0,5 |
| 2022 | 0,792 | 0,774 | 0,784 | −0,1 | −0,5 | −0,5 |
| 2023 | 0,793 | 0,784 | 0,789 | −0,1 | −0,5 | −0,3 |
| **Erro médio da estimativa** | **+0,010** | **−0,002** | | | | |

**Como ler, com a linha de 2023.** No fim de 2022, os pacientes de 2023 ainda não existem. Com os dados até 2022, o sorteio mede o modelo em 15% dos pacientes de 2015 a 2022, dos mesmos anos do treino, e diz AUC de 0,793. A divisão por ano faz um ensaio: treina até 2021, mede em 2022 e diz 0,784. O real é o modelo treinado até 2022 medido em 2023: 0,789. O erro de cada estimativa é ela menos o real: +0,005 no sorteio e −0,005 por ano. É como um aluno que estuda com as provas de 2015 a 2022. O sorteio é uma prova com questões dessas mesmas provas, o ensaio por ano é fazer a prova de 2022 como simulado, e o real é a prova de 2023. Por isso a coluna "por ano" de cada linha é a coluna "real" da linha anterior. Mesmo usando exatamente o mesmo modelo, o de 85% dos pacientes, a AUC é 0,793 nos 15% sorteados e cai para 0,788 em 2023.

![Estimativas contra o ano seguinte](../resultados/divisao_e_ano/estimativas.png)

**O sorteio foi otimista em 7 dos 7 anos**, em média 0,010 de AUC acima do real, e o recall priorizando 30% ficou 2,8 pontos percentuais acima. A estimativa por ano errou em média 0,005 para mais ou para menos (3 anos acima e 4 abaixo), sem tendência para um lado.

**O sorteio esconde o erro de nível.** Os 15% sorteados vêm do mesmo período do treino, com a mesma taxa de abandono. Por isso o sorteio mostrou o nível praticamente certo (−0,1 p.p. em média), enquanto no ano seguinte o modelo errava −0,7 p.p. A divisão por ano mostrou −0,7 p.p., perto do que de fato aconteceu.

Sem `ANO`, o resultado é o mesmo: o sorteio foi otimista em 7 dos 7 anos, em média 0,010 de AUC. O otimismo não vem da variável `ANO`, vem de medir o modelo num período que ele já conhece. No nível, o contraste é ainda maior sem `ANO`: o sorteio mostra −0,1 p.p., e o erro real no ano seguinte foi de −1,9 p.p. em média.

## 6. E se todo o processo fosse sorteado, sem ANO?

Este é o teste mais completo da sugestão. Os pacientes de 2015 a 2022 foram sorteados em 70% para treino, 15% para validação e 15% para teste, sem a variável `ANO`. A busca de hiperparâmetros foi refeita com as mesmas 37 configurações da comparação de modelos (12 do grid search e 25 do random search), a melhor foi escolhida na validação sorteada, as faixas de risco foram definidas com os pacientes sorteados e o modelo final foi treinado com todos os pacientes de 2015 a 2022, como o atual. Os dois processos foram então medidos em 2023, ano que o processo sorteado não usou em nenhuma etapa.

| | Processo atual (por ano, com `ANO`) | Processo sorteado (sem `ANO`) |
|---|---|---|
| Configuração escolhida | profundidade 6, taxa de aprendizado 0,025, 1.156 árvores | profundidade 8, taxa de aprendizado 0,048, 385 árvores |
| AUC que o processo informa | 0,789 (teste de 2023) | 0,789 (15% sorteados) |
| AUC em 2023 | 0,789 | 0,786 |
| Recall priorizando 30% em 2023 | 63,5% | 63,1% |
| Probabilidade média prevista em 2023 (abandono real de 21,7%) | 21,4% | 19,4% |
| Pacientes de 2023 nas faixas Alto e Muito alto (planejado: 30%) | 32,0% | 34,7% |

**O sorteio promete o mesmo e entrega menos.** Os dois processos informariam AUC de 0,789. No processo sorteado, o teste sorteado também mostrava as probabilidades na medida certa: 17,0% previsto contra 17,1% real. Em 2023, o modelo dele chegou a 0,786, com previsão média de 19,4% para um abandono real de 21,7%.

**A escolha dos hiperparâmetros não é o problema.** As 37 configurações ficaram muito próximas nas duas validações (de 0,783 a 0,785 no sorteio e de 0,780 a 0,784 em 2022). A escolhida no sorteio ficou em 10º lugar na validação de 2022, e a atual ficou em 8º no sorteio. Com a configuração atual e sem `ANO`, a AUC em 2023 é 0,786 (seção 3), praticamente a do processo sorteado. A diferença vem da variável `ANO` e do período usado para medir e calibrar.

**As faixas de risco ficariam desatualizadas.** No sorteio, os cortes das faixas vêm de pacientes de todos os anos, com abandono médio de 17,1%. Com o risco maior de 2023, 34,7% dos pacientes cairiam nas faixas Alto e Muito alto, cerca de 4.000 pacientes acima da capacidade de 30%. Com os cortes definidos em 2022, o ano mais próximo, o excesso foi de cerca de 1.700 pacientes.

## 7. O que diz a literatura

**Guias de modelos de predição em saúde.** O TRIPOD, guia internacional para relatar modelos de predição clínica, separa a divisão aleatória (tipo 2a) da divisão não aleatória, por local ou por tempo (tipo 2b). O texto explica que a divisão aleatória é uma validação interna, porque as duas partes só diferem por acaso, e descreve a divisão por tempo como um desenho mais forte, por permitir diferenças reais entre os dados de desenvolvimento e os de avaliação. Diz ainda que, com amostra grande, a alternativa melhor ao sorteio é dividir por tempo (Moons et al., 2015). Steyerberg (2018) conclui que a divisão aleatória deveria ser abandonada na validação de modelos de predição e que, em bases grandes, o interesse deve passar a ser medir como o desempenho varia entre cenários. Uma forma de fazer isso é a validação interna-externa, que deixa de fora uma parte da base de cada vez; Steyerberg e Harrell (2016) citam a divisão por hospital ou por período como opções. É o que a seção 3 faz, com cada ano no papel de cenário.

**Aprendizado de máquina em geral.** Sortear treino e teste supõe que os pacientes futuros vêm da mesma distribuição dos pacientes do passado. Quando a distribuição muda com o tempo, o que a literatura chama de dataset shift, essa suposição deixa de valer, e isso inclui problemas de classificação (Moreno-Torres et al., 2012). Kapoor e Narayanan (2023), num levantamento de casos de vazamento que atingiram 294 artigos de 17 áreas, classificam como vazamento temporal (L3.1) avaliar um modelo que prevê o futuro com dados anteriores aos do treino, que é o que acontece no sorteio. Roberts et al. (2017) mostram que, quando os dados têm estrutura no tempo, a validação aleatória subestima o erro e recomendam dividir em blocos, por exemplo por ano. Na saúde, Nestor et al. (2019) mostraram, com dados de UTI, que modelos treinados com anos anteriores perdem desempenho nos anos seguintes, e criticam as avaliações que separam treino e teste sem considerar a data do atendimento.

**Mudança de nível ao longo do tempo.** Davis et al. (2017) acompanharam modelos de lesão renal aguda por nove anos: a capacidade de ordenar os pacientes se manteve, mas a calibração piorou conforme a taxa do desfecho mudou, e a recomendação foi atualizar o modelo quando a deriva aparece. Janssen et al. (2008) mostraram que métodos simples de recalibração melhoram a calibração tanto quanto revisões mais extensas do modelo. A revisão de Guo et al. (2021) encontrou que retreinar e recalibrar foram as estratégias mais usadas contra a mudança ao longo do tempo e que preservaram a calibração.

**Estudo brasileiro com o SINAN.** Rodrigues et al. (2024) previram o abandono com dados do SINAN de 2015 a 2022 e obtiveram AUC entre 0,71 e 0,72, dividindo os pacientes entre treino e teste sem separar por ano e com as classes balanceadas. O estudo não avaliou o modelo em anos posteriores ao treino nem discute a alta do abandono no período.

## 8. Decisão

**Mantidos:** a divisão tripla por ano (treino 2015 a 2021, validação 2022, teste 2023) e a variável `ANO`.

- O sorteio daria números melhores, que não se confirmam no ano seguinte: superestimou o desempenho em 7 de 7 anos e escondeu o erro de nível.
- O `ANO` não projeta tendência: depois de 2022, a previsão é a mesma para qualquer ano.
- Tirar o `ANO` não deixa o modelo mais seguro. Ele passa a supor um nível mais antigo, a média dos anos de treino, e ordena os pacientes um pouco pior.

**O que muda:**

- **Avaliação ano a ano.** O script `pipeline/avaliar_divisao_e_ano.py` repete o treino e o teste para cada ano de 2016 a 2023. O desempenho deixa de depender de um único ano de teste, o que atende à preocupação de não basear a conclusão só em 2023.
- **Acompanhamento do nível.** A cada ano fechado no SINAN: medir a probabilidade média prevista para os pacientes daquele ano e comparar com o abandono real. Diferença acima de 1 ponto percentual, o mesmo limite usado nos requisitos para as faixas de risco, leva ao retreino com o ano novo e ao recálculo das faixas. Se o abandono parar de subir ou cair, é esse acompanhamento que vai mostrar, e o retreino ajusta o nível.
- **Próximo teste.** Quando os casos de 2024 estiverem fechados no SINAN, medir o modelo atual nesse ano, que nenhuma etapa do projeto usou. Será a primeira medição do modelo do sistema dois anos depois do treino e a primeira aplicação do acompanhamento de nível.

## Referências

CHEN, T.; GUESTRIN, C. XGBoost: a scalable tree boosting system. In: ACM SIGKDD INTERNATIONAL CONFERENCE ON KNOWLEDGE DISCOVERY AND DATA MINING, 22., 2016. *Proceedings* [...]. New York: ACM, 2016. p. 785-794. doi:10.1145/2939672.2939785.

DAVIS, S. E. et al. Calibration drift in regression and machine learning models for acute kidney injury. *Journal of the American Medical Informatics Association*, v. 24, n. 6, p. 1052-1061, 2017. doi:10.1093/jamia/ocx030.

GUO, L. L. et al. Systematic review of approaches to preserve machine learning performance in the presence of temporal dataset shift in clinical medicine. *Applied Clinical Informatics*, v. 12, n. 4, p. 808-815, 2021. doi:10.1055/s-0041-1735184.

HASTIE, T.; TIBSHIRANI, R.; FRIEDMAN, J. *The elements of statistical learning*: data mining, inference, and prediction. 2. ed. New York: Springer, 2009. Cap. 9 e 10.

JANSSEN, K. J. M. et al. Updating methods improved the performance of a clinical prediction model in new patients. *Journal of Clinical Epidemiology*, v. 61, n. 1, p. 76-86, 2008.

KAPOOR, S.; NARAYANAN, A. Leakage and the reproducibility crisis in machine-learning-based science. *Patterns*, v. 4, n. 9, 100804, 2023. doi:10.1016/j.patter.2023.100804.

MOONS, K. G. M. et al. Transparent Reporting of a multivariable prediction model for Individual Prognosis Or Diagnosis (TRIPOD): explanation and elaboration. *Annals of Internal Medicine*, v. 162, n. 1, p. W1-W73, 2015. doi:10.7326/M14-0698.

MORENO-TORRES, J. G. et al. A unifying view on dataset shift in classification. *Pattern Recognition*, v. 45, n. 1, p. 521-530, 2012. doi:10.1016/j.patcog.2011.06.019.

NESTOR, B. et al. Feature robustness in non-stationary health records: caveats to deployable model performance in common clinical machine learning tasks. *Proceedings of Machine Learning Research*, v. 106, p. 381-405, 2019.

ROBERTS, D. R. et al. Cross-validation strategies for data with temporal, spatial, hierarchical, or phylogenetic structure. *Ecography*, v. 40, n. 8, p. 913-929, 2017. doi:10.1111/ecog.02881.

RODRIGUES, M. M. S. et al. Machine learning algorithms using national registry data to predict loss to follow-up during tuberculosis treatment. *BMC Public Health*, v. 24, 1385, 2024. doi:10.1186/s12889-024-18815-0.

STEYERBERG, E. W. Validation in prediction research: the waste by data splitting. *Journal of Clinical Epidemiology*, v. 103, p. 131-133, 2018. doi:10.1016/j.jclinepi.2018.07.010.

STEYERBERG, E. W.; HARRELL, F. E. Prediction models need appropriate internal, internal-external, and external validation. *Journal of Clinical Epidemiology*, v. 69, p. 245-247, 2016. doi:10.1016/j.jclinepi.2015.04.005.

## Como reproduzir

```
python pipeline/avaliar_divisao_e_ano.py
```

Roda depois do passo 4 (`treinar_modelo.py`), porque o teste da seção 2 usa o modelo salvo em `modelo/`. Leva cerca de meia hora. Com `RAPIDO=1`, roda em poucos minutos, com menos árvores e só duas configurações na busca, para testar o código. Os resultados ficam em `resultados/divisao_e_ano/`: `resultados.json`, as tabelas `origem_movel.csv`, `estimativas.csv` e `busca_sorteio.csv` e as figuras usadas aqui.
