# Tratamento, seleção de variáveis e modelo

- **Base:** microdados de tuberculose do SINAN (DATASUS), 2015 a 2023
- **Registros:** 671.530 casos com desfecho de cura ou abandono
- **Colunas:** 97 no arquivo bruto, 37 na base tratada e 29 na base do modelo
- **Modelo:** XGBoost com 25 variáveis, AUC de 0,7886 no teste de 2023

---

## Resumo

| Grupo | Colunas | Motivo |
|---|---|---|
| A. Vazamento temporal | −26 | Só existem durante ou depois do tratamento |
| B. Administrativas | −20 | Controle interno do sistema, sem valor preditivo |
| C. Descontinuadas | −18 | Deixaram de ser coletadas na ficha de 2018 |
| D. Preenchimento instável | −1 | Taxa de preenchimento incoerente entre anos |
| E. Redundantes | −2 | Informação duplicada em outra coluna |
| **Total removido** | **−67** | |
| F. Variáveis derivadas criadas | **+7** | Construídas a partir dos campos originais |
| **Base tratada** | **37** | 1 alvo + 3 datas de controle + 2 códigos de município + 31 preditoras |
| Seleção de variáveis | −8 | Sem contribuição mensurável (7) ou redundante (1) |
| **Base do modelo** | **29** | 1 alvo + 3 datas + 2 códigos de município + 23 preditoras |

No modelo, os códigos de município não entram diretamente: o de residência dá origem a duas variáveis numéricas, calculadas apenas com os anos de treino. O modelo utiliza, portanto, **25 variáveis**: as 23 preditoras e as duas derivadas do município.

---

## A. Vazamento temporal (26 colunas removidas)

O modelo estima o risco **no momento da notificação**, quando o tratamento começa. Qualquer campo preenchido durante ou após o tratamento é informação que não existiria na hora real da predição.

Com esses campos, o modelo teria ótimo desempenho na validação e seria inútil na prática, porque no uso real eles estariam vazios. Esse é um erro comum em trabalhos de aprendizado de máquina na área da saúde.

| Coluna | O que é | Quando é preenchida |
|---|---|---|
| `SITUA_ENCE` | Situação de encerramento | É o próprio alvo, convertida em `ABANDONO` |
| `DT_ENCERRA` | Data de encerramento | No fechamento do caso |
| `SITUA_9_M` | Situação no 9º mês | Durante o tratamento |
| `SITUA_12_M` | Situação no 12º mês | Durante o tratamento |
| `BACILOSC_1` a `BACILOSC_6` | Baciloscopias de acompanhamento (6 colunas) | Mensalmente durante o tratamento |
| `BAC_APOS_6` | Baciloscopia após o 6º mês | Ao fim do tratamento |
| `ANT_RETRO` | Terapia antirretroviral durante o tratamento de TB | Durante o tratamento |
| `TEST_SENSI` | Teste de sensibilidade | Resultado sai semanas após a coleta |
| `TRAT_SUPER` | Tratamento supervisionado (ficha antiga) | Ao longo do acompanhamento |
| `TRATSUP_AT` | Tratamento supervisionado (ficha atual) | Ao longo do acompanhamento |
| `TRANSF`, `UF_TRANSF`, `MUN_TRANSF` | Transferência do caso | Quando ocorre a transferência |
| `DT_MUDANCA` | Data de mudança de esquema | Durante o tratamento |
| `NU_COMU_EX` | Comunicantes examinados | Durante o acompanhamento |
| `SG_UF_2`, `ID_MUNIC_2` | UF e município de atendimento atual | Após eventual transferência |
| `SG_UF_AT`, `ID_MUNIC_A`, `DT_NOTI_AT` | Dados da notificação atualizada | Após atualização |
| `DOENCA_TRA` | Doença relacionada ao trabalho | Preenchimento posterior |

### Nota sobre os campos de tratamento supervisionado

`TRAT_SUPER` e `TRATSUP_AT` registram se o paciente recebeu **TDO (Tratamento Diretamente Observado)**, que é justamente o acompanhamento que o sistema vai ajudar a distribuir.

Mantê-los criaria um círculo: o modelo aprenderia que quem recebe TDO abandona menos e depois seria usado para decidir quem recebe TDO.

Na prática, os dois campos já estão quase vazios: `TRATSUP_AT` está vazia em 99,9% dos casos de 2021 em diante e `TRAT_SUPER` tem 75% de ausência após 2018.

---

## B. Administrativas (20 colunas removidas)

Campos de controle interno do sistema de informação. Não descrevem o paciente nem a doença.

| Coluna | O que é | Motivo |
|---|---|---|
| `TP_NOT` | Tipo de notificação | Constante: 100% com o mesmo valor |
| `ID_AGRAVO` | Código CID do agravo | Constante: 99,3% com A169 (tuberculose) |
| `NDUPLIC_N` | Indicador de duplicidade | Controle do sistema |
| `IN_VINCULA` | Vínculo entre registros | Controle do sistema |
| `MIGRADO_W` | Registro migrado de outro sistema | Controle do sistema |
| `CS_FLXRET` | Fluxo de retorno | 100% vazia |
| `FLXRECEBI` | Fluxo de recebimento | 100% vazia |
| `TPUNINOT` | Tipo de unidade notificante | Classificação administrativa |
| `ID_PAIS` | País de residência | Praticamente constante (Brasil) |
| `ANO_NASC` | Ano de nascimento | Redundante com `IDADE` |
| `NU_IDADE_N` | Idade codificada | Substituída pela `IDADE` decodificada |
| `ID_REGIONA` | Regional de saúde de notificação | Redundante com UF |
| `ID_RG_RESI` | Regional de saúde de residência | Redundante com UF |
| `DT_DIGITA` | Data de digitação no sistema | Data administrativa |
| `DT_TRANSUS`, `DT_TRANSDM`, `DT_TRANSSM`, `DT_TRANSRM`, `DT_TRANSRS`, `DT_TRANSSE` | Datas de transmissão entre níveis do SUS (6 colunas) | Trâmite entre municipal, estadual e federal |

---

## C. Descontinuadas na mudança de ficha (18 colunas removidas)

Em 2018 a ficha de notificação do SINAN para tuberculose foi reformulada. Dezoito campos deixaram de ser coletados: estão preenchidos até 2017 e **100% vazios de 2019 em diante**.

Como o sistema em produção receberá casos no formato atual da ficha, essas variáveis não podem ser usadas para prever casos novos, porque não haveria onde preenchê-las.

| Coluna | O que era |
|---|---|
| `RIFAMPICIN`, `ISONIAZIDA`, `ETAMBUTOL`, `ESTREPTOMI`, `PIRAZINAMI`, `ETIONAMIDA`, `OUTRAS`, `OUTRAS_DES` | Esquema medicamentoso prescrito (8 colunas) |
| `TESTE_TUBE` | Prova tuberculínica |
| `INSTITUCIO` | Paciente institucionalizado |
| `ID_OCUPA_N` | Ocupação do paciente |
| `EXTRAPU2_N` | Segunda localização extrapulmonar |
| `EXTRAPUL_O` | Outra localização extrapulmonar |
| `BACILOS_E2` | Segunda baciloscopia de escarro |
| `BACILOSC_O` | Baciloscopia de outro material |
| `CULTURA_OU` | Cultura de outro material |
| `AGRAVOUTDE` | Descrição de outro agravo |
| `AGRAVOUTRA` | Outro agravo associado |

---

## D. Preenchimento instável (1 coluna removida)

| Coluna | Problema |
|---|---|
| `EXTRAPU1_N` | Localização da forma extrapulmonar. A ausência é de aproximadamente 85% em todos os anos, exceto 2019, quando cai para 3%. Oscilação dessa magnitude indica inconsistência de registro, não variação real do fenômeno. |

---

## E. Redundantes (2 colunas removidas)

### E.1. Códigos de município: mantidos como chave

Uma versão anterior do tratamento removia `MUNICIPIO_NOTIFICACAO` e `MUNICIPIO_RESIDENCIA` por alta cardinalidade (5.174 e 5.322 categorias). Os dois códigos passaram a ser **mantidos na base tratada**, mas não entram no modelo como categoria: servem de chave para as variáveis descritas na seção *Município no modelo*. Usados diretamente, pioram o desempenho; transformados em volume de casos e taxa histórica de abandono, melhoram.

### E.2. Redundância (2 colunas removidas)

| Coluna | Redundante com | Explicação |
|---|---|---|
| `REINGRESSO_APOS_ABANDONO` | `TIPO_ENTRADA` | Variável derivada que isolava o histórico de abandono. A informação já está na categoria "Reingresso após abandono" da variável original |
| `TEM_AIDS` | `SOROLOGIA_HIV` | Aids é subconjunto de HIV positivo |

---

## F. Variáveis derivadas (7 criadas)

Variáveis construídas a partir dos campos originais. Nenhuma existe no arquivo bruto.

### F.1. `ABANDONO` (variável alvo)

Construída a partir de `SITUA_ENCE`, o campo de situação de encerramento:

| Valor original | Tratamento |
|---|---|
| 2 (abandono) | `ABANDONO = 1` |
| 1 (cura) | `ABANDONO = 0` |
| 3 e 4 (óbito) | Registro excluído da amostra |
| 5 (transferência) | Registro excluído (desfecho desconhecido) |
| 6 (mudança de diagnóstico) | Registro excluído (não era tuberculose) |
| 7, 8 e 9 (resistência, mudança de esquema, falência) | Registro excluído (falha terapêutica, não abandono) |

Após o filtro restam 671.530 casos, dos quais 17,7% são abandono.

### F.2. `IDADE`

Decodificada de `NU_IDADE_N`, que é um código de quatro dígitos onde o primeiro indica a unidade de medida:

```
1 = horas | 2 = dias | 3 = meses | 4 = anos

4048  ->  48 anos
3011  ->  11 meses  ->  0 anos
```

Valores com unidade inválida ou idade superior a 120 anos foram anulados.

### F.3. `DIAS_DIAG_TRAT`

Intervalo em dias entre `DATA_DIAGNOSTICO` e `DATA_INICIO_TRATAMENTO`. Mede o atraso no início do tratamento, que pode indicar dificuldade de acesso ao serviço.

Valores fora do intervalo de −30 a 365 dias foram anulados por implausibilidade. A mediana é 0: na maior parte dos casos o tratamento começa no mesmo dia do diagnóstico.

### F.4. `MES_NOTIFICACAO`

Mês extraído de `DATA_NOTIFICACAO`, para captar eventual sazonalidade.

### F.5. `QTD_VULNERABILIDADES`

Contagem de quantos fatores de vulnerabilidade o paciente acumula, entre sete campos da ficha:

| Componente | Campo original |
|---|---|
| `USA_ALCOOL` | `AGRAVALCOO` |
| `USA_DROGAS` | `AGRAVDROGA` |
| `TABAGISTA` | `AGRAVTABAC` |
| `TEM_DOENCA_MENTAL` | `AGRAVDOENC` |
| `SITUACAO_DE_RUA` | `POP_RUA` |
| `PRIVADO_LIBERDADE` | `POP_LIBER` |
| `IMIGRANTE` | `POP_IMIG` |

Os sete componentes permanecem na base como variáveis individuais. A contagem não os substitui. Ela mostra o efeito de acumular fatores, que o modelo só perceberia combinando as sete variáveis ao longo de várias divisões das árvores.

`PROFISSIONAL_SAUDE` não entra na contagem, porque é uma população especial da vigilância epidemiológica, e não um fator de vulnerabilidade social.

Taxa de abandono por número de vulnerabilidades acumuladas:

| Vulnerabilidades | Casos | Abandono |
|---|---|---|
| 0 | 372.964 | 12,2% |
| 1 | 154.498 | 19,2% |
| 2 | 77.228 | 27,7% |
| 3 | 44.007 | 35,4% |
| 4 | 14.237 | 36,4% |
| 5 | 923 | 47,6% |
| 6 | 45 | 51,1% |
| Não informado | 7.621 | 18,5% |

O abandono sobe a cada fator a mais. Os 7 casos com as sete vulnerabilidades ficaram fora da tabela por serem poucos.

### F.6. `VULNERAB_NAO_INFORMADAS`

Contagem de quantos dos sete campos de vulnerabilidade estão em branco.

Um campo vazio não quer dizer que o paciente não tem a vulnerabilidade. Sem essa variável, um paciente sem informação contaria igual a um paciente que declarou não ter nenhum fator.

Os dados mostram que a diferença importa:

| Situação | Casos | Abandono |
|---|---|---|
| Todos os sete campos preenchidos | 587.929 | 17,3% |
| Um campo em branco | 21.448 | 21,6% |
| Dois campos em branco | 10.402 | 22,4% |
| Seis campos em branco | 4.369 | 25,3% |

A falta de informação já indica risco, provavelmente porque reflete a qualidade do registro e do acompanhamento na unidade de saúde.

Quando os sete campos estão em branco (7.621 casos), `QTD_VULNERABILIDADES` é anulada em vez de registrar zero.

A variável permanece na base tratada, mas foi retirada do modelo na seleção de variáveis: o XGBoost já enxerga diretamente a ausência em cada um dos sete campos, e a contagem não acrescentou poder preditivo (queda de AUC de 0,0001 por permutação).

**Nota sobre a ordem de cálculo.** As duas contagens são computadas **depois** da tradução dos códigos para texto. A ordem importa: a função de tradução converte em nulo qualquer código ausente do dicionário de mapeamento. Calculadas antes, o campo `POP_IMIG` produzia 6.282 registros com `VULNERAB_NAO_INFORMADAS` subestimada em uma unidade, porque os nulos gerados pela tradução ainda não existiam no momento da contagem.

### F.7. `REINGRESSO_APOS_ABANDONO` (criada e posteriormente removida)

Indicador binário derivado de `TIPO_ENTRADA`, isolando a categoria "Reingresso após abandono". Foi removida por redundância (ver seção E.2).

Ela aparece aqui porque o abandono anterior é o preditor mais forte da base: a taxa de abandono entre pacientes nessa condição é de 51,4%, contra 14,6% nos demais.

---

## Outras decisões de tratamento

### Códigos de ausência convertidos em nulo

Nos campos categóricos, os códigos `9` (ignorado) e `0` (em branco) foram convertidos em valor nulo. Mantê-los como categoria levaria o modelo a aprender padrões de preenchimento da unidade de saúde em vez de características do paciente.

Essa conversão também alinhou as duas versões da ficha: a anterior a 2018 registrava `0` para campo vazio, e a atual deixa o campo efetivamente em branco. Antes do tratamento, `BENEF_GOV` apresentava 43% de divergência de distribuição entre as duas eras; após a conversão, a divergência caiu para 3%.

### Exceção: escolaridade

`CS_ESCOL_N` ficou fora dessa regra. Nela o código `0` significa **analfabeto**, uma categoria legítima. Aplicar a regra genérica eliminaria 37.311 registros, justamente do grupo de maior vulnerabilidade social.

A variável foi mantida como escala ordinal numérica de 0 a 8 (analfabeto a superior completo). Como número, o modelo de árvore aprende a ordem; convertida em texto, essa informação se perderia.

A relação com o desfecho não é linear: o abandono cresce até a faixa de 5ª a 8ª série (21,2%) e depois decresce até o ensino superior completo (6,8%), com analfabetos em 15,1%. Um modelo linear não capturaria esse formato.

### Padronização de códigos geográficos

O arquivo de 2016, obtido manualmente em formato DBC, trazia códigos municipais de 6 dígitos, enquanto o restante da base utiliza 7. Sem padronização, o mesmo município apareceria como duas categorias diferentes. A contagem de municípios distintos chegava a 8.470, superior aos 5.570 existentes no país.

Após o truncamento para 6 dígitos e a validação por expressão regular, a contagem passou a 5.174 municípios de notificação e 5.322 de residência. Nas UFs, um código inválido foi eliminado, restando exatamente 27.

### Datas em dois formatos

O arquivo de 2016 também trazia datas em formato ISO (`2016-08-01`), enquanto o restante usa `20160801`. A conversão original falhava silenciosamente e produzia 97% de datas nulas naquele ano. Foi implementada uma rotina de conversão com formato alternativo.

As datas sentinela do DATASUS (`18991230` e `19000101`, que representam "sem data") foram anuladas em ambos os formatos.

### Datas com ano implausível

A anulação das sentinelas não alcança erros de digitação que resultam em datas sintaticamente válidas. Foram identificados 45 registros com `DATA_INICIO_TRATAMENTO` nos anos de 1922, 2002, 2025 e 2026, todos fora do período coberto pela base.

Acrescentou-se validação por faixa: datas fora do intervalo de 2014 a 2024 são anuladas. O limite superior é 2024 e não 2023 porque o tratamento de casos notificados no fim de 2023 pode iniciar no ano seguinte.

### Incoerência entre sexo e gestação

Cinco pacientes do sexo masculino estavam registrados com trimestre gestacional preenchido, contra 3.387 registros femininos. O campo foi anulado nesses casos.

### Coerência cronológica: medida, não corrigida

As relações temporais entre as três datas foram verificadas:

| Situação | Casos | Proporção |
|---|---|---|
| Diagnóstico posterior à notificação | 3.024 | 0,45% |
| Tratamento anterior ao diagnóstico | 2.074 | 0,31% |
| Tratamento iniciado mais de um ano após o diagnóstico | 3.146 | 0,47% |

Nenhuma dessas situações foi corrigida. O tratamento empírico iniciado antes da confirmação laboratorial é prática clínica estabelecida, e a notificação pode preceder o diagnóstico definitivo. Corrigir esses registros significaria descaracterizar informação legítima.

As proporções, todas inferiores a 0,5%, foram consideradas dentro do esperado para registro administrativo em escala nacional.

### Valores ausentes não foram imputados

O algoritmo XGBoost trata valores nulos nativamente, aprendendo em cada nó da árvore para qual lado direcionar os registros incompletos.

A imputação seria contraproducente neste caso: os dados demonstram que a ausência é informativa. Em `SITUACAO_DE_RUA`, por exemplo, a taxa de abandono é de 16,3% entre quem respondeu "não" e 18,4% entre os registros em branco. Imputar a moda seria tratar os dois grupos como iguais.

A ausência só é informativa, porém, onde ela de fato ocorreu no histórico. Campos que quase nunca ficaram vazios, como `TIPO_ENTRADA`, não ensinaram ao modelo o que a ausência significa. Isso motivou a regra de campos obrigatórios na predição, descrita em *Uso do modelo em produção*.

Na comparação com regressão logística, árvore de decisão, random forest e SVM, que não aceitam valores nulos, a imputação foi necessária. Nas variáveis categóricas o vazio virou a categoria "Ignorado", e nas numéricas recebeu a mediana do treino, com uma coluna extra indicando que o campo estava vazio.

---

## Completude da base tratada

Contagem de valores preenchidos e ausentes em cada uma das 37 colunas, sobre os 671.530 registros da base tratada.

### Ausência alta (acima de 20%)

| Coluna | Preenchidos | Nulos | % nulo |
|---|---|---|---|
| `HISTOPATOLOGIA` | 110.014 | 561.516 | 83,6% |
| `RECEBE_BENEFICIO_SOCIAL` | 399.776 | 271.754 | 40,5% |
| `ESCOLARIDADE` | 502.286 | 169.244 | 25,2% |

### Ausência moderada (4% a 10%)

| Coluna | Preenchidos | Nulos | % nulo |
|---|---|---|---|
| `PROFISSIONAL_SAUDE` | 616.096 | 55.434 | 8,3% |
| `TESTE_MOLECULAR` | 620.971 | 50.559 | 7,5% |
| `RACA_COR` | 625.364 | 46.166 | 6,9% |
| `USA_DROGAS` | 628.069 | 43.461 | 6,5% |
| `IMIGRANTE` | 629.241 | 42.289 | 6,3% |
| `GESTANTE` | 629.671 | 41.859 | 6,2% |
| `TABAGISTA` | 630.373 | 41.157 | 6,1% |
| `TEM_DOENCA_MENTAL` | 631.459 | 40.071 | 6,0% |
| `TEM_DIABETES` | 633.639 | 37.891 | 5,6% |
| `USA_ALCOOL` | 634.707 | 36.823 | 5,5% |
| `SITUACAO_DE_RUA` | 637.342 | 34.188 | 5,1% |
| `PRIVADO_LIBERDADE` | 641.983 | 29.547 | 4,4% |

### Ausência baixa (0,1% a 2,5%)

| Coluna | Preenchidos | Nulos | % nulo |
|---|---|---|---|
| `DIAS_DIAG_TRAT` | 656.449 | 15.081 | 2,2% |
| `DATA_INICIO_TRATAMENTO` | 660.042 | 11.488 | 1,7% |
| `RAIO_X_TORAX` | 660.151 | 11.379 | 1,7% |
| `QTD_CONTATOS` | 662.068 | 9.462 | 1,4% |
| `QTD_VULNERABILIDADES` | 663.909 | 7.621 | 1,1% |
| `SOROLOGIA_HIV` | 669.541 | 1.989 | 0,3% |
| `CULTURA_ESCARRO` | 670.330 | 1.200 | 0,2% |

### Praticamente completas (abaixo de 0,1%)

| Coluna | Preenchidos | Nulos |
|---|---|---|
| `IDADE` | 671.367 | 163 |
| `SEXO` | 671.469 | 61 |
| `MUNICIPIO_RESIDENCIA` | 671.477 | 53 |
| `UF_RESIDENCIA` | 671.479 | 51 |
| `FORMA_CLINICA` | 671.515 | 15 |
| `BACILOSCOPIA_ESCARRO` | 671.523 | 7 |
| `MUNICIPIO_NOTIFICACAO` | 671.529 | 1 |
| `ABANDONO` | 671.530 | 0 |
| `ANO` | 671.530 | 0 |
| `DATA_DIAGNOSTICO` | 671.530 | 0 |
| `DATA_NOTIFICACAO` | 671.530 | 0 |
| `MES_NOTIFICACAO` | 671.530 | 0 |
| `TIPO_ENTRADA` | 671.530 | 0 |
| `UF_NOTIFICACAO` | 671.530 | 0 |
| `VULNERAB_NAO_INFORMADAS` | 671.530 | 0 |

### Análise

**A ausência não está codificada como zero em nenhuma coluna.** Todos os valores faltantes são nulos efetivos, resultado da conversão dos códigos `0` (em branco) e `9` (ignorado) durante o pré-processamento.

**O campo `HISTOPATOLOGIA` apresenta ausência por falta de registro, não por inaplicabilidade.** A hipótese inicial era de que os 83,6% de valores ausentes decorreriam do fato de o exame só se aplicar a formas extrapulmonares. A verificação não confirmou essa interpretação:

| Forma clínica | % ausente em `HISTOPATOLOGIA` |
|---|---|
| Pulmonar | 86,8% |
| Extrapulmonar | 62,6% |
| Pulmonar + Extrapulmonar | 72,0% |

Mesmo entre os casos extrapulmonares, nos quais o exame é indicado, quase dois terços dos registros estão vazios. Além disso, a variável possui categoria explícita "Não realizado", utilizada em apenas 18.353 registros. Se a ausência representasse a não realização do exame, essa categoria seria muito mais frequente.

O contraste com outras variáveis reforça a conclusão. A ficha do SINAN dispõe de códigos próprios para situações de inaplicabilidade, e eles são efetivamente utilizados: `CULTURA_ESCARRO` registra 432.565 casos como "Não realizada" e apenas 1.200 nulos; `GESTANTE` registra 471.412 casos como "Não se aplica", incluindo todos os pacientes do sexo masculino, contra 41.859 nulos.

Portanto, os valores ausentes em `HISTOPATOLOGIA` são campo não preenchido. A variável foi mantida na base, uma vez que o algoritmo trata valores nulos nativamente, mas sua interpretação em análises futuras deve considerar essa limitação.

**Dois campos apresentam ausência elevada por falha de registro.** `RECEBE_BENEFICIO_SOCIAL` (40,5%) e `ESCOLARIDADE` (25,2%) são informações que deveriam constar da ficha de notificação e não foram preenchidas. As duas são limitações da fonte. A perda pesa mais na escolaridade, que é um marcador socioeconômico com relação não linear com o desfecho.

**O bloco de vulnerabilidade social apresenta ausência homogênea.** Os sete campos que compõem `QTD_VULNERABILIDADES` situam-se todos entre 4,4% e 6,5% de ausência. A proximidade desses valores indica que a falta de preenchimento não ocorre campo a campo, mas em bloco: quando a unidade de saúde deixa de registrar um desses itens, tende a deixar todos em branco.

Esse comportamento justifica a criação de `VULNERAB_NAO_INFORMADAS`. Dos 671.530 registros, 587.929 (87,6%) têm os sete campos preenchidos e 7.621 (1,1%) não têm nenhum. A taxa de abandono varia de 17,3% no primeiro grupo a 25,3% entre os registros com seis campos em branco, o que confirma o valor preditivo da própria ausência.

**Onze colunas estão praticamente completas.** As variáveis derivadas de identificação temporal, a variável alvo e os campos de notificação obrigatória apresentam ausência inferior a 0,1%, o que indica consistência no registro dos dados essenciais da notificação.

---

## Validação da base tratada

### Distribuição anual

| Ano | Casos | Taxa de abandono | Tratamento sem data |
|---|---|---|---|
| 2015 | 67.935 | 14,8% | 1,1% |
| 2016 | 69.697 | 14,8% | 1,2% |
| 2017 | 73.081 | 15,3% | 1,4% |
| 2018 | 76.511 | 16,0% | 1,3% |
| 2019 | 77.658 | 16,9% | 1,4% |
| 2020 | 68.577 | 18,7% | 1,7% |
| 2021 | 71.444 | 19,7% | 2,0% |
| 2022 | 81.009 | 20,4% | 2,3% |
| 2023 | 85.618 | 21,7% | 2,6% |
| **Total** | **671.530** | **17,7%** | **1,7%** |

**O volume anual é estável e coerente.** A variação entre 67 mil e 85 mil casos por ano acompanha a tendência de notificação de tuberculose no país. A queda observada em 2020 é compatível com a redução de notificações durante a pandemia de covid-19, quando serviços de saúde foram redirecionados e a busca ativa de casos diminuiu.

**A ausência de data de início de tratamento cresce ao longo do período.** O índice mais que dobra entre 2015 (1,1%) e 2023 (2,6%), com aceleração a partir de 2020. É a única das três datas mantidas na base com ausências: `DATA_NOTIFICACAO` e `DATA_DIAGNOSTICO` são campos de preenchimento obrigatório no SINAN e não registram valores nulos nem sentinelas.

Essa deterioração do registro acompanha o aumento da taxa de abandono, o que sugere relação com a qualidade do acompanhamento nas unidades de saúde, o mesmo efeito captado pela variável `VULNERAB_NAO_INFORMADAS`. Há também implicação prática: a variável derivada `DIAS_DIAG_TRAT` depende desse campo e torna-se proporcionalmente mais incompleta nos anos recentes, justamente os utilizados como conjunto de teste.

As datas sentinela do DATASUS concentravam-se em campos de preenchimento posterior, como `DT_ENCERRA`, `DT_MUDANCA` e `DT_NOTI_AT`, todos removidos por vazamento temporal.

**A taxa de abandono apresenta tendência de crescimento consistente.** O aumento de 14,8% em 2015 para 21,7% em 2023 é monotônico a partir de 2016, sem oscilações abruptas que sugeririam artefato de tratamento. É uma tendência real, que se acelerou na pandemia. Essa tendência motivou a inclusão da variável `ANO` no conjunto de preditoras e tem implicações para a divisão entre treino e teste, discutidas adiante.

### Verificações estruturais

Ao final do tratamento, a base foi submetida a verificação automatizada. Nenhuma falha foi identificada:

| Verificação | Resultado |
|---|---|
| Registros duplicados | 0 |
| Códigos residuais (`0`, `9`, texto vazio) nas 23 variáveis categóricas | nenhum |
| Unidades federativas distintas em `UF_NOTIFICACAO` e `UF_RESIDENCIA` | 27 em ambas |
| Municípios distintos (notificação / residência) | 5.174 / 5.322 |
| Variáveis numéricas dentro das faixas definidas | todas |
| Datas com ano fora do intervalo 2014 a 2024 | nenhuma |
| Registros masculinos com gestação informada | 0 |
| `QTD_VULNERABILIDADES` consistente com o recálculo | sim |
| `VULNERAB_NAO_INFORMADAS` consistente com o recálculo | sim |
| Soma das duas contagens não excede sete | sim |

### Validação epidemiológica

Além da consistência interna, a base foi comparada com os indicadores publicados pelo Ministério da Saúde no Boletim Epidemiológico de Tuberculose de março de 2026. Os valores ficaram próximos, o que indica que o tratamento não distorceu a base. Os anos não são os mesmos: a base vai de 2015 a 2023, e o boletim traz os anos mais recentes de cada indicador.

| Indicador | Base tratada (2015 a 2023) | Boletim de 2026 |
|---|---|---|
| Sexo masculino | 69,5% | 68,4% dos casos de 2025 |
| Forma clínica pulmonar | 85,8%, mais 2,5% pulmonar e extrapulmonar | 86,9% dos casos novos de 2024 (74.885 de 86.204, Tabela 9) |
| Coinfecção com HIV | 8,4% | 9,5% dos casos novos de 2023 |
| Casos novos | 81,6% | 78,4% dos casos de 2024 (86.204 casos novos e 23.818 retratamentos, Tabelas 9 e 10) |
| Faixa etária de 15 a 59 anos | 84,2% | casos concentrados em adultos, com mais frequência de 20 a 34 anos |
| Idade mediana | 36 anos | não informada |

### Capacidade de separação do desfecho

A amplitude da taxa de abandono entre categorias indica o sinal disponível para o modelo:

| Variável | Menor taxa | Maior taxa | Amplitude |
|---|---|---|---|
| `SITUACAO_DE_RUA` | 16,3% | 54,5% | 38,2 pp |
| `TIPO_ENTRADA` | 14,1% | 51,4% | 37,3 pp |
| `USA_DROGAS` | 13,6% | 36,6% | 23,0 pp |
| `SOROLOGIA_HIV` | 15,2% | 30,8% | 15,6 pp |
| `PRIVADO_LIBERDADE` | 13,4% | 18,3% | 4,8 pp |

---

## Base tratada

**37 colunas:** 1 variável alvo, 3 datas de controle, 2 códigos de município e 31 variáveis preditoras.

| Grupo | Variáveis |
|---|---|
| **Alvo** | `ABANDONO` |
| **Controle temporal** | `DATA_NOTIFICACAO`, `DATA_DIAGNOSTICO`, `DATA_INICIO_TRATAMENTO` |
| **Sociodemográficas** | `IDADE`, `SEXO`, `RACA_COR`, `ESCOLARIDADE`, `GESTANTE`, `ANO` |
| **Geográficas** | `UF_NOTIFICACAO`, `UF_RESIDENCIA` |
| **Chaves geográficas** | `MUNICIPIO_NOTIFICACAO`, `MUNICIPIO_RESIDENCIA` (não entram no modelo diretamente) |
| **Histórico e forma clínica** | `TIPO_ENTRADA`, `FORMA_CLINICA` |
| **Exames e diagnóstico** | `SOROLOGIA_HIV`, `BACILOSCOPIA_ESCARRO`, `CULTURA_ESCARRO`, `HISTOPATOLOGIA`, `TESTE_MOLECULAR`, `RAIO_X_TORAX` |
| **Comorbidades** | `TEM_DIABETES`, `TEM_DOENCA_MENTAL` |
| **Vulnerabilidade social** | `USA_DROGAS`, `USA_ALCOOL`, `TABAGISTA`, `SITUACAO_DE_RUA`, `PRIVADO_LIBERDADE`, `IMIGRANTE` |
| **População especial** | `PROFISSIONAL_SAUDE` |
| **Apoio social** | `RECEBE_BENEFICIO_SOCIAL` |
| **Vigilância** | `QTD_CONTATOS` |
| **Derivadas agregadas** | `QTD_VULNERABILIDADES`, `VULNERAB_NAO_INFORMADAS` |
| **Derivadas temporais** | `DIAS_DIAG_TRAT`, `MES_NOTIFICACAO` |

As três datas de controle não entram no modelo. São utilizadas para a divisão temporal entre treino, validação e teste, que reproduz a condição real de uso: treinar com dados do passado e prever casos futuros.

### Divisão temporal

| Partição | Período | Casos | Taxa de abandono | Uso |
|---|---|---|---|---|
| Treino | 2015 a 2021 | 504.903 | 16,6% | Ajuste dos modelos |
| Validação | 2022 | 81.009 | 20,4% | Escolha de hiperparâmetros, do número de árvores e das faixas de risco |
| Teste | 2023 | 85.618 | 21,7% | Avaliação final, usada uma única vez |

Depois das escolhas feitas na validação, o modelo final é retreinado com treino e validação juntos (2015 a 2022, 585.912 casos) e avaliado no teste. O ano a mais importa: com os mesmos parâmetros, treinar até 2022 em vez de 2021 leva a AUC no teste de 0,7833 para 0,7864. A comparação entre esta divisão, a divisão aleatória 70/15/15 e a temporal 70/15/15 está em `docs/reuniao_validacao_modelos.md`, e a avaliação repetida para cada ano de 2016 a 2023, junto com a comparação entre o que o sorteio e a divisão por ano estimam para o ano seguinte, está em `docs/reuniao_divisao_e_ano.md`.

A diferença de 5,1 pontos percentuais entre treino e teste não é artefato da divisão: reflete o crescimento real da taxa de abandono ao longo do período, que sobe de 14,8% em 2015 para 21,7% em 2023.

A preocupação era que o modelo subestimasse o risco no teste, por ter aprendido com anos de menor abandono. A medição não confirmou: a probabilidade média prevista para 2023 foi de 21,4%, contra 21,7% observados (ver seção *Modelo*).

A variável `ANO` foi incluída para que o modelo separe a mudança no nível de abandono ao longo dos anos do efeito das demais variáveis. Ela não projeta a tendência: modelos baseados em árvores não extrapolam para valores não observados no treino, e qualquer caso posterior a 2022 é tratado como de 2022. No modelo salvo, todas as 2.835 regras que usam o `ANO` têm a forma "ANO menor que X", com X entre 2016 e 2022, e o peso do `ANO` na explicação SHAP é o mesmo para qualquer ano de 2022 a 2030. Com o modelo do sistema, os pacientes de 2023 têm probabilidade média prevista de 17,0% quando o `ANO` é trocado para 2015 e de 21,4% com 2022, e o valor fica em 21,4% para qualquer ano de 2023 a 2030. Casos de anos posteriores ao treino são, portanto, posicionados no nível mais recente observado.

A variável se mostrou útil: retirá-la reduz a AUC no teste de 0,7864 para 0,7841 na configuração de referência (200 árvores) e de 0,7886 para 0,7857 no modelo final. No teste ano a ano, treinando com os anos anteriores e medindo no ano seguinte, de 2016 a 2023, ela não piorou a ordenação em nenhum ano e diminuiu o erro no nível de abandono previsto. Esse teste, a comparação entre sorteio e divisão por ano e as referências da literatura estão em `docs/reuniao_divisao_e_ano.md`.

---

## Município no modelo

Os códigos de município são mantidos na base tratada, mas não entram no modelo como categoria. Na etapa de modelagem, o município de residência é transformado em duas variáveis numéricas.

As comparações desta seção foram feitas com a configuração inicial do modelo, que usava ponderação de classes (ver seção *Modelo*). O que importa em cada tabela é a diferença entre cenários, sempre medidos sob a mesma configuração.

### Formas testadas

| Forma de uso do município | AUC (teste 2023) |
|---|---|
| Sem município | 0,7760 |
| Código como variável categórica | 0,7728 |
| Volume de casos do município | 0,7846 |
| Taxa histórica de abandono do município | 0,7848 |
| Volume e taxa | 0,7859 |

Usado como categoria, o código piora o modelo: com mais de cinco mil categorias, o algoritmo memoriza municípios raros em vez de aprender padrões. Convertido em duas variáveis numéricas, eleva a AUC em cerca de 0,010, mais que o dobro da variação observada entre as ablações anteriores.

Para descartar um efeito específico de 2023, o teste foi repetido em outros dois cortes temporais:

| Ano de teste | Sem município | Com volume e taxa |
|---|---|---|
| 2021 | 0,7605 | 0,7729 |
| 2022 | 0,7705 | 0,7815 |
| 2023 | 0,7760 | 0,7859 |

O ganho se repete nos três cortes. Chama atenção que o volume de casos, que não utiliza o desfecho, capture sozinho quase todo o ganho: ele funciona como indicador de porte e urbanização do município.

### As duas variáveis

| Variável | Definição |
|---|---|
| `VOL_MUN_RES` | Número de casos do município de residência nos anos de treino |
| `TX_MUN_RES` | Taxa histórica de abandono do município, suavizada (ver adiante) |

**Por que não são calculadas no tratamento.** A taxa de abandono utiliza o desfecho. Calculada sobre a base inteira, incorporaria os abandonos de 2023, que são o conjunto de teste, e o modelo seria avaliado com informação que já teria visto. Por isso as duas variáveis são calculadas apenas com os anos de treino: para os pacientes de teste, com todo o período de treino; para os de treino, em cinco partições, de modo que cada paciente recebe a taxa calculada sem o seu próprio desfecho.

### Município de notificação e UF

| Cenário | AUC |
|---|---|
| Volume e taxa dos dois municípios, com as UFs | 0,7859 |
| Sem volume e taxa do município de notificação | 0,7864 |
| Sem as UFs | 0,7846 |
| Sem as UFs e sem o município de notificação | 0,7842 |

As variáveis do município de notificação não acrescentam informação, já que 92,9% dos pacientes são notificados no próprio município de residência. Foram retiradas do modelo: o código permanece na base, e o modelo utiliza apenas a UF correspondente.

As UFs foram mantidas nesta etapa. Retirá-las custa 0,0013 de AUC, o que indica que captam diferenças entre estados, provavelmente ligadas à organização dos programas de controle, que a taxa municipal não carrega sozinha. Mais tarde, a UF de notificação saiu por ser redundante com a de residência (ver *Redundância: UF de notificação*). No modelo final, retirar também a UF de residência custa 0,0018, e ela continua.

### Municípios com poucos casos

| Casos no treino | Municípios | Pacientes |
|---|---|---|
| Menos de 10 | 2.242 (42%) | 1,6% |
| Menos de 50 | 4.154 (79%) | 9,0% |
| Menos de 200 | 4.912 (93%) | 21,4% |

A maioria dos municípios tem poucos casos, mas eles concentram pequena parte dos pacientes. Ainda assim, a taxa de um município com três casos não é confiável: um único abandono resultaria em 33%. Por isso a taxa é suavizada em direção à média nacional:

> TX = (abandonos + 50 × média nacional) ÷ (casos + 50)

Um município com três casos e um abandono recebe cerca de 18%, próximo da média de 17,1% do período de treino. Um município com cinco mil casos mantém praticamente a própria taxa. Municípios sem casos no treino (46 pacientes de 2023, ou 0,05%) recebem a média nacional.

| Suavização | AUC |
|---|---|
| 0 (taxa bruta) | 0,7864 |
| 10 | 0,7862 |
| 50 | 0,7859 |
| 200 | 0,7865 |

O parâmetro não altera o desempenho, pois o volume de casos já indica ao modelo quando desconfiar da taxa. Foi mantido em 50 por interpretabilidade: sem suavização, um município com um único caso, se abandonado, teria taxa de 100% e pesaria de forma desproporcional na explicação apresentada ao usuário. Testou-se também suavizar em direção à taxa da UF em vez da nacional, sem ganho (0,7861).

---

## Seleção de variáveis

Três medidas de importância foram calculadas sobre o modelo com as 33 variáveis disponíveis após o tratamento (AUC 0,7870), já na configuração final. Cada uma tem uma limitação diferente:

| Medida | O que mede | Limitação |
|---|---|---|
| Ganho | Quanto cada variável reduziu o erro nas divisões das árvores | Calculada no treino; favorece variáveis com muitas categorias |
| SHAP | Contribuição média, em módulo, para a predição de cada paciente do teste | Mede influência, não perda de desempenho |
| Permutação | Quanto a AUC do teste cai quando a variável é embaralhada | Subestima variáveis correlacionadas, pois uma compensa a outra |

| Variável | Ganho | SHAP | Queda de AUC |
|---|---|---|---|
| `TIPO_ENTRADA` | 31,6% | 0,311 | 0,0346 |
| `IDADE` | 2,1% | 0,302 | 0,0314 |
| `TX_MUN_RES` | 4,4% | 0,316 | 0,0280 |
| `PRIVADO_LIBERDADE` | 5,7% | 0,136 | 0,0200 |
| `QTD_CONTATOS` | 1,6% | 0,158 | 0,0101 |
| `USA_DROGAS` | 20,9% | 0,162 | 0,0093 |
| `SOROLOGIA_HIV` | 3,5% | 0,181 | 0,0085 |
| `QTD_VULNERABILIDADES` | 4,7% | 0,171 | 0,0084 |
| `ESCOLARIDADE` | 1,5% | 0,118 | 0,0062 |
| `UF_RESIDENCIA` | 0,8% | 0,065 | 0,0054 |
| `VOL_MUN_RES` | 0,8% | 0,071 | 0,0042 |
| `SITUACAO_DE_RUA` | 4,7% | 0,056 | 0,0041 |
| `UF_NOTIFICACAO` | 0,8% | 0,058 | 0,0034 |
| `SEXO` | 2,7% | 0,072 | 0,0029 |
| `CULTURA_ESCARRO` | 1,2% | 0,079 | 0,0024 |
| `FORMA_CLINICA` | 1,6% | 0,052 | 0,0021 |
| `DIAS_DIAG_TRAT` | 0,5% | 0,051 | 0,0018 |
| `RAIO_X_TORAX` | 0,7% | 0,044 | 0,0013 |
| `RACA_COR` | 0,8% | 0,059 | 0,0009 |
| `USA_ALCOOL` | 1,9% | 0,047 | 0,0009 |
| `BACILOSCOPIA_ESCARRO` | 0,5% | 0,043 | 0,0007 |
| `TESTE_MOLECULAR` | 0,4% | 0,019 | 0,0007 |
| `TEM_DOENCA_MENTAL` | 0,5% | 0,012 | 0,0006 |
| `MES_NOTIFICACAO` | 0,4% | 0,040 | 0,0005 |
| `TABAGISTA` | 0,7% | 0,024 | 0,0005 |
| `PROFISSIONAL_SAUDE` | 0,9% | 0,009 | 0,0004 |
| `GESTANTE` | 0,5% | 0,008 | 0,0004 |
| `TEM_DIABETES` | 0,8% | 0,019 | 0,0003 |
| `RECEBE_BENEFICIO_SOCIAL` | 0,4% | 0,009 | 0,0002 |
| `HISTOPATOLOGIA` | 0,5% | 0,015 | 0,0001 |
| `VULNERAB_NAO_INFORMADAS` | 0,4% | 0,005 | 0,0001 |
| `IMIGRANTE` | 0,4% | 0,001 | 0,0000 |
| `ANO` | 1,2% | 0,185 | n/a |

`ANO` é constante no teste (todos os casos são de 2023): embaralhá-la não altera nada, e a permutação não se aplica.

**O ganho, sozinho, não é confiável.** `USA_DROGAS` responde por 20,9% do ganho, mas é apenas a sexta variável por permutação, provavelmente porque parte de seu sinal também está em `QTD_VULNERABILIDADES`. O inverso ocorre com `IDADE`: 2,1% do ganho e segunda colocada por permutação. `TX_MUN_RES` aparece em terceiro lugar, confirmando o ganho medido na seção anterior.

### Variáveis removidas

O critério é duplo: queda por permutação abaixo de 0,0005, limite do ruído do teste, e confirmação por retreino sem o grupo inteiro.

| Variável | Queda de AUC | Observação |
|---|---|---|
| `IMIGRANTE` | 0,0000 | Já contabilizada em `QTD_VULNERABILIDADES` |
| `HISTOPATOLOGIA` | 0,0001 | 83,6% nulo |
| `VULNERAB_NAO_INFORMADAS` | 0,0001 | O algoritmo já enxerga a ausência em cada campo |
| `RECEBE_BENEFICIO_SOCIAL` | 0,0002 | 40,5% nulo |
| `TEM_DIABETES` | 0,0003 | |
| `GESTANTE` | 0,0004 | 70,2% "Não se aplica" |
| `PROFISSIONAL_SAUDE` | 0,0004 | |

Retirar as sete juntas e retreinar leva a AUC de 0,7870 para 0,7868, diferença dentro do ruído.

O ganho está no formulário, não no desempenho: cada variável do modelo corresponde a um campo que o profissional de saúde preenche. A remoção tira **cinco campos** do formulário. `IMIGRANTE` sai do modelo, mas continua sendo perguntada por integrar a contagem de vulnerabilidades, e `VULNERAB_NAO_INFORMADAS` é calculada, não preenchida.

### Redundância: UF de notificação

A matriz de associação entre as variáveis do modelo (`resultados/matriz_correlacao.png`, gerada por `matriz_correlacao.py`) mostrou que `UF_NOTIFICACAO` e `UF_RESIDENCIA` são praticamente a mesma variável: associação de 0,99, porque 92,9% dos pacientes são notificados no município onde moram. Como a maioria das variáveis é categórica, a matriz usa a medida adequada a cada par: Spearman entre numéricas, V de Cramér entre categóricas e razão de correlação (eta) entre uma de cada tipo, todas de 0 a 1.

A permutação não serve para decidir esse caso: embaralhar uma das duas desfaz o que o modelo aprendeu com o par, e `UF_NOTIFICACAO` aparece com queda de 0,0034. A decisão foi tomada por retreino sem ela, repetido em três cortes temporais:

| Ano de teste | Com `UF_NOTIFICACAO` | Sem | Diferença |
|---|---|---|---|
| 2021 | 0,7721 | 0,7725 | +0,0004 |
| 2022 | 0,7819 | 0,7812 | −0,0007 |
| 2023 | 0,7868 | 0,7864 | −0,0004 |

A diferença muda de sinal entre os cortes e fica, em média, em −0,0002: `UF_RESIDENCIA` assume o papel da outra. A variável foi retirada, e com ela o modelo deixa de usar qualquer informação do município de notificação. O formulário perde mais um campo, e um campo obrigatório. O código do município de notificação continua na base, para análises.

### Variáveis testadas e mantidas

Medições com as 25 variáveis do modelo, na configuração de referência (200 árvores, treino 2015 a 2022, teste 2023):

| Variável | Resultado |
|---|---|
| `TEM_DOENCA_MENTAL`, `TABAGISTA`, `MES_NOTIFICACAO`, `TESTE_MOLECULAR`, `BACILOSCOPIA_ESCARRO` | Isoladamente próximas do ruído (0,0005 a 0,0007), mas retirá-las juntas reduz a AUC de 0,7864 para 0,7857: dividem sinal entre si |
| `ANO` | A permutação não se aplica, pois a variável é constante no teste. Retirá-la reduz a AUC de 0,7864 para 0,7841 (no modelo final, de 0,7886 para 0,7857). Teste ano a ano em `docs/reuniao_divisao_e_ano.md` |
| `RACA_COR` | Retirá-la reduz a AUC de 0,7864 para 0,7862 |

---

## Modelo

| Parâmetro | Valor |
|---|---|
| Algoritmo | XGBoost, classificação binária |
| Árvores | 1.156 (parada antecipada na validação) |
| Profundidade máxima | 6 |
| Taxa de aprendizado | 0,025 |
| Demais hiperparâmetros | `min_child_weight` 5,5; `subsample` 0,66; `colsample_bytree` 0,96; `reg_lambda` 15,9; `gamma` 0,14 |
| Variáveis | 25 |
| Escolha dos hiperparâmetros | Treino 2015 a 2021, validação 2022 |
| Treino do modelo final | 2015 a 2022 (585.912 casos) |
| Teste | 2023 (85.618 casos) |

Variáveis categóricas e valores nulos são tratados nativamente pelo algoritmo. O modelo salvo para uso no sistema é exatamente o modelo avaliado no teste.

### Sem ponderação de classes

A configuração inicial compensava o desbalanceamento entre as classes com ponderação dos casos de abandono (`scale_pos_weight`). A medição mostrou que a ponderação não melhora a capacidade de ordenação e distorce as probabilidades:

| Configuração | AUC | Probabilidade média prevista | Brier |
|---|---|---|---|
| Com ponderação | 0,7859 | 47,2% | 0,2086 |
| Sem ponderação | 0,7873 | 21,4% | 0,1348 |

Com abandono real de 21,7% em 2023, a versão ponderada atribuiria aos pacientes, em média, mais que o dobro do risco real. Como o sistema mostra a probabilidade ao profissional de saúde, ela precisa estar calibrada. A ponderação foi retirada.

### Hiperparâmetros e número de árvores

Os hiperparâmetros foram escolhidos na validação de 2022, sem tocar no teste: 12 configurações por grid search e 25 por random search. A melhor, do random search, teve AUC de 0,7837 na validação, contra 0,7812 da configuração de referência (200 árvores, profundidade 6, taxa de aprendizado 0,1). O número de árvores é definido por parada antecipada: o treino para quando a AUC da validação deixa de melhorar por 50 árvores seguidas, o que deu 1.156 árvores.

A busca também foi feita para regressão logística, árvore de decisão, random forest e SVM, e o XGBoost foi o melhor em todas as métricas. Os resultados completos estão em `docs/reuniao_validacao_modelos.md`.

### Resultados no teste (2023)

| Métrica | Valor |
|---|---|
| AUC | 0,7886 |
| KS | 0,434 |
| Brier | 0,1346 |
| Probabilidade média prevista | 21,4% |
| Abandono observado | 21,7% |

A AUC é de 0,8114 no treino (2015 a 2022), 0,7837 na validação e 0,7886 no teste: não há queda da validação para o teste. O treino verifica isso a cada execução e avisa se a AUC cair mais de 0,01 da validação para o teste.

As métricas de cada etapa, com o corte das faixas Alto e Muito alto, ficam em `resultados/metricas_etapas/` (gerado por `pipeline/metricas_etapas.py`). Treino e validação são medidos com o modelo treinado até 2021, que fez as escolhas; o teste, com o modelo final:

| Etapa | Acurácia | Precisão | Recall | F1-Score | AUC |
|---|---|---|---|---|---|
| Treino (2015 a 2021) | 80,3% | 43,3% | 60,2% | 50,4% | 0,814 |
| Validação (2022) | 75,4% | 43,1% | 63,2% | 51,2% | 0,784 |
| Teste (2023) | 74,8% | 44,6% | 65,7% | 53,1% | 0,789 |

### Faixas de risco

As faixas são definidas por percentil do risco previsto na validação (2022): Alto e Muito alto reúnem 30% dos pacientes de 2022, perto da cobertura do Tratamento Diretamente Observado no país: fizeram TDO 30,4% dos casos novos de tuberculose pulmonar de 2021 e 33,3% dos de 2024, segundo os boletins epidemiológicos de tuberculose do Ministério da Saúde de março de 2023 e de março de 2026 (Tabela 9 de cada boletim). A faixa responde, assim, à pergunta prática do serviço: se só é possível acompanhar 30% dos pacientes, quais 30%? Os cortes dependem só das probabilidades, não do desfecho, e não usam o teste.

Resultado das faixas no teste (2023):

| Faixa | Pacientes | Risco previsto | Abandono observado | Parcela dos abandonos |
|---|---|---|---|---|
| Muito alto | 11,5% | 63,5% | 63,2% | 33,6% |
| Alto | 20,4% | 33,5% | 34,1% | 32,1% |
| Moderado | 29,4% | 16,3% | 16,7% | 22,7% |
| Baixo | 38,6% | 6,3% | 6,6% | 11,7% |

A diferença entre risco previsto e abandono observado não passa de 0,7 ponto percentual em nenhuma faixa.

Como o risco geral subiu de 2022 para 2023, as faixas Alto e Muito alto reuniram 32,0% dos pacientes de 2023, e não 30%. Esse grupo concentra 65,7% dos pacientes que abandonaram o tratamento, e nele a taxa de abandono é de 44,6%, o dobro da média. Priorizando exatamente 30% dos pacientes de 2023, o modelo alcança 63,5% dos abandonos, contra 30% esperados numa escolha sem critério. As faixas devem ser recalculadas a cada retreino.

---

## Uso do modelo em produção

### Mesmo preparo no treino e na predição

O sistema recebe os campos do formulário e reconstrói as 25 variáveis do modelo com as mesmas regras do tratamento:

| Campo do formulário | Variáveis do modelo |
|---|---|
| Datas de notificação, diagnóstico e início do tratamento | `ANO`, `MES_NOTIFICACAO`, `DIAS_DIAG_TRAT`, com a mesma regra de −30 a 365 dias |
| Município de residência | `UF_RESIDENCIA`, `VOL_MUN_RES`, `TX_MUN_RES`, a partir de tabelas salvas junto com o modelo |
| Sete campos de vulnerabilidade | Os seis que são variáveis do modelo e `QTD_VULNERABILIDADES` |

Para verificar a equivalência, 2.000 pacientes de 2023 foram reconstruídos como se tivessem sido digitados no formulário. Cinco (0,25%) foram recusados por terem campo obrigatório em branco, conforme a regra descrita a seguir. Nos demais, a probabilidade calculada pelo sistema é idêntica à do pipeline de treino em 99,9% dos casos (1.994 de 1.995). O teste identificou duas divergências, corrigidas em seguida: a regra de descarte de intervalos entre diagnóstico e tratamento não havia sido replicada, e a taxa do município era gravada com cinco casas decimais, o que às vezes a fazia cair do outro lado de um ponto de corte das árvores. Hoje a taxa é gravada sem arredondamento. A diferença restante decorre de registro em que a UF informada no SINAN diverge do código do município; o sistema deriva a UF do próprio código.

### Campos obrigatórios

O teste revelou um problema: uma paciente com apenas idade e sexo informados recebia risco de 89%. A causa está em como o modelo aprende a ausência. `TIPO_ENTRADA`, a UF e o município de residência nunca ou quase nunca ficam vazios no histórico; diante da ausência deles, o modelo segue um caminho que nunca foi calibrado por dados reais, e o resultado é arbitrário.

A regra adotada deriva dos próprios dados: o treinamento registra a proporção de ausência de cada variável, e **campos vazios em menos de 1% do histórico passam a ser obrigatórios**. São nove: data de notificação, município de residência, idade, sexo, tipo de entrada, forma clínica, baciloscopia, cultura de escarro e sorologia para HIV. Todos são conhecidos no momento da notificação, e os exames têm categoria explícita para quando não foram realizados.

Nos outros catorze campos, o vazio equivale a "ignorado", o mesmo significado do código 9 convertido em nulo no tratamento, e a ausência é informação legítima: no histórico, fichas com uso de drogas em branco têm 21,3% de abandono, contra 17,5% nas preenchidas. Quando há campos em branco, o sistema devolve a estimativa acompanhada de aviso.

### Anos posteriores ao treino

Casos notificados após 2022 são posicionados pelo modelo no nível de 2022, o mais recente observado. Com a taxa de abandono em alta, isso tende a subestimar levemente o risco nos anos seguintes. O efeito foi pequeno em 2023 (21,4% previsto contra 21,7% observado), mas cresce com a distância. Se o abandono parar de subir ou cair, o efeito se inverte e o modelo passa a superestimar.

Por isso o nível será acompanhado: a cada ano fechado no SINAN, a probabilidade média prevista para os pacientes daquele ano é comparada com o abandono real. Diferença acima de 1 ponto percentual, o mesmo limite usado para as faixas de risco nos requisitos, leva ao retreino com o ano novo e ao recálculo das faixas. No teste ano a ano, com retreino anual, o modelo ficou dentro desse limite em 7 dos 8 anos; a exceção foi 2020, primeiro ano da pandemia.

---

## Questões em aberto

### Hipótese testada e não confirmada: distância até a unidade de saúde

A hipótese era que a distância e o custo de transporte dificultassem a adesão. Foi testado o único indicador disponível nos microdados: a diferença entre o município de notificação e o de residência, que indica deslocamento para o tratamento.

| Situação | Casos | Abandono |
|---|---|---|
| Trata no próprio município | 623.891 | 17,8% |
| Trata em outro município | 47.639 | 16,8% |
| Trata em outra UF | 1.571 | 15,9% |

O efeito observado foi **inverso ao esperado**: pacientes que se deslocam abandonam menos. A explicação provável é confundimento com encaminhamento a centros de referência, que oferecem acompanhamento mais estruturado.

**Limitação registrada:** a distância relevante é entre a residência e a unidade de saúde, frequentemente dentro do mesmo município. Os microdados anonimizados do SINAN não identificam a unidade de saúde, o que impede o cálculo. A variável poderá ser incorporada em etapa futura, coletada diretamente pelo formulário do sistema.

### Próximas etapas do modelo

**Retreino com os dados mais recentes.** O modelo em uso é exatamente o avaliado, treinado com 2015 a 2022. Incorporar 2023 e os anos seguintes faz parte da manutenção prevista para o Projeto Aplicado II.

**Ajuste de hiperparâmetros.** Feito por grid search e random search na validação de 2022 (ver seção *Modelo*). A cada retreino anual, a busca pode ser repetida com `pipeline/comparar_modelos.py`.

**Comparação com a literatura.** Rodrigues et al. (2024), com dados do SINAN de 2015 a 2022 e objetivo semelhante, relataram AUC entre 0,71 e 0,72 (BMC Public Health, 24:1385, doi:10.1186/s12889-024-18815-0). O modelo deste projeto atinge 0,7886 no teste de 2023, mas a comparação direta exige cuidado: aquele estudo dividiu os pacientes entre treino e teste sem separar por ano, balanceou as classes e excluiu crianças, populações vulneráveis e casos de tuberculose resistente, enquanto aqui o teste é um ano inteiro posterior ao treino e as populações vulneráveis estão entre os preditores mais fortes.
