# Guia de estudo: a análise dos dados do SIRA-TB

Este guia resume o que fizemos com os dados, do arquivo bruto do SINAN até as 25 variáveis do modelo: o que tratamos e por quê, como tratamos, o que decidimos não tratar, o que criamos e como escolhemos as variáveis. Cada decisão vem com o número que a sustenta. O detalhe completo está em `docs/tratamento_e_variaveis.md`, e o código, em `pipeline/`.

## 1. O caminho dos dados em uma página

| Passo | Script | O que faz | Resultado |
|---|---|---|---|
| 1 | `baixar_tuberculose.py` | Baixa os microdados de tuberculose do SINAN de 2014 a 2023. O ano de 2016 não vinha pela biblioteca e foi baixado à mão, em formato DBC | 928.625 registros e 97 colunas |
| 2 | `tratar_tuberculose.py` | Filtra período e desfecho, limpa os códigos, tira colunas e cria as variáveis derivadas | 671.530 registros e 37 colunas |
| 3 | `remover_variaveis.py` | Seleção de variáveis | 29 colunas |
| 4 | `treinar_modelo.py` | Transforma o município em duas variáveis, treina o modelo e define as faixas de risco | modelo com 25 variáveis |

O caminho dos registros:

| Etapa | Registros |
|---|---|
| Arquivo bruto | 928.625 |
| Notificações de 2015 a 2023 | 840.432 |
| Só com desfecho de cura ou abandono | 671.575 |
| Sem registros repetidos (45 a menos) | 671.530 |

E o das colunas: 97 no bruto, 67 retiradas e 7 criadas no tratamento (37 colunas), 8 retiradas na seleção (29 colunas). Das 29, três são datas de controle, duas são códigos de município e uma é o alvo; sobram 23 preditoras. O município de residência vira duas variáveis no treino, e o modelo fica com 25.

## 2. Por que de 2015 a 2023

- **Começa em 2015** porque em 2014 os campos de vulnerabilidade ainda estavam sendo implantados na ficha. Situação de rua estava em branco (ou como 0 ou 9) em 55% das fichas de 2014, contra 12% em 2015; uso de drogas, em 53% contra 11%; benefício do governo, em 86% contra 48%.
- **Termina em 2023** porque foi o último ano baixado. Os casos de um ano só fecham no SINAN depois que o tratamento termina, então 2024 entra no próximo retreino.

## 3. O alvo: o que é abandono aqui

O alvo `ABANDONO` vem da situação de encerramento do caso (`SITUA_ENCE`): cura vira 0 e abandono vira 1. Todo o resto sai, porque não é nem cura nem abandono:

| Encerramento | Registros de 2015 a 2023 | Por que saiu |
|---|---|---|
| Cura | 552.563 | fica, como 0 |
| Abandono | 119.012 | fica, como 1 |
| Óbito (por tuberculose ou outra causa) | 69.703 | não é cura nem abandono |
| Transferência | 51.186 | o desfecho é desconhecido |
| Resistência, mudança de esquema e falência (códigos 7, 8 e 9) | 16.316 | falha do tratamento, não abandono |
| Código 10 | 7.418 | fora de cura e abandono |
| Sem encerramento registrado (em branco ou 0) | 24.234 | o caso não tem desfecho |

No fim, 17,7% dos 671.530 casos são abandono. A base é desbalanceada: para cada paciente que abandona, há mais de quatro que curam.

## 4. O que tiramos da base e por quê (67 colunas)

Uma coluna saiu quando cumpria pelo menos uma destas condições:

| Grupo | Colunas | A regra | Exemplos |
|---|---|---|---|
| A. Vazamento temporal | 26 | Só é preenchida durante ou depois do tratamento | situação no 9º e no 12º mês, baciloscopias de acompanhamento, data de encerramento, tratamento supervisionado (TDO) |
| B. Administrativas | 20 | Não descreve o paciente nem a doença | datas de digitação e de transmissão, indicador de duplicidade, campos 100% vazios ou constantes |
| C. Descontinuadas | 18 | Saíram da ficha de 2018: preenchidas até 2017 e 100% vazias de 2019 em diante | esquema de remédios prescrito, prova tuberculínica, ocupação |
| D. Preenchimento instável | 1 | O preenchimento muda sem motivo real | localização extrapulmonar: cerca de 85% vazia em todos os anos, menos em 2019, com 3% |
| E. Redundantes | 2 | A mesma informação já está em outra coluna | Aids (já está na sorologia para HIV), reingresso após abandono (já está no tipo de entrada) |

**Por que o vazamento é o ponto mais importante.** O modelo estima o risco no dia da notificação. Um campo preenchido depois disso não existiria na hora real da previsão: com ele, o modelo iria muito bem no teste e não serviria para nada na prática.

**O caso do TDO.** Os campos de tratamento supervisionado dizem se o paciente recebeu TDO, que é justamente o que o sistema ajuda a distribuir. Se ficassem, o modelo aprenderia que quem recebe TDO abandona menos, e depois seria usado para decidir quem recebe TDO: um círculo. Além disso, os dois campos já estavam quase vazios (99,9% em branco de 2021 em diante em um deles, 75% depois de 2018 no outro).

**Por que tirar as descontinuadas.** O sistema vai receber fichas no formato atual. Uma variável que não existe mais na ficha não teria onde ser preenchida.

## 5. O que corrigimos

| Problema | O que fizemos | Por quê |
|---|---|---|
| Os códigos 0 (em branco) e 9 (ignorado) apareciam como categorias | Viraram valor nulo | Como categoria, o modelo aprenderia o jeito de preencher de cada unidade, e não o paciente. Isso também alinhou as duas versões da ficha: no benefício do governo, a diferença de distribuição entre as duas eras caiu de 43% para 3% |
| Na escolaridade, 0 quer dizer analfabeto | Exceção à regra acima: a escolaridade ficou como escala de 0 a 8 | A regra geral apagaria 37.311 registros, justamente do grupo mais vulnerável. Como número, a árvore aprende a ordem |
| A idade vem num código de quatro dígitos | Decodificamos (4048 vira 48 anos; 3011 vira 11 meses, ou 0 anos). Unidade inválida ou mais de 120 anos vira nulo | O primeiro dígito é a unidade (hora, dia, mês ou ano) |
| O arquivo de 2016 trazia município com 6 dígitos, e os outros, com 7 | Cortamos todos para 6 dígitos e validamos | O mesmo município contava duas vezes: eram 8.470 municípios, mais que os 5.570 do país. Depois, 5.174 de notificação e 5.322 de residência, e exatamente 27 UFs |
| O arquivo de 2016 trazia datas em outro formato | Conversão com o formato alternativo | A conversão falhava calada: 97% das datas de 2016 viravam nulo |
| Datas "sem data" do DATASUS (1899-12-30 e 1900-01-01) | Viraram nulo | Não são datas reais |
| 45 datas de início de tratamento em anos impossíveis (1922, 2002, 2025, 2026) | Datas fora de 2014 a 2024 viram nulo | Erro de digitação. O limite vai até 2024 porque um caso notificado no fim de 2023 pode começar o tratamento no ano seguinte |
| 5 homens com trimestre de gestação preenchido | Campo anulado nesses casos | Incoerência de registro |
| 45 registros repetidos | Removidos | Duplicidade |

## 6. O que decidimos não tratar, e por quê

Deixar um dado como está também é uma decisão, e cada uma destas foi medida.

**Não preenchemos os valores ausentes.** O branco é informação. Em situação de rua, o abandono é de 16,3% entre quem respondeu "não" e de 18,4% entre os brancos; em uso de drogas, 21,3% nas fichas em branco contra 17,5% nas preenchidas. Preencher com a moda trataria os dois grupos como iguais. O XGBoost aprende sozinho, em cada divisão da árvore, para que lado mandar os vazios. Só para comparar com regressão logística, árvore, random forest e SVM, que não aceitam vazio, foi preciso preencher: nas categóricas o vazio virou "Ignorado", e nas numéricas, a mediana do treino, com uma coluna avisando que estava vazio.

**Não corrigimos datas fora de ordem.** Medimos: diagnóstico depois da notificação em 0,45% dos casos, tratamento antes do diagnóstico em 0,31% e tratamento mais de um ano depois do diagnóstico em 0,47%. Tratar antes da confirmação do laboratório é prática clínica comum, e a notificação pode vir antes do diagnóstico final. Corrigir apagaria informação verdadeira.

**Não normalizamos para o XGBoost.** Árvores não usam distância, e a padronização não mudou nada (AUC de 0,781 com e sem). Ela foi usada só nos modelos que dependem de distância, como o SVM linear, que subiu de 0,749 para 0,758.

**Não balanceamos as classes.** Testamos a ponderação de classes:

| Configuração | AUC | Probabilidade média prevista | Brier |
|---|---|---|---|
| Com ponderação | 0,7859 | 47,2% | 0,2086 |
| Sem ponderação | 0,7873 | 21,4% | 0,1348 |

Com abandono real de 21,7% em 2023, a versão ponderada daria a cada paciente, em média, mais que o dobro do risco real. Como o sistema mostra a probabilidade para a equipe, ela precisa estar na medida certa.

**Não usamos o código do município como categoria.** Com mais de cinco mil categorias, o modelo decora municípios raros: a AUC caiu de 0,7760 (sem município) para 0,7728. O município entrou de outro jeito (seção 7).

**Não tiramos valores extremos.** Só anulamos o que era impossível (idade acima de 120 anos, intervalo entre diagnóstico e tratamento fora de -30 a 365 dias, datas fora do período). O resto pode ser um paciente real.

## 7. Variáveis que criamos

| Variável | Como foi feita | Por quê | Está no modelo? |
|---|---|---|---|
| `ABANDONO` | Da situação de encerramento: abandono 1, cura 0 | É o alvo | é o alvo |
| `IDADE` | Decodificada do código de quatro dígitos | O código bruto não é uma idade | sim |
| `DIAS_DIAG_TRAT` | Dias entre diagnóstico e início do tratamento, de -30 a 365 | Mede atraso para começar o tratamento. A mediana é 0: quase sempre começa no mesmo dia | sim |
| `MES_NOTIFICACAO` | Mês da data de notificação | Captar efeito da época do ano | sim |
| `QTD_VULNERABILIDADES` | Conta quantos de sete fatores o paciente tem: álcool, drogas, tabaco, doença mental, situação de rua, privação de liberdade e imigração | Mostra o efeito de acumular fatores, que a árvore só veria juntando sete variáveis | sim |
| `VULNERAB_NAO_INFORMADAS` | Conta quantos desses sete campos estão em branco | Branco não é "não": sem ela, um paciente sem informação contaria igual a quem declarou não ter nenhum fator | não: saiu na seleção |
| `REINGRESSO_APOS_ABANDONO` | Separava a categoria "reingresso após abandono" do tipo de entrada | É o preditor mais forte: 51,4% de abandono, contra 14,6% nos demais | não: era repetida |

O abandono sobe a cada vulnerabilidade a mais:

| Vulnerabilidades | Casos | Abandono |
|---|---|---|
| 0 | 372.964 | 12,2% |
| 1 | 154.498 | 19,2% |
| 2 | 77.228 | 27,7% |
| 3 | 44.007 | 35,4% |
| 4 | 14.237 | 36,4% |
| 5 | 923 | 47,6% |

E o branco também carrega risco: com os sete campos preenchidos, 17,3% de abandono; com seis em branco, 25,3%. Quando os sete estão em branco (7.621 casos), a contagem de vulnerabilidades fica nula, e não zero.

**Um erro que pegamos no caminho.** As duas contagens precisam ser feitas depois de traduzir os códigos para texto, porque a tradução transforma em nulo os códigos que não estão no dicionário. Feitas antes, 6.282 registros ficavam com uma vulnerabilidade não informada a menos.

### O município: duas variáveis criadas no treino

O código do município de residência virou duas variáveis numéricas:

- `VOL_MUN_RES`: quantos casos o município teve nos anos de treino.
- `TX_MUN_RES`: a taxa histórica de abandono do município, suavizada.

| Forma de usar o município | AUC no teste de 2023 |
|---|---|
| Sem município | 0,7760 |
| Código como categoria | 0,7728 |
| Só o volume de casos | 0,7846 |
| Só a taxa de abandono | 0,7848 |
| Volume e taxa | 0,7859 |

O ganho se repetiu com teste em 2021 (de 0,7605 para 0,7729) e em 2022 (de 0,7705 para 0,7815). O volume, que nem usa o desfecho, já traz quase todo o ganho: ele funciona como sinal do porte e da urbanização do município.

**Por que essas duas são calculadas no treino, e não no tratamento.** A taxa usa o desfecho. Calculada na base inteira, ela levaria os abandonos de 2023, que são o teste, para dentro do modelo. Por isso as duas usam só os anos de treino. Dentro do treino, a taxa é calculada em cinco partes, para cada paciente receber uma taxa que não usa o próprio desfecho.

**Por que suavizar a taxa.** Um município com três casos e um abandono teria 33% de taxa. A fórmula puxa municípios pequenos para a média nacional:

> TX = (abandonos + 50 vezes a média nacional) ÷ (casos + 50)

Com ela, o município de três casos fica perto de 18%, e um de cinco mil casos mantém a própria taxa. O valor 50 não muda a AUC (0,7864 sem suavizar, 0,7859 com 50): foi escolhido para a explicação mostrada na tela não dizer "100% de abandono no município" por causa de um caso só. Municípios sem nenhum caso no treino recebem a média nacional.

## 8. O que os dados mostram

**O abandono subiu todos os anos.**

| Ano | Casos | Abandono |
|---|---|---|
| 2015 | 67.935 | 14,8% |
| 2016 | 69.697 | 14,8% |
| 2017 | 73.081 | 15,3% |
| 2018 | 76.511 | 16,0% |
| 2019 | 77.658 | 16,9% |
| 2020 | 68.577 | 18,7% |
| 2021 | 71.444 | 19,7% |
| 2022 | 81.009 | 20,4% |
| 2023 | 85.618 | 21,7% |

A queda no número de casos em 2020 combina com a pandemia, quando os serviços de saúde foram redirecionados. A alta do abandono é contínua, sem saltos que indicariam erro de tratamento. Essa tendência é o motivo da variável `ANO` e da divisão dos dados por ano.

**As variáveis que mais separam quem abandona de quem cura:**

| Variável | Menor taxa | Maior taxa | Diferença |
|---|---|---|---|
| Situação de rua | 16,3% | 54,5% | 38,2 pontos |
| Tipo de entrada | 14,1% | 51,4% | 37,3 pontos |
| Uso de drogas | 13,6% | 36,6% | 23,0 pontos |
| Sorologia para HIV | 15,2% | 30,8% | 15,6 pontos |

**A escolaridade não é linear.** O abandono sobe até a faixa de 5ª a 8ª série (21,2%) e depois cai até o superior completo (6,8%), com os analfabetos em 15,1%. Um modelo linear não pegaria esse formato; a árvore pega.

**Onde a ficha mais falta:**

| Campo | Em branco |
|---|---|
| Histopatologia | 83,6% |
| Recebe benefício social | 40,5% |
| Escolaridade | 25,2% |
| Os sete campos de vulnerabilidade | entre 4,4% e 6,5% cada |

- A histopatologia é falta de registro, e não exame que não se aplica: mesmo nos casos extrapulmonares, em que o exame é indicado, 62,6% estão em branco, e a categoria própria "Não realizado" aparece só em 18.353 fichas.
- As vulnerabilidades faltam em bloco: quando a unidade deixa uma em branco, costuma deixar todas.
- A data de início do tratamento falta cada vez mais: 1,1% em 2015 e 2,6% em 2023.

**A base confere com os números oficiais.** Comparada com o Boletim Epidemiológico de Tuberculose do Ministério da Saúde de março de 2026: sexo masculino 69,5% na base contra 68,4% dos casos de 2025; forma pulmonar 85,8% (mais 2,5% pulmonar e extrapulmonar) contra 86,9% dos casos novos de 2024; coinfecção com HIV 8,4% contra 9,5% dos casos novos de 2023.

**Verificação automática no fim do tratamento**, sem nenhuma falha: zero duplicados, nenhum código 0 ou 9 sobrando nas categóricas, 27 UFs, números dentro das faixas, nenhuma data fora de 2014 a 2024, nenhum homem com gestação e as duas contagens de vulnerabilidade batendo com o recálculo.

## 9. Seleção de variáveis

Depois do tratamento havia 33 variáveis candidatas. Medimos a importância de cada uma de três jeitos, porque cada um tem um ponto fraco:

| Medida | O que mede | Ponto fraco |
|---|---|---|
| Ganho | Quanto a variável reduziu o erro nas divisões das árvores | É medido no treino e favorece variáveis com muitas categorias |
| SHAP | Quanto a variável pesou, em média, na previsão de cada paciente do teste | Mede influência, não perda de desempenho |
| Permutação | Quanto a AUC do teste cai quando a variável é embaralhada | Subestima variáveis parecidas, porque uma cobre a outra |

As mais importantes pela permutação:

| Variável | Queda de AUC ao embaralhar | Ganho |
|---|---|---|
| Tipo de entrada | 0,0346 | 31,6% |
| Idade | 0,0314 | 2,1% |
| Taxa de abandono do município | 0,0280 | 4,4% |
| Privado de liberdade | 0,0200 | 5,7% |
| Número de contatos | 0,0101 | 1,6% |
| Uso de drogas | 0,0093 | 20,9% |
| Sorologia para HIV | 0,0085 | 3,5% |

**O ganho sozinho engana.** Uso de drogas tem 20,9% do ganho, mas é só a sexta pela permutação, porque parte do sinal dela também está na contagem de vulnerabilidades. Com a idade acontece o contrário: 2,1% do ganho e segunda pela permutação.

**O critério para tirar.** Duas condições juntas: queda abaixo de 0,0005 ao embaralhar (o tamanho do ruído do teste) e confirmação retreinando sem o grupo inteiro. Saíram sete:

| Variável | Queda | Observação |
|---|---|---|
| Imigrante | 0,0000 | já entra na contagem de vulnerabilidades |
| Histopatologia | 0,0001 | 83,6% em branco |
| Vulnerabilidades não informadas | 0,0001 | o XGBoost já vê o branco em cada campo |
| Recebe benefício social | 0,0002 | 40,5% em branco |
| Diabetes | 0,0003 | |
| Gestante | 0,0004 | 70,2% "não se aplica" |
| Profissional de saúde | 0,0004 | |

Retreinando sem as sete, a AUC foi de 0,7870 para 0,7868, dentro do ruído. O ganho foi no formulário: cinco campos a menos para preencher. Imigrante continua sendo perguntado porque entra na contagem de vulnerabilidades.

**A UF de notificação, por ser repetida.** A matriz de associação mostrou associação de 0,99 entre a UF de notificação e a de residência, porque 92,9% dos pacientes são notificados no município onde moram. A matriz usa a medida certa para cada par (Spearman entre numéricas, V de Cramér entre categóricas e razão de correlação entre uma de cada tipo). A permutação não serve para esse caso, porque embaralhar uma das duas desfaz o par. Por isso decidimos retreinando sem ela em três anos de teste: a diferença mudou de sinal e ficou, em média, em -0,0002. A UF de residência assumiu o papel, e o formulário perdeu mais um campo.

**Fracas sozinhas, mas mantidas.** Doença mental, tabagismo, mês da notificação, teste molecular e baciloscopia ficaram perto do ruído uma a uma, mas tirar as cinco juntas baixa a AUC de 0,7864 para 0,7857: elas dividem o sinal entre si. O `ANO` não pode ser medido por permutação, porque no teste todos os casos são de 2023; retirado, a AUC do modelo final cai de 0,7886 para 0,7857.

**As 25 variáveis do modelo:**

| Grupo | Variáveis |
|---|---|
| Perfil | idade, sexo, raça/cor, escolaridade |
| Clínica e exames | tipo de entrada, forma clínica, baciloscopia, cultura, teste molecular, raio-X, sorologia para HIV |
| Vulnerabilidades | álcool, drogas, tabagismo, doença mental, situação de rua, privação de liberdade e a contagem delas |
| Outras da ficha | número de contatos e dias entre diagnóstico e tratamento |
| Tempo | ano e mês da notificação |
| Lugar | UF de residência, volume de casos e taxa de abandono do município |

## 10. Da análise ao modelo e ao formulário

**A divisão por ano.** Treino de 2015 a 2021 (504.903 casos), validação em 2022 (81.009) e teste em 2023 (85.618), usado uma vez só. O sistema sempre vai prever pacientes de anos que ainda não aconteceram, e é isso que a divisão imita. Sortear os pacientes foi otimista em 7 de 7 anos testados. Os detalhes estão em `docs/reuniao_divisao_e_ano.md`.

**O ANO não projeta tendência.** As árvores dividem os anos em faixas, então qualquer ano depois de 2022 é tratado como 2022. Os pacientes de 2023 teriam 17,0% de risco médio com o ano trocado para 2015, e 21,4% com 2022 ou qualquer ano até 2030.

**Os campos obrigatórios também saíram dos dados.** Uma paciente com só idade e sexo informados recebia 89% de risco: o tipo de entrada, a UF e o município quase nunca ficam vazios no histórico, e o modelo não aprendeu o que o vazio deles significa. A regra virou: campo vazio em menos de 1% do histórico é obrigatório. São nove: data de notificação, município de residência, idade, sexo, tipo de entrada, forma clínica, baciloscopia, cultura de escarro e sorologia para HIV. Nos outros, o vazio vale como "ignorado", e a tela avisa.

**As mesmas regras no treino e no uso.** A API recebe o formulário e reconstrói as 25 variáveis com as regras do tratamento. Conferimos com os 85.355 pacientes de 2023 que têm os campos obrigatórios: a probabilidade da API é a mesma do pipeline em 99,98% deles (`pipeline/conferir_api.py`).

## 11. Resumo para revisar

| Decisão | Motivo | A prova |
|---|---|---|
| Começar em 2015 | Campos de vulnerabilidade ainda em implantação em 2014 | situação de rua em branco em 55% das fichas de 2014, contra 12% em 2015 |
| Só cura e abandono | O modelo prevê abandono contra cura | 671.530 casos, 17,7% de abandono |
| Tirar campos do acompanhamento | Vazamento: não existem na notificação | 26 colunas, incluindo o TDO |
| Códigos 0 e 9 viram nulo | Não descrevem o paciente | diferença entre as fichas no benefício caiu de 43% para 3% |
| Escolaridade como escala de 0 a 8 | 0 é analfabeto | 37.311 registros preservados |
| Não preencher vazios | O branco tem informação | situação de rua: 16,3% ("não") contra 18,4% (branco) |
| Não balancear | Estraga a probabilidade | média prevista de 47,2% contra 21,7% real |
| Município como volume e taxa | Como categoria, piora | AUC de 0,7728 (categoria) contra 0,7859 (volume e taxa) |
| Taxa do município só com o treino | Sem vazamento do teste | taxa calculada em cinco partes dentro do treino |
| Tirar sete variáveis fracas | Formulário menor, sem perder desempenho | AUC de 0,7870 para 0,7868 |
| Tirar a UF de notificação | Repete a de residência | associação de 0,99 |
| Manter o ANO | Separa o efeito do período | sem ele, AUC de 0,7886 para 0,7857 |
| Nove campos obrigatórios | Vazio que o modelo nunca viu dá resultado sem sentido | regra de menos de 1% de vazio no histórico |

## 12. Teste-se

**Por que o TDO saiu da base, se ele é tão importante?**
Porque é preenchido depois da notificação e criaria um círculo: o modelo aprenderia que quem recebe TDO abandona menos e seria usado para decidir quem recebe TDO.

**Qual a diferença entre um campo em branco e um "não"?**
O branco carrega risco. Situação de rua: 16,3% de abandono entre os "não" e 18,4% entre os brancos. Por isso não preenchemos os vazios e, na hora de usar, o vazio vale como "ignorado".

**Por que a escolaridade não seguiu a regra do código 0?**
Porque nela 0 quer dizer analfabeto, e a regra apagaria 37.311 registros do grupo mais vulnerável.

**Por que a taxa do município não foi calculada no tratamento?**
Porque ela usa o desfecho. Na base inteira, levaria os abandonos de 2023 (o teste) para dentro do modelo.

**Por que o volume de casos do município ajuda, se não usa o desfecho?**
Porque indica o porte e a urbanização do município. Sozinho, ele já leva a AUC de 0,7760 para 0,7846.

**Por que medir importância de três jeitos?**
Porque cada medida tem um ponto fraco. O ganho sozinho colocaria uso de drogas no topo, mas ela é só a sexta quando se mede a queda de AUC.

**Por que tirar uma variável que quase não pesa, se o desempenho não muda?**
Porque cada variável é um campo que a equipe preenche. Tirar as sete fracas e a UF de notificação deixou o formulário com seis campos a menos, sem perder AUC.

**Por que a contagem de vulnerabilidades ficou e a de não informadas saiu?**
A contagem mostra o efeito de acumular fatores (de 12,2% de abandono com nenhum a 47,6% com cinco). A de não informadas não acrescentou nada (queda de 0,0001), porque o XGBoost já vê o branco em cada campo.

**Por que não balancear as classes, se só 17,7% abandonam?**
Testamos: a AUC não melhorou e a probabilidade média foi para 47,2%, mais que o dobro do real. A equipe vê esse número, então ele precisa estar certo.

**O que garante que o sistema usa as mesmas regras do treino?**
A API reconstrói as variáveis com as regras do tratamento, e a conferência com os pacientes de 2023 deu a mesma probabilidade em 99,98% deles.
