# Validação e comparação de modelos

Neste documento estão as mudanças feitas no modelo de risco de abandono depois da última reunião: a divisão dos dados em treino, validação e teste, a preparação dos dados para outros algoritmos, as métricas de avaliação, o controle de overfitting com grid search e random search e a comparação do XGBoost com outros modelos. O modelo usado pela API já foi atualizado com o resultado.

## 1. Resumo

| Tema | O que foi feito | Resultado |
|---|---|---|
| Divisão dos dados | Separação em treino (2015 a 2021), validação (2022) e teste (2023) | Todas as escolhas passaram a ser feitas na validação, e o teste ficou reservado para a avaliação final |
| Preparação dos dados | Variáveis de texto convertidas em números e padronizadas para os modelos que exigem | Necessária para o SVM. No XGBoost não muda o resultado |
| Métricas | AUC, recall, precisão, acurácia e matriz de confusão para todos os modelos | O modelo escolhido encontra 63,5% dos pacientes que abandonaram, priorizando 30% dos pacientes |
| Overfitting | Comparação entre treino e validação, com grid search e random search | Nenhum sinal de overfitting no modelo escolhido. O ajuste melhorou um pouco todas as métricas |
| Comparação de modelos | XGBoost, regressão logística, árvore de decisão, random forest e SVM | O XGBoost foi o melhor em todas as métricas e continua sendo o modelo do sistema |

## 2. Como ler os números

Cada modelo foi testado com os 85.618 pacientes de 2023, que ele não viu durante o treino. Para transformar a probabilidade em decisão, cada modelo prioriza os 30% de pacientes com maior risco (25.686 pessoas), perto da cobertura de TDO no país: fizeram TDO 30,4% dos casos novos de tuberculose pulmonar de 2021 e 33,3% dos de 2024, segundo os boletins epidemiológicos de tuberculose do Ministério da Saúde de março de 2023 e de março de 2026. Exceto quando indicado, todos os números deste documento são desse teste.

| Métrica | O que mede |
|---|---|
| AUC | Se o modelo coloca quem abandona à frente de quem cura na lista de risco. Vai de 0,5 (equivale a sortear) a 1 (perfeito) e não depende de quantos pacientes são priorizados |
| Recall | Dos pacientes que abandonaram, quantos estavam entre os priorizados |
| Precisão | Dos pacientes priorizados, quantos abandonaram |
| Acurácia | Quantos pacientes, no total, o modelo classificou certo |
| Especificidade | Dos pacientes que curaram, quantos ficaram fora da priorização |

O recall é a métrica mais importante para o sistema, porque cada paciente que abandona e fica fora da priorização continua doente e transmitindo a doença. Mas ele só pode ser comparado com a mesma quantidade de pacientes priorizados: se todos forem priorizados, qualquer modelo tem recall de 100%.

## 3. Divisão dos dados

![Taxa de abandono por ano e divisão adotada](../resultados/comparacao_modelos/divisao_dados.png)

| Parte | Anos | Pacientes | Abandono | Para que serve |
|---|---|---|---|---|
| Treino | 2015 a 2021 | 504.903 (75%) | 16,6% | Treinar os modelos |
| Validação | 2022 | 81.009 (12%) | 20,4% | Escolher hiperparâmetros, modelo e faixas de risco |
| Teste | 2023 | 85.618 (13%) | 21,7% | Avaliação final, usada uma única vez |

Depois das escolhas, o modelo final é treinado de novo com treino e validação juntos (2015 a 2022) e só então avaliado no teste. Esse retreino faz diferença porque o abandono cresce todo ano e 2022 é o ano mais parecido com 2023: com os mesmos parâmetros, incluir 2022 no treino aumenta a AUC no teste de 0,783 para 0,786.

### Por que não sortear os pacientes em 70/15/15

O sorteio não gera um modelo ruim. O problema é que ele avalia o modelo de um jeito diferente do uso real, e isso engana na hora de escolher e de medir o resultado.

**1. No uso real, o sistema sempre prevê pacientes do futuro.** O modelo é treinado com os anos que já passaram e usado com os pacientes notificados depois. A divisão por ano reproduz isso: treina com o passado e testa num ano que o modelo nunca viu. No sorteio, pacientes de 2023 vão para o treino e pacientes de 2015 vão para o teste, e o modelo é avaliado num período que já conhece, o que nunca acontece na prática.

**2. O sorteio esconde a alta do abandono.** O abandono subiu de 14,8% em 2015 para 21,7% em 2023, e com o sorteio essa tendência desaparece:

| Divisão | Abandono no treino | Abandono no teste |
|---|---|---|
| Sorteio 70/15/15 | 17,7% | 17,7% |
| Por ano | 16,6% | 21,7% |

O sistema vai encontrar a situação da segunda linha: pacientes com mais risco do que os do treino. Só a divisão por ano testa se o modelo funciona nessa situação. Foi assim que se viu, por exemplo, que as faixas de risco definidas em 2022 reúnem 32% dos pacientes de 2023, e não 30% (seção 8). Com o sorteio, isso não apareceria.

**3. A validação sorteada promete mais do que o modelo entrega.** A AUC na validação foi de 0,792 com o sorteio, contra 0,781 na divisão por ano. Usar a validação sorteada para escolher hiperparâmetros e modelo levaria a esperar um resultado melhor do que o sistema vai ter.

Para medir esse otimismo diretamente, um modelo foi treinado com 70% dos pacientes de 2015 a 2022, sorteados, e avaliado em dois grupos:

| Avaliado em | AUC |
|---|---|
| 15% sorteados do mesmo período (2015 a 2022) | 0,787 |
| Pacientes de 2023, o ano seguinte | 0,785 |

Nesta base a diferença é pequena (0,002): o sorteio não erra por muito, mas erra sempre para o lado otimista e esconde a mudança no nível de risco. Como os resultados com a divisão por ano são praticamente os mesmos e ela simula o uso real, ela foi a escolhida. A divisão por ano não melhora o modelo; ela torna a avaliação fiel ao uso real.

A divisão por ano ficou em 75/12/13, perto da proporção 70/15/15. Também foi testada uma divisão 70/15/15 pela data de notificação, que corta no meio de 2021 e de 2022, com resultado parecido. A divisão por ano completo foi mantida porque permite comparar com os resultados anteriores, que também usavam 2023 como teste, e combina com o retreino anual previsto para o modelo.

## 4. Preparação dos dados

O XGBoost aceita texto e campos vazios diretamente. Os outros modelos (regressão logística, árvore de decisão, random forest e SVM) precisam de uma tabela só com números e sem campos vazios. Para eles, os dados passam por três etapas, calculadas apenas com os dados de treino:

1. **Texto em número:** cada categoria vira uma coluna de 0 e 1. Por exemplo, `SEXO` vira as colunas "Masculino" e "Feminino". O campo vazio vira a categoria "Ignorado". As 16 variáveis de texto viram 91 colunas.
2. **Campos vazios nas variáveis numéricas:** recebem a mediana do treino, e uma coluna extra registra que o campo estava vazio. 39,5% dos pacientes têm pelo menos um campo vazio.
3. **Padronização:** cada variável numérica passa a ter média 0 e desvio padrão 1. O volume de casos do município, que vai de 1 a quase 45 mil, passa antes por logaritmo.

Efeito da padronização, medido na validação (2022):

| Modelo | AUC sem padronizar | AUC com padronização |
|---|---|---|
| XGBoost | 0,781 | 0,781 |
| SVM linear | 0,749 | 0,758 |

No XGBoost a AUC é exatamente a mesma. Árvores separam os pacientes por limites, como "idade menor que 35", e mudar a escala da variável muda só o valor do limite, não quais pacientes ficam de cada lado. No SVM a padronização é necessária, porque ele mede distâncias, e uma variável de escala grande, como o volume de casos, dominaria as outras.

## 5. Comparação dos modelos

Cada modelo teve seus hiperparâmetros escolhidos na validação (seção 7), foi treinado de novo com 2015 a 2022 e testado em 2023, do mesmo jeito que o modelo da API. Todos priorizam os mesmos 30% de pacientes.

| Modelo | AUC | Recall | Precisão | Acurácia | Abandonos encontrados |
|---|---|---|---|---|---|
| XGBoost ajustado (modelo atual da API) | 0,789 | 63,5% | 46,0% | 75,9% | 11.806 |
| XGBoost com os parâmetros anteriores | 0,786 | 63,3% | 45,8% | 75,8% | 11.760 |
| Random forest | 0,781 | 62,5% | 45,2% | 75,4% | 11.622 |
| SVM com kernel RBF aproximado (Nyström) | 0,779 | 62,5% | 45,2% | 75,4% | 11.609 |
| Regressão logística | 0,764 | 60,5% | 43,8% | 74,6% | 11.242 |
| Árvore de decisão | 0,763 | 60,7% | 43,8% | 74,6% | 11.277 |
| SVM linear | 0,763 | 60,4% | 43,7% | 74,5% | 11.226 |
| SVM com kernel RBF (20 mil pacientes) | 0,734 | 59,5% | 43,0% | 74,1% | 11.057 |

Em 2023, 18.586 pacientes abandonaram o tratamento. A coluna "Abandonos encontrados" mostra quantos deles cada modelo colocou entre os priorizados.

![AUC e recall de cada modelo](../resultados/comparacao_modelos/comparacao_metricas.png)

As barras do gráfico são o intervalo de confiança de 95%, calculado com 1.000 reamostras dos pacientes de teste. Comparando os modelos nas mesmas reamostras, a vantagem de AUC do XGBoost ajustado sobre cada um dos outros fica acima de zero em todo o intervalo de confiança, inclusive sobre o XGBoost com os parâmetros anteriores. Ou seja, a diferença se mantém mesmo variando os pacientes de teste.

Na prática, com a mesma capacidade de acompanhamento, trocar o XGBoost pelo random forest, o segundo colocado, deixaria de fora 184 pacientes que abandonaram o tratamento em 2023.

### SVM

O SVM foi testado de três formas, porque a versão com kernel RBF não roda com a base inteira:

- **Kernel RBF:** o tempo cresce com o quadrado do número de pacientes. Com apenas 20 mil pacientes (3% do treino), treinar e prever os 85 mil pacientes de teste já leva mais de um minuto, enquanto o XGBoost ajustado treina com todos os 586 mil pacientes em 50 segundos. Com a base inteira, seria inviável. Treinado com 20 mil pacientes, ficou em último lugar.
- **Kernel RBF aproximado (método de Nyström):** aproxima o kernel e permite usar todos os pacientes. Foi o melhor SVM, mas ainda ficou abaixo do XGBoost, e precisou de cerca de 6 minutos e 16 GB de memória para treinar.
- **SVM linear:** rápido, mas com resultado parecido com o da regressão logística.

Além disso, o SVM não calcula probabilidade, que o sistema mostra ao profissional de saúde, nem a contribuição de cada fator, que o sistema usa para explicar o risco de cada paciente. No XGBoost as duas coisas vêm do próprio modelo.

## 6. Matriz de confusão do modelo escolhido

XGBoost ajustado, pacientes de 2023, priorizando 30%:

| | Priorizado | Não priorizado | Total |
|---|---|---|---|
| Abandonou | 11.806 | 6.780 | 18.586 |
| Curou | 13.880 | 53.152 | 67.032 |
| Total | 25.686 | 59.932 | 85.618 |

| Taxa | Valor | Conta |
|---|---|---|
| Recall | 63,5% | 11.806 de 18.586 que abandonaram foram priorizados |
| Precisão | 46,0% | 11.806 dos 25.686 priorizados abandonaram |
| Especificidade | 79,3% | 53.152 dos 67.032 que curaram ficaram fora da priorização |
| Taxa de falsos positivos | 20,7% | 13.880 dos 67.032 que curaram foram priorizados |
| Taxa de falsos negativos | 36,5% | 6.780 dos 18.586 que abandonaram ficaram de fora |
| Acurácia | 75,9% | 64.958 dos 85.618 pacientes classificados certo |

### Por que a acurácia não é usada para escolher o modelo

Em 2023, 78,3% dos pacientes curaram. Um "modelo" que diz que ninguém abandona acerta 78,3% sem encontrar nenhum abandono. Com o corte padrão de 50% de probabilidade, o XGBoost chega a 81,3% de acurácia, mas prioriza só 10,7% dos pacientes e encontra 31,7% dos abandonos. Priorizando 30%, a acurácia cai para 75,9%, mas o recall sobe para 63,5%. Por isso a acurácia é mostrada, mas a escolha do modelo usa a AUC e o recall.

### Recall conforme a quantidade de pacientes priorizados

| Pacientes priorizados | 10% | 20% | 30% | 40% | 50% |
|---|---|---|---|---|---|
| Recall | 30,0% | 49,8% | 63,5% | 73,6% | 81,5% |
| Precisão | 65,1% | 54,1% | 46,0% | 40,0% | 35,4% |

## 7. Overfitting e ajuste dos hiperparâmetros

Overfitting é quando o modelo decora os dados de treino: o resultado no treino continua melhorando enquanto o resultado em pacientes novos piora. Para medir isso, foi comparada a AUC no treino com a AUC na validação.

![Curvas de treino e validação](../resultados/comparacao_modelos/overfitting.png)

A árvore de decisão mostra o problema com clareza: sem limite de profundidade, ela acerta tudo no treino (AUC 1,000) e muito pouco na validação (0,594). No XGBoost, mostrado na figura com a configuração anterior, a curva é mais estável: a validação atinge o máximo perto de 300 árvores e cai devagar depois disso.

| Modelo | AUC no treino | AUC na validação |
|---|---|---|
| Árvore de decisão sem limite de profundidade | 1,000 | 0,594 |
| Árvore de decisão escolhida (profundidade 14, mínimo de 1.000 pacientes por folha) | 0,774 | 0,759 |
| XGBoost ajustado | 0,814 | 0,784 |

A diferença de 0,03 no XGBoost é esperada: o modelo já viu os pacientes de treino, e a validação é de um ano posterior, com mais abandono. Um problema apareceria como queda do resultado da validação para o teste, e isso não aconteceu: o modelo final teve AUC de 0,789 no teste. O treino do modelo agora faz essa verificação toda vez que é executado.

### Grid search e random search

Os hiperparâmetros de cada modelo foram escolhidos testando várias configurações e ficando com a de maior AUC na validação. O grid search testa todas as combinações de uma lista de valores. O random search sorteia combinações dentro de faixas de valores. Ao todo foram testadas 84 configurações:

| Modelo | Busca | Configurações | Melhor AUC na validação |
|---|---|---|---|
| XGBoost | grid search e random search | 37 | 0,784 |
| Random forest | random search | 6 | 0,775 |
| SVM com kernel RBF aproximado | grid search | 3 | 0,772 |
| Regressão logística | grid search | 4 | 0,759 |
| Árvore de decisão | grid search | 24 | 0,759 |
| SVM linear | grid search | 4 | 0,758 |
| SVM com kernel RBF (20 mil pacientes) | grid search | 6 | 0,719 |

No XGBoost, a melhor configuração veio do random search: taxa de aprendizado 0,025, profundidade 6 e mais regularização que a configuração anterior. O número de árvores foi definido por parada antecipada: o treino para quando a AUC da validação deixa de melhorar por 50 árvores seguidas, o que aconteceu com 1.156 árvores. Na validação, a AUC subiu de 0,781, com a configuração anterior, para 0,784.

## 8. Modelo anterior e modelo atual da API

| | Modelo anterior | Modelo atual |
|---|---|---|
| Hiperparâmetros | 200 árvores, taxa de aprendizado 0,1, escolhidos sem validação | 1.156 árvores, taxa de aprendizado 0,025, escolhidos na validação |
| Anos de treino | 2015 a 2022 | 2015 a 2022 |
| AUC | 0,786 | 0,789 |
| Recall | 63,3% | 63,5% |
| Precisão | 45,8% | 46,0% |
| Acurácia | 75,8% | 75,9% |
| Abandonos encontrados | 11.760 | 11.806 |
| Probabilidade média prevista (abandono real: 21,7%) | 21,4% | 21,4% |
| Tamanho do arquivo do modelo | 1,6 MB | 8,6 MB |
| Tempo de uma previsão com explicação | 1,4 ms | 7,3 ms |

O modelo atual é melhor em todas as métricas, mas por pouco: em 2023, ele encontraria 46 pacientes a mais entre os que abandonaram, com a mesma capacidade de acompanhamento. O arquivo maior e o tempo de previsão continuam muito abaixo do limite de 1 segundo definido nos requisitos.

As faixas de risco também passaram a ser definidas na validação: Alto e Muito alto reúnem os 30% de maior risco de 2022. Como o abandono subiu de 2022 para 2023, essas faixas reuniram 32% dos pacientes de 2023 e encontraram 65,7% dos abandonos. As faixas são recalculadas a cada retreino.

## 9. Conclusões

- A divisão em treino (2015 a 2021), validação (2022) e teste (2023) foi adotada. A validação escolhe hiperparâmetros, modelo e faixas de risco, o teste é usado só na avaliação final, e o modelo final é treinado com 2015 a 2022.
- O XGBoost continua sendo o modelo do sistema: foi o melhor em AUC, recall, precisão e acurácia, comparado com regressão logística, árvore de decisão, random forest e SVM.
- Os hiperparâmetros escolhidos pelo random search foram levados para a API.
- A padronização é aplicada nos modelos que precisam dela. No XGBoost ela não muda o resultado.
- A avaliação passa a mostrar AUC, recall, precisão, acurácia e as taxas da matriz de confusão. A acurácia não é usada para escolher o modelo.
- Não há sinal de overfitting no modelo escolhido. O número de árvores é definido pela parada antecipada, e cada treino compara a AUC da validação com a do teste.

## Como reproduzir

```bash
python pipeline/comparar_modelos.py   # comparação completa: cerca de uma hora e até 16 GB de memória
python pipeline/treinar_modelo.py     # treina o modelo da API
```

As tabelas completas, com todas as métricas de todos os modelos, estão em `resultados/comparacao_modelos/`.
