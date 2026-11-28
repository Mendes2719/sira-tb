# Aplicação web do SIRA-TB

Guia da parte que implementa os requisitos RF09 a RF14: o backend (banco, login, casos) e as telas. Foi escrito para estudar antes da apresentação: cada seção diz **o que** o código faz e **por que** ele é assim.

---

## 1. As três camadas

```
Navegador (React)  ──HTTP/JSON──▶  API (FastAPI)  ──SQL──▶  PostgreSQL (Supabase)
   web/src/                          api/                     usuarios, casos
                                       │
                                       └──▶ modelo/ (XGBoost, só leitura)
```

- **Modelo** (`modelo/`): arquivos gerados pelo treino. A API só lê.
- **API** (`api/`): recebe os pedidos, confere o login, chama o modelo, grava e lê do banco.
- **Aplicação web** (`web/`): as telas. Não sabe nada de modelo nem de banco; só chama a API.

É a separação do RNF06: retreinar o modelo não muda as telas (o formulário vem de `/campos`), e mudar o visual não mexe na API.

---

## 2. O backend, arquivo por arquivo

São arquivos curtos. Para achar qualquer coisa:

| Pergunta | Arquivo |
|---|---|
| Quais rotas existem e o que cada uma faz? | `api.py` |
| Como o risco é calculado? | `prever.py` (já existia) |
| Quais tabelas existem? Como conecta no banco? | `banco.py` |
| Como a senha é guardada? Como o login é conferido? | `autenticacao.py` |
| Como funciona a busca de município? | `municipios.py` |
| Como o sistema reconhece o paciente sem guardar o nome? | `paciente.py` |
| Como o sistema sobe com um comando só? | `iniciar.py`, `configurar.py`, `servidor.py` |

### `banco.py`: duas tabelas

**usuarios**: `id`, `nome`, `email` (único), `senha_hash`, `sessao`.

**casos**: o identificador que a equipe usa (nº da notificação), o `codigo_paciente` (ver `paciente.py` abaixo; o nome nunca), as colunas que a lista filtra e ordena (`data_notificacao`, `municipio_codigo`, `probabilidade`, `faixa`), o formulário inteiro em `dados` (JSON), a resposta inteira do modelo em `resultado` (JSON), e a rastreabilidade: `criado_em`, `criado_por_id`, `versao_modelo`.

Por que guardar `resultado` em vez de recalcular quando alguém abre o caso? Porque o RF13 pede que o detalhe mostre **o mesmo** que apareceu no cadastro, e o RNF09 pede que, depois de um retreino, as predições antigas continuem consultáveis com a versão que as gerou. Se recalculasse, um retreino mudaria o passado.

Por que algumas colunas fora do JSON? Filtrar e ordenar dentro de um JSON é lento e depende do banco. Com colunas próprias e **índices** (`index=True`), a lista priorizada é um `SELECT ... WHERE ... ORDER BY probabilidade DESC` simples.

Quem cria as tabelas é o próprio SQLAlchemy (`criar_tabelas()`), na primeira vez que a API sobe. O mesmo código roda em SQLite (sem `api/.env`) e em PostgreSQL (com `api/.env`), porque nenhuma linha usa recurso exclusivo de um dos dois.

**Supabase e RLS.** No Supabase, toda tabela do schema `public` ganha uma API REST automática, que qualquer pessoa com a chave pública do projeto pode chamar. Sem proteção, os casos (dados de saúde) ficariam legíveis por ela. `criar_tabelas()` liga o *Row Level Security* sem nenhuma política: a API automática passa a não ver nada. A nossa API não é afetada, porque conecta como **dona** das tabelas, e a dona não passa pelo RLS.

### `autenticacao.py`: senha e token

**Senha.** Nunca é guardada; só o hash `bcrypt` (RNF01). O bcrypt mistura um "sal" aleatório em cada hash, então duas senhas iguais geram hashes diferentes, e o hash não volta para a senha. No login, `bcrypt.checkpw` refaz a conta e compara.

**Token JWT.** Depois do login, a API devolve um token assinado com a chave `SIRA_SEGREDO`. Ele carrega três coisas: quem é (`sub`), qual sessão (`sessao`) e até quando vale (`exp`, 8 horas). O front manda o token em todo pedido (`Authorization: Bearer ...`). Como vem assinado, a API sabe que não foi alterado sem precisar de uma tabela de sessões.

**`usuario_atual()`.** É a função que protege as rotas. Ela abre o token, confere a assinatura e a validade, busca o usuário e confere o número da sessão. Qualquer falha vira **401** e a rota nem roda. Em `api.py`, uma rota protegida tem `dependencies=LOGIN` ou recebe `usuario = Depends(usuario_atual)`.

**Logout de verdade.** JWT puro não tem logout: o token vale até expirar, mesmo que o navegador o apague. O RF09 pede que o logout "bloqueie o acesso às rotas protegidas". A solução é o campo `sessao` do usuário: o logout soma 1 a ele, e todo token emitido antes carrega o número velho, então passa a ser recusado. Um campo inteiro resolve, sem lista de tokens revogados. (Efeito colateral aceito: o logout encerra a sessão em todos os aparelhos do usuário.)

### `api.py`: o caminho de um cadastro (RF10 e RF11)

`POST /casos`, passo a passo:

1. **Login.** `Depends(usuario_atual)` confere o token. Sem token válido: 401.
2. **Validação.** O corpo é conferido pelo esquema `NovoCaso`, montado a partir dos campos do modelo: tipo de cada campo, opções aceitas, obrigatórios. Campo obrigatório faltando ou opção inexistente: **422**, com o nome do campo no `loc` (é o que o front usa para destacar o campo certo).
3. **Predição.** `preditor.prever(dados)` reconstrói as variáveis com as mesmas regras do treino e devolve probabilidade, faixa, percentil, fatores e avisos.
4. **Gravação.** Um `Caso` com os dados, o resultado, a hora, o usuário e a versão do modelo. O nome do município vem de `municipios.json`.
5. **Resposta.** O caso completo, com a posição na fila (`quantos têm risco maior + 1`). O front abre a tela de resultado com essa resposta, sem buscar de novo.

`GET /casos` é a lista priorizada (RF12): começa com `ORDER BY probabilidade DESC` e cada filtro preenchido acrescenta um `WHERE`. Por isso os filtros se combinam.

### `paciente.py`: reconhecer o paciente sem guardar o nome

O cadastro pede o **nome completo** e a **data de nascimento**, mas nenhum dos dois vai para o banco. Eles entram, viram um código e são descartados:

```
"Rita de Cássia Moura" + 1990-04-20
   └─ normalizar: "RITA DE CASSIA MOURA|1990-04-20"
      └─ HMAC-SHA256 com a chave SIRA_CHAVE_PACIENTE
         └─ 0c23acb5...   (64 caracteres, é o que fica no banco)
            └─ na tela: P-0C23-ACB5
```

Para que serve: a mesma pessoa notificada de novo ganha o **mesmo código**, então o sistema avisa no cadastro que "este paciente já tem outro caso" (sinal de reingresso ou recidiva), mostra o histórico no detalhe e deixa buscar os casos de um paciente pelo nome. Tudo isso sem o banco ter o nome de ninguém.

As decisões, uma por uma:

- **Por que a data de nascimento, e não as datas do caso, para separar homônimos?** As datas do caso e o nº da notificação mudam a cada notificação. Com eles, o mesmo paciente notificado de novo ganharia outro código, e o código deixaria de reconhecer a pessoa, que é o objetivo. A data de nascimento não muda e separa duas "Maria da Silva". Nome + nascimento é também o que o SUS usa para ligar registros de uma pessoa.
- **Por que normalizar o nome?** Para "Rita de Cássia Moura" e "rita de cassia MOURA" darem o mesmo código: tira acento, põe em maiúscula, deixa só letras e um espaço entre as palavras. O que a normalização não resolve é sobrenome faltando ("Rita Moura" ≠ "Rita de Cássia Moura"); por isso a tela pede o nome completo, como no documento, e recusa nome de uma palavra só.
- **Por que HMAC, e não um hash simples?** Nomes e datas de nascimento são poucos. Com SHA-256 puro, quem tivesse o banco poderia calcular o hash de todos os nomes comuns com todas as datas (algo como 100 mil nomes × 36 mil datas) e descobrir quem é cada código. O HMAC mistura na conta uma chave que só o servidor tem; sem ela, não há como refazer a conta.
- **Por que uma chave separada da dos tokens?** Trocar `SIRA_SEGREDO` só derruba as sessões abertas, o que é normal. Trocar `SIRA_CHAVE_PACIENTE` faria todos os casos antigos deixarem de ser reconhecidos. Por isso ela é outra, e **nunca** muda depois que houver casos no banco.
- **Por que o banco guarda um resumo da chave?** O Supabase é um banco só, usado por todos os computadores do projeto, mas cada computador roda a sua cópia da API com o seu `api/.env`. Com chaves diferentes, o mesmo paciente ganharia um código em cada computador, e nada na tela avisaria. O primeiro computador grava no banco (tabela `configuracao`) 16 caracteres do SHA-256 da chave; a API dos outros compara e se recusa a subir se não bater. O resumo deixa comparar duas chaves, mas não deixa voltar dele para a chave, então guardá-lo ao lado dos códigos não enfraquece a pseudonimização.
- **A busca é POST, não GET.** O que vai no endereço (`?nome=...`) fica gravado no log do servidor e no histórico do navegador. Nome e nascimento vão no corpo do pedido. Conferido: depois de uma busca, o log da API mostra só `POST /casos/busca-paciente`, sem nome.
- **Só a forma curta sai da API.** O código inteiro (64 caracteres) fica no banco; a tela recebe só `P-0C23-ACB5`, que basta para a equipe comparar casos de olho.
- **LGPD.** Isto é **pseudonimização** (art. 13, §4º): o código ainda é dado pessoal enquanto a chave existir, mas o banco sozinho não revela quem é o paciente. É uma camada a mais sobre o que já era exigido (RNF02).

Os testes conferem tudo isso: a linha crua do banco não contém nenhum pedaço do nome nem a data de nascimento; o mesmo paciente com o nome digitado de outro jeito é reconhecido; o homônimo com outra data de nascimento não é; e nascimento depois da notificação é recusado.

### `iniciar.py`, `configurar.py` e `servidor.py`: rodar com um comando

Quem só quer usar o sistema roda `iniciar.bat` (Windows) ou `iniciar.sh` (Mac e Linux). Os dois só acham o Python e chamam o `iniciar.py`, que faz quatro etapas, cada uma pulada quando já está feita:

1. cria o `.venv` e instala o `requirements.txt` (guarda um resumo do arquivo; só reinstala se ele mudar);
2. instala as bibliotecas do front com `npm ci` e gera `web/dist` (só gera de novo se algum arquivo do front for mais novo que a última versão);
3. roda `configurar.py`, que na primeira vez pergunta qual banco usar, testa a conexão antes de gravar o `api/.env`, cria as tabelas e, se o banco estiver vazio, o usuário de demonstração e 60 casos fictícios;
4. sobe o `servidor.py` e abre o navegador.

O `iniciar.py` usa só a biblioteca padrão do Python porque roda **antes** de as bibliotecas do projeto existirem: é ele que as instala.

O `servidor.py` junta tudo num endereço só: a API em `/api` (o caminho que o front já usa) e as telas prontas no resto. Um link, um processo, nenhuma configuração de CORS. Um detalhe: endereços como `/casos/12` não são arquivos no servidor, quem os entende é o React Router no navegador; por isso o servidor responde com o `index.html` a qualquer endereço que não seja arquivo, senão o F5 numa tela dessas daria "Not Found". No desenvolvimento continua valendo o Vite, que recarrega a tela a cada alteração.

Ele atende só `127.0.0.1`: o sistema fica acessível no próprio computador, não na rede da faculdade.

### `municipios.py`: busca pelo nome

O modelo usa o código IBGE de 6 dígitos (o do SINAN), mas ninguém sabe o código de cor. `municipios.json` (gerado por `baixar_municipios.py` a partir da API pública do IBGE) liga nome e código. A busca ignora acento e maiúscula e põe primeiro o nome exato, depois os que começam com o texto, depois os que só o contêm: sem isso, "campinas" trazia "Campinas do Piauí" antes de Campinas (foi um teste que pegou).

---

## 3. As telas

| Tela | Requisitos | O que tem |
|---|---|---|
| Login | RF09 | três números do projeto, erro de credencial, aviso de sessão encerrada |
| Fila de prioridade | RF12, RF14 | filtros por faixa, período e município; quatro indicadores; dois gráficos; tabela com o limite do TDO |
| Novo caso | RF10 | formulário montado de `/campos`; obrigatórios marcados; erro ao lado do campo; busca de município |
| Caso | RF11, RF13, RNF08, RNF09 | medidor de risco, fatores, avisos, limite de uso, dados informados, quem/quando/versão |
| Sobre o modelo | RNF04, RNF08 | métricas do teste de 2023, calibração por faixa, limites de uso |

Detalhes que valem citar:

- **O formulário não conhece campo nenhum.** `CampoFormulario.tsx` decide o controle pelo tipo que a API informa: data vira calendário, até 4 opções viram pílulas, mais que isso vira lista. A tela só decide a arrumação em seções; um campo novo que a API mande cai em "Outros campos".
- **Calendário e listas próprios.** `CampoData` e `CampoSelecao` substituem o `<input type="date">` e o `<select>` do navegador, que não seguem a paleta e mudam de um navegador para outro. A data pode ser digitada (as barras entram sozinhas) ou escolhida no calendário, que abre a escolha de ano e mês pelo título. Os dois funcionam pelo teclado (setas, Enter, Esc).
- **Sim, Não e Ignorado têm cada um a sua cor.** Marcado, "Sim" fica azul, "Não" fica grafite e "Ignorado" fica cinza-claro, para a coluna de vulnerabilidades ser lida de relance. Não são verde e vermelho de propósito: nessas perguntas "Sim" quer dizer que o fator de risco existe (uso de álcool, situação de rua), e verde ali leria como "está tudo bem". Verde e vermelho também já são o Baixo e o Muito alto da escala de risco. As três cores são tokens (`--resposta-sim`, `--resposta-nao`, `--resposta-ignorado`); trocar é mexer em três linhas.
- **"Ignorado" é explícito.** Nos campos opcionais, "Ignorado" é como o SINAN chama o vazio, e o painel ao lado avisa quantos estão assim, porque ficha incompleta eleva a estimativa.
- **Capacidade de TDO.** Na fila, a equipe escolhe a porcentagem que consegue acompanhar (30% por padrão, perto da cobertura de TDO no país). As linhas que cabem ficam em azul-claro e um selo marca onde fica o limite. O indicador diz quanto do abandono esperado esses pacientes concentram: como o modelo é calibrado, a soma das probabilidades estima o número de abandonos.
- **Filtros no endereço.** `/?faixa=Alto&municipio=350950` reabre a fila filtrada; dá para guardar ou mandar o link.
- **Indicadores conferem com a tabela** (critério do RF14) porque são calculados da mesma lista que a tabela mostra.
- **Texto sem acento vira acentuado só na tela.** As categorias do modelo foram gravadas sem acento no treino e precisam continuar assim para o modelo reconhecer. `rotulo()` em `formatar.ts` acentua na hora de mostrar.

### Identidade visual

Tudo que é cor, raio, sombra e fonte mora em `web/src/estilos/tokens.css`. Componentes e gráficos leem de lá, então trocar um valor troca no sistema inteiro.

- **Azul da marca**, do `#0B2A52` ao `#0E5289`. É da família do azul que a saúde pública usa no Brasil. Aparece na barra lateral, no painel do login, nos botões principais e no cartão do resultado, sempre em degradê: a cor "abre" de um canto para o outro, dentro do mesmo azul.
- **Azul-céu** (`#9BDCF7`), o acento: marca o que está ativo (item do menu, prioridade de TDO).
- **Faixas de risco**: verde, âmbar, laranja e vermelho. São reservadas para risco. Nenhum botão ou enfeite usa essas cores, para vermelho na tela sempre significar "Muito alto". A cor nunca aparece sozinha: o selo sempre traz o nome da faixa.

A marca são dois pulmões debaixo do arco do medidor de risco: os pulmões dizem "tuberculose", e o arco, com as quatro cores das faixas e um cursor parado no "Alto", diz "risco medido". É o mesmo medidor que a tela do caso mostra. Ela é um arquivo de imagem (`web/public/marca.svg` e `marca-clara.svg`), então trocar a logo é trocar o arquivo. Os pulmões dela, bem grandes e numa cor só (`marca-traco.svg`), enfeitam o painel do login.

A barra lateral fica encolhida num trilho de 76px, só com a marca e os ícones, e abre para 256px quando o mouse passa por cima ou quando o foco do teclado entra nela. Ela abre por cima do conteúdo: medido, o título da página fica no mesmo lugar (x = 124px) com a barra aberta ou fechada. No tablet e no celular não existe mouse, e ela fica sempre no trilho.

Fonte Figtree (empacotada no projeto, funciona sem internet), números com algarismos de largura fixa, cartões com cantos de 20px.

Contraste calculado sobre o branco: texto principal 17,3:1, secundário 7,2:1 e de apoio 5,5:1 (o mínimo para texto é 4,5:1). Um script percorreu todo texto visível do login, da fila, do cadastro, do caso e da página do modelo (mais de 850 textos) e nenhum ficou abaixo do mínimo, contando o texto claro sobre a ponta mais clara do degradê (pior ponto: 4,7:1).

#### Como o desenho chegou aqui

Houve três desenhos, e os dois que não ficaram estão guardados fora do repositório, em pastas ao lado dele:

| Data | Desenho | Onde está |
|---|---|---|
| 09/11 | Painel em blocos, paleta "Fôlego" (verde-petróleo e menta) | `visual-anterior-09-11`, roda na porta 5174 |
| 10/11 | "Lâmina": página branca sem cartões, cores da baciloscopia, régua de risco | `visual-lamina-10-11` |
| 11/11 | O de 09/11 com retoques, paleta "Corrente" (azul) | `web/`, o que está em uso |

Na comparação entre os dois primeiros, ficou o de 09/11: os blocos deixavam a tela mais fácil de ler, e o de 10/11 passava "uma impressão mais confusa". Os retoques de 11/11 vieram dessa conversa:

- o verde saiu ("meio nada a ver com a área da saúde") e entrou o azul, em degradê em vez de cor chapada;
- os anéis concêntricos do login saíram ("círculos com cara de IA") e entraram os pulmões da marca;
- a logo deixou de ser um ícone dentro de um quadradinho e virou uma imagem. A primeira tentativa, pulmões cortados em faixas, ficou estranha em tamanho pequeno e foi trocada no mesmo dia pela atual;
- a barra lateral passou a encolher;
- Sim, Não e Ignorado ganharam cores próprias;
- os quatro indicadores da fila ficaram iguais (um deles era escuro, sozinho, sem motivo), e o ícone de cada um perdeu o quadradinho cinza em volta.

---

## 4. Perguntas prováveis

**Por que FastAPI?** Já era a API do modelo. Valida a entrada com Pydantic (o 422 com o nome do campo vem de graça) e gera a documentação interativa em `/docs`.

**Por que SQLAlchemy e não SQL escrito à mão?** As tabelas viram classes Python e as consultas ficam legíveis (`select(Caso).where(Caso.faixa.in_(faixas))`). E o mesmo código roda em SQLite e PostgreSQL, o que permite testar sem o banco real.

**Por que o token fica no `localStorage`?** Para o login sobreviver a recarregar a página. O risco conhecido é um script malicioso na página conseguir ler o token; o sistema não carrega scripts de terceiros, e o token expira em 8 horas e morre no logout.

**Onde está a senha do banco?** Em `api/.env`, que fica fora do Git (está no `.gitignore`); o repositório só tem `api/.env.exemplo`. Quem precisa usar o Supabase do projeto recebe o arquivo por mensagem privada. Entre 12/11 e 28/11 ele chegou a ser versionado, para clonar e rodar sem configurar nada, e saiu depois. O histórico do Git guarda o que já entrou: por isso, depois de tirá-lo, a senha do banco deve ser trocada no Supabase.

**O que acontece se alguém chamar a API do Supabase direto?** Nada: as tabelas estão com RLS ligado e sem políticas.

**Os dados da demonstração são reais?** Não. `popular_demo.py` sorteia pacientes fictícios com proporções aproximadas das notificações, e nomes inventados de nomes e sobrenomes comuns; alguns "voltam" com uma segunda notificação, para o histórico aparecer. Só o risco é calculado pelo modelo de verdade. Como ninguém sabe os nomes sorteados, há também uma paciente fixa para demonstrar a busca (`api/demo_roteiro.json`): Rita de Cássia Moura, nascida em 20/04/1990, com três notificações. Ela é criada em qualquer banco onde falte.

**Se o sistema pede o nome, ele guarda o nome?** Não. O nome e a data de nascimento viram um código (HMAC) e são descartados; o banco só tem o código. Ver a seção de `paciente.py`.

**E se duas pessoas tiverem o mesmo nome?** A data de nascimento separa. Mesmo nome e mesma data de nascimento é raríssimo; se acontecer, o histórico mostraria os casos das duas, e a equipe confere pelo nº da notificação.

**E se digitarem o nome diferente da outra vez?** Acento, maiúscula e espaços não importam. Sobrenome faltando importa; por isso a tela pede o nome completo, como no documento.

**Por que não há tela de cadastro de usuário?** O sistema guarda dados de saúde (LGPD, RNF02); quem decide quem entra é a secretaria. O administrador usa `criar_usuario.py`.

**Como sei que funciona?** `python -m pytest testes` roda 17 testes que conferem os critérios de aceitação de RF09 a RF13, RNF01, RNF02 e RNF09.
