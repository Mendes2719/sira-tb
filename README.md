# SIRA-TB

**Sistema de Identificação de Risco de Abandono do Tratamento de Tuberculose**

Estima, no momento da notificação, a probabilidade de um paciente abandonar o tratamento de tuberculose, explica o que pesou na estimativa e ordena os pacientes por risco. O objetivo é apoiar as equipes de saúde na decisão de quem deve receber Tratamento Diretamente Observado (TDO), um recurso que, em 2024, chegou a 33,3% dos casos novos de tuberculose pulmonar do país, segundo o Boletim Epidemiológico de Tuberculose do Ministério da Saúde (março de 2026).

O modelo usa os microdados públicos do SINAN (DATASUS) de 2015 a 2023: 671.530 casos encerrados como cura ou abandono. O treino usa os casos de 2015 a 2022, e os de 2023 ficam para o teste.

Projeto Integrador VI, Sistemas de Informação, PUC-Campinas, 2026.

---

## Rodar o sistema

Precisa ter instalado o **Python 3.11 ou mais novo** ([python.org](https://www.python.org/downloads/); no Windows, marque *Add python.exe to PATH*) e o **Node.js 20.19 ou mais novo** ([nodejs.org](https://nodejs.org/), versão LTS). O resto o projeto instala sozinho.

```bash
git clone https://github.com/Mendes2719/sira-tb.git
cd sira-tb
```

Depois, **Windows:** dois cliques em `iniciar.bat`. **Mac e Linux:** `./iniciar.sh`.

O `iniciar` instala as bibliotecas do Python e do front, gera as telas, prepara o banco e sobe o sistema. No fim mostra o link (`http://localhost:8000`) e abre o navegador. Entre com `demo@sira.tb` e a senha `sira2026`. Para parar, `Ctrl+C`. A primeira vez leva alguns minutos; as seguintes, segundos.

Na primeira vez em cada computador, o `iniciar` pergunta qual banco usar: o **Supabase do projeto** (pede a senha do banco) ou um **banco local**, só no seu computador, com casos fictícios. A resposta fica em `api/.env`, que tem a senha do banco e por isso **não vai para o Git**. O jeito mais fácil de usar o Supabase do projeto é receber o `api/.env` de quem já configurou, por mensagem privada, e colocá-lo na pasta `api`: com ele, o `iniciar` não pergunta nada.

**O que mostrar.** A fila tem casos fictícios e não mostra nome de paciente, de propósito: o banco guarda só um código (como `P-0C23-ACB5`), nunca o nome. Para ver o histórico de uma pessoa, clique em **Buscar paciente** e digite **Rita de Cássia Moura**, nascida em **20/04/1990**. É a paciente das telas da seção 9 do documento de projeto, com três notificações: `2026-0040`, `2026-0187` e `2026-0215`.

Para trocar de banco (um **banco local**, sem internet, por exemplo), apague o `api/.env` e rode o `iniciar` de novo: ele pergunta qual banco usar e cria outro arquivo. Guarde antes uma cópia do `api/.env` do projeto, para poder voltar ao Supabase.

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

**Priorizando 30% dos pacientes, perto da cobertura de TDO no país, o modelo alcança 64% de quem abandonou o tratamento, contra 30% numa escolha sem critério.** Nesse grupo priorizado, a taxa de abandono é de 46%, mais que o dobro da média.

As probabilidades são calibradas: em nenhuma faixa de risco a diferença entre o previsto e o observado passa de 0,7 ponto percentual.

Em cada etapa, priorizando as faixas Alto e Muito alto (treino e validação medidos com o modelo treinado até 2021, que fez as escolhas; teste, com o modelo final):

| Etapa | Acurácia | Precisão | Recall | F1-Score | AUC |
|---|---|---|---|---|---|
| Treino (2015 a 2021) | 80,3% | 43,3% | 60,2% | 50,4% | 0,814 |
| Validação (2022) | 75,4% | 43,1% | 63,2% | 51,2% | 0,784 |
| Teste (2023) | 74,8% | 44,6% | 65,7% | 53,1% | 0,789 |

As matrizes de confusão e as curvas ROC estão em `resultados/metricas_etapas/` e na seção 11 do documento de projeto ([`docs/Documentação PI VI - Tuberculose.pdf`](<docs/Documentação PI VI - Tuberculose.pdf>)).

A comparação com regressão logística, árvore de decisão, random forest e SVM, a escolha dos hiperparâmetros e a análise de overfitting estão em [`docs/reuniao_validacao_modelos.md`](docs/reuniao_validacao_modelos.md). A avaliação repetida para cada ano de 2016 a 2023, a comparação entre sortear os pacientes e dividir por ano e o papel da variável `ANO` estão em [`docs/reuniao_divisao_e_ano.md`](docs/reuniao_divisao_e_ano.md).

---

## Estrutura

```
.
├── iniciar.bat / iniciar.sh / iniciar.py  sobe o sistema com um comando (ver Rodar o sistema)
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
│   ├── avaliar_divisao_e_ano.py          sorteio x divisão por ano e efeito do ANO (fora da linha principal)
│   ├── metricas_etapas.py                métricas de treino, validação e teste (fora da linha principal)
│   └── conferir_api.py                   confere se a API reproduz a probabilidade do pipeline (RNF05)
├── api/                                  uso do modelo treinado e backend da aplicação web
│   ├── api.py                            API REST (FastAPI): todas as rotas
│   ├── servidor.py                       telas e API num endereço só (o que o iniciar sobe)
│   ├── configurar.py                     cria o api/.env e prepara o banco (chamado pelo iniciar)
│   ├── prever.py                         predição por linha de comando ou como biblioteca
│   ├── banco.py                          banco de dados: conexão e tabelas (usuários e casos)
│   ├── autenticacao.py                   senha (bcrypt) e sessão (token JWT)
│   ├── municipios.py                     busca de município pelo nome
│   ├── paciente.py                       código do paciente: nome + nascimento -> HMAC, sem gravar o nome
│   ├── municipios.json                   código IBGE, nome e UF dos 5.571 municípios
│   ├── baixar_municipios.py              gera o municipios.json a partir da API do IBGE
│   ├── criar_usuario.py                  cadastra um usuário do sistema
│   ├── popular_demo.py                   usuário e casos fictícios para demonstração
│   └── .env.exemplo                      o que vai no api/.env (endereço do Supabase e as chaves)
├── web/                                  aplicação web (React + TypeScript + Vite)
│   └── src/
│       ├── paginas/                      Login, Fila, NovoCaso, Caso, Modelo
│       ├── componentes/                  medidor de risco, fatores, busca de município...
│       ├── estilos/                      tokens.css (paleta e medidas), base.css, paginas.css
│       ├── api.ts                        chamadas à API e tipos das respostas
│       └── auth.tsx                      estado de login
├── testes/                               testes da API (pytest)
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
│   ├── divisao_e_ano/                    tabelas, figuras e resultados.json da avaliação ano a ano
│   └── metricas_etapas/                  matrizes de confusão, curvas ROC e métricas por etapa
├── exemplos/
│   └── paciente_exemplo.json             exemplo de entrada para prever.py e a API
├── docs/
│   ├── tratamento_e_variaveis.md         documentação técnica completa
│   ├── reuniao_validacao_modelos.*       validação e comparação de modelos (.md e .pdf)
│   ├── reuniao_divisao_e_ano.*           sorteio x divisão por ano e a variável ANO (.md e .pdf)
│   ├── aplicacao_web.md                  guia da aplicação web e do backend, para estudo
│   ├── Documentacao_PI_VI_Tuberculose.docx  documento de projeto (.docx)
│   ├── Documentação PI VI - Tuberculose.pdf documento de projeto (.pdf, versão de entrega)
│   ├── estudo_analise_dados.*            guia de estudo da análise de dados (.md e .pdf)
│   ├── figuras/                          diagrama de tecnologias e MER usados no documento
│   └── proposta_tuberculose.*            proposta de tema (.docx e .pdf)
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

`comparar_modelos.py` também roda depois do passo 3. Ele compara divisões de dados, pré-processamentos e oito modelos (XGBoost, regressão logística, árvore de decisão, random forest e três formas de SVM), com divisão tripla: treino de 2015 a 2021, validação em 2022 e teste em 2023. Leva cerca de uma hora e chega a usar 16 GB de memória; com `RAPIDO=1`, roda em poucos minutos com buscas reduzidas, para testar o código. `figuras_comparacao.py` redesenha as figuras a partir dos resultados salvos. Os resultados estão em [`docs/reuniao_validacao_modelos.md`](docs/reuniao_validacao_modelos.md).

`avaliar_divisao_e_ano.py` roda depois do passo 4, porque usa o modelo salvo. Ele mostra o que o modelo prevê quando só o `ANO` muda, repete o treino e o teste para cada ano de 2016 a 2023, com e sem `ANO`, compara o que o sorteio e a divisão por ano estimam para o ano seguinte e refaz a busca de hiperparâmetros com os pacientes sorteados. Leva cerca de meia hora; `RAPIDO=1` também vale aqui. Os resultados estão em [`docs/reuniao_divisao_e_ano.md`](docs/reuniao_divisao_e_ano.md).

`metricas_etapas.py` também roda depois do passo 4. Ele mede o modelo em cada etapa (treino 2015 a 2021, validação 2022 e teste 2023) com acurácia, precisão, recall, F1-Score e AUC, e desenha as matrizes de confusão e as curvas ROC usadas no documento de projeto. Leva cerca de três minutos.

`conferir_api.py` também roda depois do passo 4. Ele manda à API, como se viessem do formulário, os pacientes de 2023 com os campos obrigatórios preenchidos (85.355) e compara a probabilidade da API com a do pipeline: são iguais, com diferença de até 0,001, em 99,98% deles. As 17 diferenças vêm de fichas em que a UF de residência não corresponde ao código do município; a API usa a UF do município. Leva cerca de dois minutos.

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

Documentação interativa em `http://localhost:8000/docs`. As rotas com login pedem um token: clique em **Authorize** e entre com e-mail e senha.

| Método | Rota | Função | Acesso |
|---|---|---|---|
| GET | `/saude` | Status, métricas e faixas do modelo carregado | público |
| GET | `/campos` | Campos do formulário, valores aceitos e quais são obrigatórios | público |
| POST | `/prever` | Risco de um paciente, sem gravar | login |
| POST | `/priorizar` | Lista de pacientes ordenada do maior para o menor risco | login |
| POST | `/auth/login` | E-mail e senha, devolve o token | público |
| POST | `/auth/logout` | Encerra a sessão: o token deixa de valer | login |
| GET | `/auth/eu` | Usuário logado | login |
| GET | `/municipios?busca=` | Busca de município pelo nome | login |
| POST | `/casos` | Cadastra um caso: calcula o risco, grava e devolve o resultado | login |
| GET | `/casos` | Lista priorizada; filtros `faixa`, `inicio`, `fim`, `municipio` | login |
| GET | `/casos/{id}` | Detalhe de um caso, com a explicação gravada no cadastro e os outros casos do mesmo paciente | login |
| POST | `/casos/busca-paciente` | Casos de um paciente, pelo nome completo e data de nascimento | login |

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

A API só aceita chamadas do navegador vindas do endereço do front (`SIRA_ORIGENS` no `api/.env`, por padrão `http://localhost:5173`).

---

## Aplicação web

Login, cadastro de caso com o resultado na hora, fila priorizada com filtros e gráficos, detalhe de cada caso e uma página sobre o modelo (RF09 a RF14).

**Código do paciente.** O cadastro pede o nome completo e a data de nascimento, mas não grava nenhum dos dois: eles viram um código (HMAC-SHA256 com uma chave só do servidor, em `api/paciente.py`) que reconhece a mesma pessoa numa nova notificação. Assim o sistema avisa quando o paciente já tem caso anterior (sinal de reingresso ou recidiva) e permite buscar os casos de um paciente pelo nome, sem que o banco tenha nome de ninguém. O guia completo, com o caminho de uma requisição e as decisões do backend, está em [`docs/aplicacao_web.md`](docs/aplicacao_web.md).

Para só usar o sistema, basta o `iniciar` (ver [Rodar o sistema](#rodar-o-sistema)). O que vem abaixo é para quem vai mexer no código.

### Banco de dados (Supabase)

O banco é o PostgreSQL do Supabase. O `iniciar` cria o `api/.env` na primeira vez; para escrever à mão, o modelo é `api/.env.exemplo`. O `DATABASE_URL` é o endereço do **Session pooler** (`aws-0-us-east-2.pooler.supabase.com`), que o `iniciar` monta sozinho a partir da senha. A conexão direta (`db.kbywisojtivinvjaaorn.supabase.co`) não serve aqui: ela só tem endereço IPv6, e numa rede só com IPv4 a API não conecta.

As tabelas são criadas sozinhas na primeira vez que a API sobe, já com RLS ligado: sem isso, a API REST automática do Supabase deixaria os casos legíveis com a chave pública do projeto.

A `SIRA_CHAVE_PACIENTE` **nunca** pode mudar depois que houver casos no banco, e tem de ser a mesma em todo computador que usa o mesmo banco: com chaves diferentes, o mesmo paciente ganharia um código em cada computador. Por isso o banco guarda um resumo da chave (não a chave) e a API se recusa a subir com outra.

Sem `DATABASE_URL`, a API usa um SQLite local (`api/sira.db`). Os testes sempre usam um banco temporário próprio.

### Usuários

Não há cadastro aberto: quem cria contas é o administrador.

```bash
python api/criar_usuario.py "Nome Completo" email@exemplo.com
```

Para a demonstração, `popular_demo.py` cria o usuário `demo@sira.tb` (senha `sira2026`) e 60 casos **fictícios**, que passam pelo modelo de verdade:

```bash
python api/popular_demo.py
```

### Desenvolver

Para ver cada alteração na tela sem gerar a versão de produção de novo, rode a API e o Vite separados, em dois terminais, a partir da raiz:

```bash
python -m uvicorn api:app --app-dir api --reload
```

```bash
cd web && npm run dev
```

Abra `http://localhost:5173`. No desenvolvimento o Vite repassa as chamadas de `/api` para a API em `:8000`. Use o Python do `.venv` que o `iniciar` criou (`.venv\Scripts\python` no Windows, `.venv/bin/python` no Mac e Linux), ou instale o `requirements.txt` no seu.

### Testes

```bash
python -m pytest testes
```

Cobrem os critérios de aceitação de RF09 a RF13, RNF01, RNF02 e RNF09: rotas sem token recusadas, logout que invalida o token, campo obrigatório faltando, o paciente de exemplo dando 61,1%, lista em ordem com filtros combinados, o detalhe igual ao cadastro, o nome do paciente ausente do banco, o mesmo paciente reconhecido com o nome escrito de outro jeito, o homônimo separado pela data de nascimento e o banco recusando outra chave de paciente. `cd web && npm run build` confere os tipos do front e gera a versão de produção.

---

## Como o modelo funciona

**Algoritmo.** XGBoost, classificação binária, 1.156 árvores, profundidade 6, taxa de aprendizado 0,025. Os hiperparâmetros foram escolhidos por random search na validação de 2022, e o número de árvores por parada antecipada: o treino para quando a AUC da validação deixa de melhorar. Valores nulos e variáveis categóricas são tratados nativamente. A interpretação de cada predição usa SHAP, calculado pelo próprio XGBoost: é uma técnica de explicação sobre o mesmo modelo, e não um segundo algoritmo. Cada fator é apresentado em pontos percentuais: quanto a probabilidade cairia se aquele fator fosse retirado da conta.

**Variáveis.** 25, todas disponíveis no momento da notificação. Qualquer campo que só existe durante ou depois do tratamento foi removido, para o modelo não aprender com informação que não teria na hora de decidir.

**Município.** O código do município tem mais de cinco mil categorias e, usado diretamente, piora o modelo. Ele entra como duas variáveis numéricas, o volume de casos e a taxa histórica de abandono, calculadas apenas com os anos de treino e salvas junto com o modelo. A taxa de municípios com poucos casos é suavizada em direção à média nacional.

**Campos obrigatórios.** Nove dos vinte e três campos do formulário são obrigatórios. A regra vem dos dados: campos que quase nunca ficaram vazios no histórico não ensinaram ao modelo o que a ausência significa, e deixá-los em branco produziria um palpite arbitrário. Nos demais, o vazio equivale a "ignorado", que é informação legítima.

O detalhamento de cada decisão, com as medições que a sustentam, está em [`docs/tratamento_e_variaveis.md`](docs/tratamento_e_variaveis.md).

---

## Limitações

**O sistema não diagnostica e não prescreve.** Ele estima risco de abandono e ordena pacientes. A decisão continua com a equipe de saúde.

**O modelo aprende com o passado.** Casos notificados depois de 2022 são posicionados no nível mais recente que o modelo observou: ele não projeta a tendência, e a previsão é a mesma para qualquer ano depois de 2022. Com a taxa de abandono em alta, isso tende a subestimar levemente o risco, e o efeito cresce com o tempo; se o abandono cair, passa a superestimar. Por isso, a cada ano fechado no SINAN, a probabilidade média prevista será comparada com o abandono real, e uma diferença acima de 1 ponto percentual leva ao retreino com o ano novo. O teste ano a ano está em [`docs/reuniao_divisao_e_ano.md`](docs/reuniao_divisao_e_ano.md).

**Dados incompletos elevam a estimativa.** No histórico, fichas mal preenchidas estão associadas a mais abandono, e o modelo aprendeu isso. Quando há campos em branco, a resposta vem acompanhada de aviso.

**Os dados são anonimizados.** Os microdados do SINAN não identificam pacientes nem unidades de saúde, e o `metadados.json` guarda apenas categorias, métricas e tabelas agregadas por município. Na aplicação, o nome e a data de nascimento informados no cadastro não são gravados; o banco guarda só o código do paciente (pseudonimização, LGPD art. 13).

---

## Equipe

Bruno Martins Rodrigues, Lucas Silva Brites, Mateo Shimizu Arbulu, Murilo de Santana Mendes e Pedro Henrique Lange Souza.

Orientação: Prof. Dimas Augusto Mendes Lemes.

Dados: Sistema de Informação de Agravos de Notificação (SINAN), Ministério da Saúde, via DATASUS.
