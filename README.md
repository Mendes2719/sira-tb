# SIRA-TB

**Sistema de Identificação de Risco de Abandono do Tratamento de Tuberculose**

Estima, no momento da notificação, a probabilidade de um paciente abandonar o tratamento de tuberculose, explica o que pesou na estimativa e ordena os pacientes por risco. O objetivo é apoiar as equipes de saúde na decisão de quem deve receber Tratamento Diretamente Observado (TDO), um recurso que hoje alcança menos de um terço dos pacientes.

O modelo é treinado com os microdados públicos do SINAN (DATASUS), 2015 a 2023: 671.530 casos encerrados como cura ou abandono.

Projeto Integrador VI — Sistemas de Informação, PUC-Campinas, 2026.

---

## Resultados

Avaliação com divisão temporal tripla. Os hiperparâmetros e as faixas de risco foram escolhidos com treino de 2015 a 2021 e validação em 2022; o modelo final foi treinado com 2015 a 2022 e testado em 2023 (85.618 pacientes nunca vistos pelo modelo).

| Métrica | Valor |
|---|---|
| AUC | 0,7886 |
| KS | 0,434 |
| Brier | 0,1346 |
| Probabilidade média prevista | 21,4% |
| Abandono observado | 21,7% |

**Priorizando 30% dos pacientes, a cobertura atual de TDO no país, o modelo alcança 64% de quem abandonou o tratamento, contra 30% numa escolha sem critério.** Nesse grupo priorizado, a taxa de abandono é de 46%, mais que o dobro da média.

As probabilidades são calibradas: em nenhuma faixa de risco a diferença entre o previsto e o observado passa de 0,7 ponto percentual.

A comparação com regressão logística, árvore de decisão, random forest e SVM, a escolha dos hiperparâmetros e a análise de overfitting estão em [`docs/reuniao_validacao_modelos.md`](docs/reuniao_validacao_modelos.md). A avaliação repetida para cada ano de 2016 a 2023, a comparação entre sortear os pacientes e dividir por ano e o papel da variável `ANO` estão em [`docs/reuniao_divisao_e_ano.md`](docs/reuniao_divisao_e_ano.md).

---

## Estrutura

```
.
├── pipeline/                             preparação dos dados e treino (roda uma vez)
│   ├── baixar_tuberculose.py             1. baixa os microdados do SINAN
│   ├── tratar_tuberculose.py             2. limpeza e padronização
│   ├── remover_variaveis.py              3. seleção de variáveis
│   ├── treinar_modelo.py                 4. treino e avaliação
│   ├── base_modelo.py                    módulo comum: tipos, divisão temporal, município
│   ├── importancia_variaveis.py          análise de importância (fora da linha principal)
│   ├── matriz_correlacao.py              matriz de associação (fora da linha principal)
│   ├── comparar_modelos.py               validação e comparação de modelos (fora da linha principal)
│   ├── figuras_comparacao.py             figuras da comparação, sem retreinar
│   └── avaliar_divisao_e_ano.py          sorteio x divisão por ano e efeito do ANO (fora da linha principal)
├── api/                                  uso do modelo treinado
│   ├── prever.py                         predição por linha de comando ou como biblioteca
│   └── api.py                            API REST (FastAPI)
├── modelo/                               gerado pelo treino; é tudo que a API precisa
│   ├── modelo.json                       árvores do XGBoost
│   └── metadados.json                    categorias, tabelas de município, faixas, métricas
├── dados/                                microdados do SINAN; só o .dbc é versionado
│   ├── brutos/
│   │   ├── TUBEBR16.dbc                  2016, baixado manualmente do DATASUS
│   │   ├── TUBEBR16.dbf                  convertido do .dbc pelo passo 1
│   │   └── TuberculoseDadosBrutos.csv    saída do passo 1
│   └── processados/
│       ├── TuberculoseDadosTratados.csv  saída do passo 2 (37 colunas)
│       └── TuberculoseDadosModelo.csv    saída do passo 3 (29 colunas)
├── resultados/                           gerado pelas análises
│   ├── importancia_variaveis.csv
│   ├── importancia_variaveis.png
│   ├── matriz_correlacao.csv
│   ├── matriz_correlacao.png
│   ├── comparacao_modelos/               tabelas, figuras e resultados.json da comparação
│   └── divisao_e_ano/                    tabelas, figuras e resultados.json da avaliação ano a ano
├── exemplos/
│   └── paciente_exemplo.json             exemplo de entrada para prever.py e a API
├── docs/
│   ├── tratamento_e_variaveis.md         documentação técnica completa
│   ├── reuniao_validacao_modelos.*       validação e comparação de modelos (.md e .pdf)
│   ├── reuniao_divisao_e_ano.*           sorteio x divisão por ano e a variável ANO (.md e .pdf)
│   ├── Documentacao_PI_VI_Tuberculose.*  documento de projeto (.docx e .pdf)
│   ├── proposta_tuberculose.*            proposta de tema (.docx e .pdf)
│   └── referencias/                      slides da disciplina e documentação de exemplo (G10)
├── requirements.txt
└── .gitignore
```

Os CSVs de `dados/` passam de 130 MB cada, acima do limite de 100 MB do GitHub, e ficam fora do repositório pelo `.gitignore`, assim como o `.dbf`. Quem clona o projeto recria esses arquivos rodando o pipeline. Só o `TUBEBR16.dbc` é versionado, porque a biblioteca de download não o fornece. O que o sistema precisa em produção é apenas a pasta `modelo/`, com cerca de 1,8 MB.

---

## Instalação

```bash
pip install -r requirements.txt
```

As versões estão fixadas de propósito. Quem roda a API precisa da mesma versão do XGBoost usada no treino, ou o modelo salvo não carrega corretamente.

Os comandos deste README são executados a partir da raiz do projeto.

---

## Ordem de execução

Roda uma vez. Depois disso, só a pasta `modelo/` é usada.

```bash
python pipeline/baixar_tuberculose.py
python pipeline/tratar_tuberculose.py
python pipeline/remover_variaveis.py
python pipeline/treinar_modelo.py
```

| # | Script (`pipeline/`) | Entrada | Saída |
|---|---|---|---|
| 1 | `baixar_tuberculose.py` | PySUS e `dados/brutos/TUBEBR16.dbc` | `dados/brutos/TuberculoseDadosBrutos.csv` |
| 2 | `tratar_tuberculose.py` | `dados/brutos/TuberculoseDadosBrutos.csv` | `dados/processados/TuberculoseDadosTratados.csv` (37 colunas) |
| 3 | `remover_variaveis.py` | `dados/processados/TuberculoseDadosTratados.csv` | `dados/processados/TuberculoseDadosModelo.csv` (29 colunas) |
| 4 | `treinar_modelo.py` | `dados/processados/TuberculoseDadosModelo.csv` | `modelo/modelo.json`, `modelo/metadados.json` |

O ano de 2016 não é servido pelo FTP do DATASUS através da biblioteca e precisou ser baixado manualmente em formato DBC. O arquivo está versionado em `dados/brutos/TUBEBR16.dbc`, e o passo 1 o converte e junta aos demais anos.

`base_modelo.py` não é executado diretamente: é importado pelos passos 3 e 4. As análises são opcionais e gravam em `resultados/` as tabelas e os gráficos usados na documentação, nada de que o sistema dependa: `importancia_variaveis.py` roda depois do passo 2, sobre todas as variáveis candidatas, e `matriz_correlacao.py` roda depois do passo 3, sobre as variáveis do modelo.

`comparar_modelos.py` também roda depois do passo 3. Ele compara divisões de dados, pré-processamentos e oito modelos (XGBoost, regressão logística, árvore de decisão, random forest e três formas de SVM), com divisão tripla: treino 2015–2021, validação 2022 e teste 2023. Leva cerca de uma hora e chega a usar 16 GB de memória; com `RAPIDO=1`, roda em poucos minutos com buscas reduzidas, para testar o código. `figuras_comparacao.py` redesenha as figuras a partir dos resultados salvos. Os resultados estão em [`docs/reuniao_validacao_modelos.md`](docs/reuniao_validacao_modelos.md).

`avaliar_divisao_e_ano.py` roda depois do passo 4, porque usa o modelo salvo. Ele mostra o que o modelo prevê quando só o `ANO` muda, repete o treino e o teste para cada ano de 2016 a 2023, com e sem `ANO`, compara o que o sorteio e a divisão por ano estimam para o ano seguinte e refaz a busca de hiperparâmetros com os pacientes sorteados. Leva cerca de meia hora; `RAPIDO=1` também vale aqui. Os resultados estão em [`docs/reuniao_divisao_e_ano.md`](docs/reuniao_divisao_e_ano.md).

Refaça a partir do passo alterado sempre que mexer no tratamento ou na lista de variáveis. As tabelas de município e a lista de categorias são geradas no treino e gravadas no `metadados.json`, então retreinar sem refazer o tratamento não resolve mudança de coluna.

---

## Usando o modelo

### Linha de comando

```bash
python api/prever.py exemplos/paciente_exemplo.json   # lê de um arquivo
python api/prever.py                                  # pergunta campo a campo
```

Saída:

```
Probabilidade estimada de abandono: 61.1%
Faixa de risco: Muito alto (risco maior que 95% dos pacientes)

Partindo de 17.1%, o ponto de partida do modelo,
os fatores que mais pesaram foram:
   +26.7 p.p.  Tipo de entrada: Reingresso apos abandono
    +6.6 p.p.  Uso de drogas ilicitas: Sim
    +5.1 p.p.  Data da notificacao: 2026-09-10
    -3.9 p.p.  Sorologia para HIV: Negativo
    +3.6 p.p.  Numero de vulnerabilidades: 3
```

### API

```bash
python -m uvicorn api:app --app-dir api --reload
```

O `--app-dir api` é necessário: sem ele, rodando da raiz, o uvicorn encontra a pasta `api/` em vez do arquivo `api.py` e falha com `Attribute "app" not found in module "api"`. Usar `python -m uvicorn` em vez de `uvicorn` evita depender de o comando estar no PATH.

Documentação interativa em `http://localhost:8000/docs`.

| Método | Rota | Função |
|---|---|---|
| GET | `/saude` | Status e métricas do modelo carregado |
| GET | `/campos` | Campos do formulário, valores aceitos e quais são obrigatórios |
| POST | `/prever` | Risco de um paciente |
| POST | `/priorizar` | Lista de pacientes ordenada do maior para o menor risco |

O `/campos` existe para o front não precisar duplicar nada: ele devolve o formulário inteiro, incluindo as opções de cada campo. Se o modelo for retreinado com categorias diferentes, a API acompanha sozinha.

Resposta de `/prever`:

```json
{
  "probabilidade": 0.6108,
  "faixa": "Muito alto",
  "percentil": 95,
  "probabilidade_base": 0.1707,
  "fatores": [
    {"fator": "Tipo de entrada", "valor": "Reingresso apos abandono",
     "efeito": "aumenta", "pontos_percentuais": 26.7, "peso": 1.096}
  ],
  "avisos": []
}
```

O CORS está liberado para desenvolvimento e precisa ser restringido antes de qualquer publicação.

---

## Como o modelo funciona

**Algoritmo.** XGBoost, classificação binária, 1.156 árvores, profundidade 6, taxa de aprendizado 0,025. Os hiperparâmetros foram escolhidos por random search na validação de 2022, e o número de árvores por parada antecipada: o treino para quando a AUC da validação deixa de melhorar. Valores nulos e variáveis categóricas são tratados nativamente. A interpretação de cada predição usa SHAP, calculado pelo próprio XGBoost — é uma técnica de explicação sobre o mesmo modelo, não um segundo algoritmo. Cada fator é apresentado em pontos percentuais: quanto a probabilidade cairia se aquele fator fosse retirado da conta.

**Variáveis.** 25, todas disponíveis no momento da notificação. Qualquer campo que só existe durante ou depois do tratamento foi removido, para o modelo não aprender com informação que não teria na hora de decidir.

**Município.** O código do município tem mais de cinco mil categorias e, usado diretamente, piora o modelo. Ele entra como duas variáveis numéricas — volume de casos e taxa histórica de abandono —, calculadas apenas com os anos de treino e salvas junto com o modelo. A taxa de municípios com poucos casos é suavizada em direção à média nacional.

**Campos obrigatórios.** Nove dos vinte e três campos do formulário são obrigatórios. A regra vem dos dados: campos que quase nunca ficaram vazios no histórico não ensinaram ao modelo o que a ausência significa, e deixá-los em branco produziria um palpite arbitrário. Nos demais, o vazio equivale a "ignorado", que é informação legítima.

O detalhamento de cada decisão, com as medições que a sustentam, está em [`docs/tratamento_e_variaveis.md`](docs/tratamento_e_variaveis.md).

---

## Limitações

**O sistema não diagnostica e não prescreve.** Ele estima risco de abandono e ordena pacientes. A decisão continua com a equipe de saúde.

**O modelo aprende com o passado.** Casos notificados depois de 2022 são posicionados no nível mais recente que o modelo observou: ele não projeta a tendência, e a previsão é a mesma para qualquer ano depois de 2022. Com a taxa de abandono em alta, isso tende a subestimar levemente o risco, e o efeito cresce com o tempo; se o abandono cair, passa a superestimar. Por isso, a cada ano fechado no SINAN, a probabilidade média prevista será comparada com o abandono real, e uma diferença acima de 1 ponto percentual leva ao retreino com o ano novo. O teste ano a ano está em [`docs/reuniao_divisao_e_ano.md`](docs/reuniao_divisao_e_ano.md).

**Dados incompletos elevam a estimativa.** No histórico, fichas mal preenchidas estão associadas a mais abandono, e o modelo aprendeu isso. Quando há campos em branco, a resposta vem acompanhada de aviso.

**A variável `RACA_COR` continua no modelo** enquanto o grupo não decide sobre seu uso. Retirá-la custa 0,0002 de AUC, ou seja, a decisão é ética e não técnica. Ela será acompanhada da auditoria de viés prevista no projeto.

**Os dados são anonimizados.** Os microdados do SINAN não identificam pacientes nem unidades de saúde, e o `metadados.json` guarda apenas categorias, métricas e tabelas agregadas por município.

---

## Equipe

Bruno Martins Rodrigues, Lucas Silva Brites, Mateo Shimizu Arbulu, Murilo de Santana Mendes e Pedro Henrique Lange Souza.

Orientação: Prof. Dimas Augusto Mendes Lemes.

Dados: Sistema de Informação de Agravos de Notificação (SINAN), Ministério da Saúde, via DATASUS.
