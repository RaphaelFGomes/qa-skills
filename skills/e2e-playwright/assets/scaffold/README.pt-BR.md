# Arquitetura de testes E2E — Playwright

English version: [README.md](README.md).

Uma arquitetura pronta para adaptar, para testes end-to-end de interface com Playwright Test e
TypeScript: como os arquivos se organizam, pelo que cada camada responde, as regras que todo teste
segue e como adotá-la num projeto.

Escrita para o **Playwright 1.66** e o **TypeScript 7.0**, em Node 22, 24 ou 26. Verificada em
18/12/2026: `tsc --noEmit` e `playwright test --list` passam tanto em pacotes CommonJS quanto em
pacotes `"type": "module"`.

> **Os arquivos de funcionalidade são exemplos.** O spec de cupons, o arquivo de dados dele,
> `CartPage`, `CouponForm`, `CouponsApi` e `CartsApi` mostram o formato numa loja imaginária. Todo
> endpoint, rota, campo e localizador marcado com `PLACEHOLDER` precisa ser trocado pelo real da sua
> aplicação (veja [O que substituir](#o-que-substituir)).

## Conteúdo

1. [Estrutura de pastas](#estrutura-de-pastas)
2. [Como um teste roda](#como-um-teste-roda)
3. [As camadas](#as-camadas)
4. [Decisões de design](#decisões-de-design)
5. [Regras que todo teste segue](#regras-que-todo-teste-segue)
6. [Como adotar num projeto](#como-adotar-num-projeto)
7. [Escrevendo testes](#escrevendo-testes)
8. [Rodando a suíte](#rodando-a-suíte)
9. [CI (opcional)](#ci-opcional)
10. [Versões e atualizações](#versões-e-atualizações)

## Estrutura de pastas

```
playwright.config.ts                    projetos, retries, reporters, trace, leitura do .env
tsconfig.json                           só para o type-check: o Playwright roda .ts sozinho
env.example                             copie para .env: as variáveis de que a suíte precisa
ci/e2e.yml                              workflow opcional do GitHub Actions
tests/e2e/
├── auth.setup.ts                       faz login uma vez por papel e salva o estado do navegador
├── checkout/01-coupons.spec.ts         spec de exemplo:     <área>/<NN>-<funcionalidade>.spec.ts
├── data/checkout/01-coupons.json       arquivo de dados:    data/<área>/<NN>-<funcionalidade>.json
└── support/
    ├── fixtures.ts                     mergeTests(fixtures de páginas, de dados): o que os specs importam
    ├── page-fixtures.ts                um fixture por page object
    ├── data-fixtures.ts                dados de teste criados pela API e apagados depois de cada teste
    ├── pages/cart-page.ts              page objects: localizadores e ações do usuário
    ├── components/coupon-form.ts       partes de uma página que aparecem em mais de um lugar
    ├── api/client.ts                   o contexto de requisições da API (token, URL base, erro em falhas)
    ├── api/coupons.ts, api/carts.ts    helpers de API, uma classe por domínio
    ├── auth.ts                         os papéis e onde o estado de cada um fica salvo
    ├── env.ts                          requireEnv(): falha na hora, dizendo qual variável falta
    └── unique.ts                       uniqueId(): IDs de seed únicos por worker e por execução
playwright/.auth/                       estado do navegador salvo, um arquivo por papel (fora do git)
```

## Como um teste roda

```
spec ──importa test, expect──► support/fixtures.ts (mergeTests)
 │                               ├── page-fixtures.ts ──► pages/, components/ ──► o navegador
 │                               └── data-fixtures.ts ──► api/ ──────────────────► a API da aplicação
 └── test.use({ seed: data.seed }) ◄── data/<área>/<NN>-<funcionalidade>.json
```

1. **Login uma vez só.** O projeto `setup` roda o `auth.setup.ts` antes de tudo. Ele faz login de
   cada papel pela API e salva a sessão em `playwright/.auth/<papel>.json`.
2. **Começar já logado.** O projeto `chromium` depende do `setup` e abre todo navegador com o estado
   salvo do papel padrão, então nenhum teste digita credenciais.
3. **Declarar os dados.** O spec passa o seed do seu arquivo de dados com
   `test.use({ seed: data.seed })` e, em cada teste, pede os fixtures de que precisa (`cart`,
   `coupons`, `cartPage`).
4. **Preparar pela API.** Antes do teste, cada fixture de dados apaga sobras, cria seus registros
   com IDs únicos do worker e os entrega ao teste.
5. **Usar a interface.** O teste age pelos page objects, cujas ações aparecem como passos nomeados
   no relatório e no trace, e faz as asserções no próprio spec.
6. **Limpar, sempre.** Depois do teste, mesmo quando ele falha, cada fixture de dados apaga o que
   criou.

## As camadas

| Camada | Arquivos | Responde por | Nunca |
|---|---|---|---|
| Configuração | `playwright.config.ts` | Projetos, retries, reporters, trace, leitura do `.env` | Dados de teste ou credenciais |
| Login | `auth.setup.ts`, `support/auth.ts` | Um login por papel, salvo como estado do navegador | Fazer login dentro dos testes |
| Specs | `<área>/<NN>-<funcionalidade>.spec.ts` | Comportamentos e suas asserções | Definir helpers, montar page objects ou clientes de API |
| Dados | `data/<área>/<NN>-<funcionalidade>.json` | Dados de negócio: valores comuns, seed, valores de cada teste | Lógica |
| Fixtures | `fixtures.ts`, `page-fixtures.ts`, `data-fixtures.ts` | Montar page objects; criar e apagar dados de teste | Asserções |
| Page objects | `pages/`, `components/` | Localizadores e ações no nível do usuário | Asserções |
| Helpers de API | `api/` | Preparar e limpar dados pela API | Clicar pela interface para preparar dados |
| Utilitários | `env.ts`, `unique.ts` | Variáveis de ambiente; IDs únicos | Regras de negócio |

## Decisões de design

- **Os specs pegam `test` e `expect` só de `support/fixtures`.** Eles nunca montam page objects nem
  clientes de API, então incluir um fixture nunca mexe num spec. Funções puras (cálculo de datas, um
  parser de CSV) ainda podem ser importadas direto.
- **Fixtures separados por assunto e combinados.** O `page-fixtures.ts` monta os page objects; o
  `data-fixtures.ts` cuida dos dados de teste. O `mergeTests` junta os dois no `fixtures.ts`. Quando
  um arquivo crescer, crie outro (por exemplo `admin-fixtures.ts`) e combine-o ali.
- **Os fixtures de dados cuidam do ciclo de vida inteiro dos dados.** Cada um apaga sobras de uma
  execução interrompida, cria seus registros, entrega ao teste e apaga tudo depois, mesmo quando o
  teste falha. Um teste só paga pelos fixtures que pede.
- **Cada teste tem seus próprios registros.** O `uniqueId()` acrescenta o índice do worker a cada ID
  do seed (`E2E_COUPONS_01_TEN` vira `E2E_COUPONS_01_TEN_W0`), e o `E2E_RUN_ID` acrescenta um sufixo
  de execução quando várias execuções compartilham um ambiente. Os testes rodam totalmente em
  paralelo, sem conflito.
- **O seed fica no arquivo de dados.** Ele é guardado completo, pronto para enviar. Os fixtures o
  enviam como está; só os IDs ganham o sufixo. `coupons.code('E2E_COUPONS_01_TEN')` devolve o ID
  criado para este teste, e um ID que não estava no seed volta igual (útil para casos de "cupom
  inexistente").
- **Dois tipos de acesso à API.** Dados que exigem permissão especial para criar (cupons) passam
  pelo `api/client.ts` com o `API_TOKEN`, um cliente por worker. Dados que pertencem ao usuário
  logado (o carrinho dele) passam pelo `page.request`, que compartilha os cookies de sessão do
  navegador.
- **Page objects guardam localizadores e ações, nunca asserções.** Os localizadores são atribuídos
  no construtor: desde o Playwright 1.65, um inicializador de campo não consegue ler `this.page`. Um
  componente (`CouponForm`) recebe o localizador da sua raiz e procura tudo dentro dela, então a
  mesma classe funciona onde quer que essa parte apareça.
- **Ações são passos nomeados.** Cada ação fica dentro de `test.step(…, { box: true, params })`,
  então o relatório e o trace mostram "Apply a coupon (code: …)" em vez de uma lista de cliques, e os
  erros apontam para a linha do spec.
- **A espera começa antes da ação.** Uma ação que dispara uma requisição inicia o `waitForResponse`
  antes do clique e devolve a resposta, para o spec poder fazer asserções sobre ela.
- **Helpers de API são rigorosos.** O contexto de requisições lança erro em qualquer resposta fora
  de 2xx (`failOnStatusCode: true`), as respostas são tipadas (`post<Coupon>`), os métodos levam o
  nome do verbo HTTP + entidade (`postCoupon`, `deleteCoupon`), e um 404 ao apagar conta como feito.
- **Falhas deixam evidência.** `trace: 'retain-on-failure-and-retries'` guarda um trace de cada
  tentativa que falhou. `failOnFlakyTests` reprova o CI quando um teste só passa na nova tentativa.
- **Animações desligadas.** `reducedMotion: 'reduce'` faz as aplicações que respeitam
  `prefers-reduced-motion` pularem suas animações, então os cliques nunca caem em elementos em
  movimento.
- **Nenhuma dependência extra.** O config lê o `.env` com o próprio `process.loadEnvFile` do Node, e
  o `requireEnv()` falha no primeiro uso dizendo qual variável falta.
- **Imports de JSON levam `with { type: 'json' }`.** É obrigatório em pacotes `"type": "module"` e
  não atrapalha em CommonJS.

## Regras que todo teste segue

- **Os dados de teste ficam no arquivo de dados**, nunca como valores soltos no spec.
- **O estado é preparado pela API**, nunca clicando por outras telas.
- **Todo teste é independente**: passa sozinho e em qualquer ordem, e limpa o que criou.
- **Nada de espera fixa** (`waitForTimeout`). Use asserções web-first, que tentam de novo sozinhas,
  ou espere uma resposta específica.
- **Localizadores, nesta ordem**: o test id da aplicação (`getByTestId`), o papel (`getByRole`), o
  rótulo (`getByLabel`), o texto (`getByText`). Nada de cadeias de CSS nem XPath. Só localizadores
  vistos na aplicação.
- **Um comportamento por teste**, com um título que diz qual: `<N> - <comportamento>`, numerado para
  bater com `scenarios.itN`. Casos que só mudam os dados viram um único teste orientado a dados.
- **Asserções sobre resultados**: textos, valores, totais, linhas. `toBeVisible()` sozinho só prova
  que algo apareceu.
- **Simular a rede só de propósito**, para forçar um estado difícil de alcançar (um 500, uma lista
  vazia), num grupo de testes separado.
- **Não deixar nada para trás**: nada de `.only`, `.skip` ou `test.fixme`, testes comentados, logs
  de depuração ou segredos.

## Como adotar num projeto

1. **Copie a infraestrutura**: `playwright.config.ts`, `tsconfig.json`, `env.example` (como
   `.env.example`), `tests/e2e/auth.setup.ts` e, de `tests/e2e/support/`: `fixtures.ts`,
   `page-fixtures.ts`, `data-fixtures.ts`, `auth.ts`, `env.ts`, `unique.ts`, `api/client.ts`.
   O `page-fixtures.ts` e o `data-fixtures.ts` vêm com os fixtures de exemplo (`cartPage`; `seed`,
   `cart`, `coupons`, `couponsApi`): mantenha a estrutura deles e troque esses fixtures pelos seus.
2. **Escreva seus próprios arquivos de funcionalidade** seguindo os de exemplo: um spec, o arquivo de
   dados dele, e os page objects, componentes e helpers de API de que sua funcionalidade precisa. Não
   copie os exemplos de cupons como estão.
3. **Troque todo `PLACEHOLDER`** (veja a tabela abaixo).
4. **Instale**, com as versões fixadas:

   ```bash
   npm install --save-dev --save-exact @playwright/test@1.66.0 @types/node@26.6.12 typescript@7.0.2
   npx playwright install --with-deps chromium
   ```

5. **Ignore** no `.gitignore`: `.env`, `playwright/.auth/`, `test-results/`, `playwright-report/`,
   `blob-report/`, `.playwright-cli/`.
6. **Crie o `.env`** a partir do `.env.example` e preencha. Ele fica só na sua máquina.
7. **Inclua um script** no `package.json`: `"test:e2e": "playwright test"`.

### O que substituir

| Arquivo | O que trocar |
|---|---|
| `playwright.config.ts` | `testIdAttribute`: o atributo que os elementos da sua aplicação usam |
| `tests/e2e/support/auth.ts` | `roles`: os papéis da sua aplicação |
| `tests/e2e/auth.setup.ts` | O endpoint e o corpo do login. Sem login por API, faça o login pela interface e salve `page.context().storageState(…)` |
| `tests/e2e/support/api/client.ts` | O esquema de autenticação (`Authorization: Bearer …`) |
| `tests/e2e/support/api/*.ts` | Endpoints e campos (as classes de cupom e carrinho são exemplos) |
| `tests/e2e/support/pages/*.ts`, `components/*.ts` | Rotas, localizadores e o filtro de resposta (exemplos) |
| `env.example` | Nomes das variáveis e URLs |
| `ci/e2e.yml` | A branch principal e o grupo de `concurrency` |

### Variáveis de ambiente

| Variável | O que é | Quem usa |
|---|---|---|
| `BASE_URL` | A aplicação web testada | Todos os testes |
| `API_URL` | A API, com barra no final (os caminhos das requisições não começam com barra) | Fixtures de dados |
| `API_TOKEN` | Um token que pode criar e apagar dados de teste | Fixtures de dados |
| `E2E_<PAPEL>_EMAIL`, `E2E_<PAPEL>_PASSWORD` | Uma conta por papel (por exemplo `E2E_SHOPPER_EMAIL`) | `auth.setup.ts` |
| `E2E_RUN_ID` | Opcional: um sufixo para os IDs do seed quando várias execuções compartilham um ambiente | `unique.ts` |

## Escrevendo testes

### Um spec novo

1. Crie o arquivo de dados `data/<área>/<NN>-<funcionalidade>.json`:

   ```json
   {
     "data": {
       "scope": { "originalTotal": "$100.00" },
       "seed": {
         "cart": { "items": [{ "sku": "E2E_COUPONS_01_MUG", "quantity": 4 }] },
         "coupons": [{ "code": "E2E_COUPONS_01_TEN", "type": "percent", "value": 10, "active": true }]
       },
       "scenarios": {
         "it1": { "coupon": "E2E_COUPONS_01_TEN", "expectedTotal": "$90.00" },
         "it2": [{ "case": "an unknown coupon", "coupon": "E2E_COUPONS_01_NOPE", "expectedError": "This coupon does not exist" }]
       }
     }
   }
   ```

   `scope` guarda valores comuns, `seed` os payloads completos a criar, e `scenarios.itN` os valores
   do teste `N`. Uma lista transforma o teste `N` num teste orientado a dados: um teste por linha.

2. Crie o spec `<área>/<NN>-<funcionalidade>.spec.ts`:

   ```ts
   import fixture from '../data/checkout/01-coupons.json' with { type: 'json' };
   import { test, expect } from '../support/fixtures';

   const { data } = fixture;

   test.use({ seed: data.seed });

   test.describe('Checkout - Coupons', () => {
     test.beforeEach(async ({ cart, cartPage }) => {
       await cartPage.goto(cart.id);
     });

     test('1 - applies a valid coupon and shows the discounted total', async ({ coupons, cartPage }) => {
       const it = data.scenarios.it1;
       const answer = await cartPage.couponForm.apply(coupons.code(it.coupon));
       expect(answer.ok()).toBe(true);
       await expect(cartPage.total).toHaveText(it.expectedTotal);
     });

     for (const row of data.scenarios.it2) {
       test(`2 - rejects ${row.case} and keeps the original total`, async ({ coupons, cartPage }) => {
         await cartPage.couponForm.apply(coupons.code(row.coupon));
         await expect(cartPage.couponForm.error).toHaveText(row.expectedError);
         await expect(cartPage.total).toHaveText(data.scope.originalTotal);
       });
     }
   });
   ```

### Um page object ou componente novo

1. Crie a classe em `pages/` (uma página inteira) ou `components/` (uma parte usada em vários
   lugares).
2. Atribua todos os localizadores no construtor. Use `describe('…')` quando o propósito de um
   localizador não for óbvio só de olhar para ele.
3. Coloque cada ação dentro de `test.step('…', async () => { … }, { box: true, params: { … } })`.
   Uma ação que dispara uma requisição inicia o `page.waitForResponse(…)` antes do clique e o
   devolve.
4. Registre a classe no `page-fixtures.ts`:
   `myPage: async ({ page }, use) => { await use(new MyPage(page)); }`.

### Dados de teste novos

1. Inclua o tipo do payload em `Seed`, no `data-fixtures.ts`, e uma classe de API em `api/` com
   métodos `post…` e `delete…` (um 404 ao apagar conta como feito).
2. Crie um fixture que apaga sobras, cria os registros com `uniqueId()`, chama `use(…)` e depois os
   apaga, como o `coupons`.
3. Use escopo de worker (`{ scope: 'worker' }`) só para o que é caro e compartilhado, como um
   cliente de API. Registros que um teste altera ficam sempre com escopo de teste.

### Outro papel

1. Inclua o papel em `roles`, no `support/auth.ts`, e defina `E2E_<PAPEL>_EMAIL` e
   `E2E_<PAPEL>_PASSWORD`. O projeto `setup` faz o login dele na próxima execução.
2. Num spec desse papel: `test.use({ storageState: storageStatePath('admin') })`.
3. Dois papéis no mesmo teste (um cliente faz o pedido, um admin estorna):
   `await context.setStorageState(storageStatePath('admin'))` troca o usuário sem abrir outro
   contexto.

## Rodando a suíte

```bash
npx playwright test                          # tudo; o projeto setup roda primeiro
npx playwright test tests/e2e/checkout       # uma pasta ou um arquivo
npx playwright test --project=setup          # refaz o login (atualiza o estado salvo)
npx playwright test --list                   # carrega todos os testes sem rodar
npx tsc --noEmit                             # type-check
npx playwright test --shuffle                # ordem aleatória: prova que os testes são independentes
npx playwright test --repeat-each=3          # repete cada teste: encontra condições de corrida
npx playwright show-report                   # o último relatório HTML
npx playwright show-trace test-results/<teste>/trace.zip   # o trace de uma falha, no visualizador
npx playwright trace open test-results/<teste>/trace.zip   # o mesmo trace, no terminal
```

No terminal, depois do `trace open`: `trace summary` aponta a primeira ação que falhou,
`trace errors` mostra cada erro com a pilha, e `trace close` limpa tudo.

## CI (opcional)

O `ci/e2e.yml` roda a suíte no GitHub Actions. Copie para `.github/workflows/e2e.yml` e configure:

- **variáveis do repositório**: `BASE_URL`, `API_URL`;
- **segredos do repositório**: `API_TOKEN`, `E2E_SHOPPER_EMAIL`, `E2E_SHOPPER_PASSWORD` (um par por
  papel).

O que ele faz:

- divide a suíte em **shards** (dois para começar; acrescente mais conforme a suíte crescer), cada
  um com seu próprio `E2E_RUN_ID`, porque os shards rodam ao mesmo tempo;
- grava cada shard com os reporters `blob` e `failures`, e depois um job `report` junta tudo em
  **um único relatório HTML**, publicado como o artefato `playwright-report`;
- usa um **grupo de `concurrency`**, para que execuções contra o mesmo ambiente esperem umas pelas
  outras em vez de disputar os mesmos dados;
- faz o type-check antes de rodar.

## Versões e atualizações

- **Versões exatas.** Versões fixadas fazem toda máquina e todo CI rodar o mesmo Playwright e os
  mesmos navegadores. Para atualizar, leia as notas da versão, suba as versões e rode
  `npx tsc --noEmit` e `npx playwright test --list` antes da suíte.
- **Playwright 1.65 em diante**: os localizadores dos page objects precisam ser atribuídos no
  construtor, como aqui. Inicializadores de campo que leem `this.page` falham.
- **Sem linter, de propósito.** O typescript-eslint 8.x só suporta TypeScript abaixo da 6.1, e esta
  arquitetura usa TypeScript 7, então o type-check é a barreira. Se o seu projeto já usa ESLint com
  TypeScript 6, mantenha essa configuração.
- **Outros navegadores.** Inclua projetos `firefox` e `webkit` com `default: false` (Playwright
  1.64+): as execuções locais ficam no Chromium, e o CI roda todos com `--project="*"` depois de
  instalá-los.
- **Aplicação local.** Quando a aplicação fica no mesmo repositório, inclua um `webServer` com o
  comando que a inicia. No Playwright 1.66+, coloque-o no projeto que precisa da aplicação local.
