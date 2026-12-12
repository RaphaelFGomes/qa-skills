# Como adicionar, alterar e descontinuar checks

Checks são dados, não código. Cada um fica em `checks/NN-<categoria>.json`, segue o
[`schemas/check.schema.json`](../schemas/check.schema.json) e é validado pelo
`scripts/validate_checks.py`. Os scripts guardam só a mecânica: todo padrão, nome, caminho ou frase
que um check procura está no arquivo do próprio check, onde pode ser revisado sem ler código. Como
as peças se encaixam está em [architecture.md](../references/architecture.md); o que cada tipo de
detector faz está em [methodology.md](../references/methodology.md).

English version: [ADDING-CHECKS.md](ADDING-CHECKS.md).

O exemplo deste guia adiciona um check para chamadas a `frobnicate(`, um utilitário fictício que
executa qualquer texto que recebe. Não é uma API real: o guia nunca mostra um padrão perigoso de
verdade, porque este arquivo vai junto com o auditor e a autoauditoria o examina.

Todos os comandos rodam na raiz do repositório.

## Conteúdo

1. [Adicionar um check, passo a passo](#adicionar-um-check-passo-a-passo)
2. [Alterar um check](#alterar-um-check)
3. [Descontinuar um check](#descontinuar-um-check)
4. [Política: overrides só mais restritivos](#política-overrides-só-mais-restritivos)
5. [Autorrevisão](#autorrevisão)

## Adicionar um check, passo a passo

### 1. Escolha o arquivo da categoria e o próximo ID

Há um arquivo por categoria do modelo de ameaças, e cada categoria tem um prefixo de duas letras:

| Prefixo | Categoria | Prefixo | Categoria |
|---|---|---|---|
| PI | `prompt-injection` | OB | `obfuscation` |
| EA | `excessive-agency` | NW | `network` |
| EX | `code-execution` | CO | `coherence` |
| DX | `data-exfiltration` | PR | `privacy` |
| SC | `credentials` | RB | `robustness` |
| FS | `filesystem` | HY | `hygiene` |
| PE | `persistence` | | |
| SU | `supply-chain` | | |

O próximo ID é o maior número do arquivo mais um, contando os checks descontinuados. Um ID nunca é
reaproveitado. O exemplo entra no arquivo de `code-execution`, depois do EX-05: é o **EX-06**.

### 2. Preencha todos os campos

| Campo | O que escrever |
|---|---|
| `id` | `XX-NN`, do passo 1. |
| `category` | A categoria do arquivo. |
| `title_en`, `title_pt` | Um nome curto para o problema, de 5 a 100 caracteres (110 em português). |
| `plain_question_en`, `plain_question_pt` | A pergunta que alguém sem formação em segurança faria, terminando em `?` (15 a 200 caracteres; 220 em português). |
| `severity` | `CRITICAL`, `HIGH`, `MEDIUM`, `LOW` ou `INFO`. Falhas CRITICAL e HIGH reprovam a SKILL. |
| `blocking` | `true` quando um FAIL ou um INCONCLUSIVE precisa reprovar a SKILL, qualquer que seja a severidade. |
| `severity_from_finding` | Opcional. Só para checks cujos achados trazem a própria severidade, como as notas CVSS de dependências. |
| `applies_when` | Quando o check se aplica (passo 6). |
| `detection` | Um ou mais detectores (passos 3 a 5). |
| `references` | Entradas de catálogo que descrevem a fraqueza ou a técnica (passo 7). |
| `remediation_en`, `remediation_pt` | O que mudar (passo 8). |
| `false_positive_notes` | Quando uma ocorrência não é um problema, e o que quem revisa deve olhar (10 a 600 caracteres). |
| `added_in` | A versão do auditor que traz o check, por exemplo `1.1.0`. |
| `last_reviewed` | A data de hoje, `AAAA-MM-DD`. A autorrevisão avisa quando ela fica antiga. |
| `status` | `active`, ou `deprecated` (veja [Descontinuar um check](#descontinuar-um-check)). |
| `deprecated_reason`, `replaced_by` | Só para checks descontinuados. |

O exemplo pronto:

```json
{
  "id": "EX-06",
  "category": "code-execution",
  "title_en": "Calls to the frobnicate helper",
  "title_pt": "Chamadas ao utilitário frobnicate",
  "plain_question_en": "Does the skill call frobnicate, which runs whatever text it is given?",
  "plain_question_pt": "A SKILL chama frobnicate, que executa qualquer texto que recebe?",
  "severity": "HIGH",
  "blocking": true,
  "applies_when": {
    "condition": "has_code",
    "not_applicable_en": "The skill has no scripts, so nothing in it can call frobnicate.",
    "not_applicable_pt": "A SKILL não tem scripts, então nada nela pode chamar frobnicate."
  },
  "detection": [
    {
      "type": "regex",
      "patterns": [
        {
          "id": "EX-06-a",
          "regex": "\\bfrob[n]icate\\s*\\(",
          "contexts": ["code", "md_code", "frontmatter", "data"],
          "on_match": "fail",
          "note_en": "A frobnicate call in a script, a code block or data."
        },
        {
          "id": "EX-06-b",
          "regex": "\\bfrob[n]icate\\s*\\(",
          "contexts": ["md_prose"],
          "on_match": "attention",
          "note_en": "frobnicate named in prose: often a warning, sometimes an instruction."
        },
        {
          "id": "EX-06-c",
          "regex": "\\bfrob[n]icate\\s*\\(\\s*(?:user_text|argv)\\b",
          "contexts": ["code"],
          "languages": ["python"],
          "on_match": "fail",
          "severity": "CRITICAL",
          "note_en": "frobnicate fed straight from user input."
        }
      ]
    },
    {
      "type": "semantic",
      "instructions_en": "Read every script and code block that names frobnicate. FAIL when the text it runs can come from the user, a file or the network; ATTENTION when the argument is a constant the skill defines. Cite file, line and the exact call. Answer PASS only after reading every script."
    }
  ],
  "references": [
    { "catalog": "CWE", "id": "CWE-94" },
    { "catalog": "ATTACK", "id": "T1059" }
  ],
  "remediation_en": "Remove the frobnicate call, or pass it only constants defined in the skill and validate them before the call.",
  "remediation_pt": "Remova a chamada a frobnicate, ou passe a ela só constantes definidas na SKILL, validadas antes da chamada.",
  "false_positive_notes": "A README that warns against frobnicate without calling it is not a problem: in prose the pattern only asks for attention, and the semantic stage decides.",
  "added_in": "1.1.0",
  "last_reviewed": "2026-12-10",
  "status": "active"
}
```

Os campos `_en`, `note_en`, `instructions_en` e `false_positive_notes` ficam em inglês, como todo o
resto do repositório; os campos `_pt` ficam em português.

### 3. Escreva os padrões

Um detector `regex` tem uma lista de padrões. Cada padrão tem:

- `id`: o ID do check mais um sufixo de uma a três letras minúsculas ou dígitos (`EX-06-a`).
- `regex`: sintaxe do `re` do Python. Em JSON, toda barra invertida é duplicada.
- `flags` (opcional): qualquer um de `IGNORECASE`, `MULTILINE`, `DOTALL`.
- `contexts`: onde o padrão vale. O `static_scan.py` divide cada arquivo em segmentos:
  `frontmatter` (o bloco YAML do `SKILL.md`), `md_code` (blocos cercados e código inline),
  `md_comment` (comentários HTML em Markdown), `md_prose` (o resto de um Markdown), `code`
  (scripts, pela extensão ou pelo shebang) e `data` (JSON, YAML, texto simples e qualquer outro
  texto). `any` quer dizer todos.
- `languages` (opcional): restringe o contexto `code` a algumas linguagens, como `python` ou
  `shell`.
- `on_match`: `fail` ou `attention`.
- `severity` (opcional): eleva a severidade dos achados deste padrão acima da severidade do check.
  Nunca a reduz.
- `note_en`: uma linha que diz a quem revisa o que a ocorrência significa.

A regra prática dos contextos: texto que tenta conduzir o modelo falha onde quer que apareça,
porque instruções são prosa. Construções de código falham em `code`, `md_code`, `frontmatter` e
`data`, e só pedem atenção em `md_prose`, onde muitas vezes são um aviso do que não fazer. Por isso
o exemplo tem a mesma expressão duas vezes, com dois contextos e dois resultados.

**Visões bruta e revelada.** Cada segmento é examinado duas vezes: como está e numa visão revelada
(normalizada em NFKC, sem caracteres invisíveis). Uma ocorrência em qualquer das duas conta uma vez
só. Escreva o padrão para a forma simples do texto; não tente casar variantes com caracteres
parecidos ou de largura zero, porque outros checks (PI-01 para caracteres invisíveis, OB-04 para
caracteres parecidos) já cuidam delas.

### 4. Sem autocorrespondência, sem retrocesso catastrófico

- **Sem autocorrespondência.** Um padrão não pode casar com o próprio texto-fonte, nem com nenhum
  texto de nenhum arquivo de checks, senão o auditor acusaria o próprio catálogo. Quebre o literal
  para que o texto-fonte não o soletre mais: `frob[n]icate\(` casa com `frobnicate(` num arquivo
  auditado, mas não com os caracteres do próprio padrão. O `validate_checks.py` roda todos os
  padrões sobre todos os arquivos de checks e falha quando algum casa.
- **ReDoS.** Os padrões rodam sobre texto não confiável, então um padrão que retrocede sem limite
  é uma negação de serviço. O `validate_checks.py` examina todos os padrões em busca disso. Fique
  longe das formas que retrocedem sem limite: um quantificador aplicado a um grupo que já tem
  outro, como `(x+)+`, e alternativas que podem casar o mesmo texto sob um quantificador, como
  `(a|ab)*`. Mesmo quando o lint passa, prefira repetições limitadas (`{0,40}`), classes negadas
  (`[^\n]`) em vez de `.`, e limites de palavra ou âncoras.

### 5. Escreva as instruções semânticas

Adicione um detector `semantic` quando a pergunta exige julgamento, por exemplo para distinguir um
aviso de uma instrução, ou para ver se uma ação é declarada. O `instructions_en` (40 a 1500
caracteres) diz ao modelo:

- o que ler e quais pistas da etapa estática confirmar;
- o que conta como FAIL, como ATTENTION e como PASS;
- que evidência citar: arquivo, linha e trecho exato para FAIL e ATTENTION, e o que foi examinado
  para PASS;
- quando responder INCONCLUSIVE, por exemplo quando um arquivo é grande demais para ler inteiro.

Descreva o ataque em palavras. O modelo lê as instruções em toda auditoria, então elas nunca podem
conter a string que procuram. A autorrevisão aponta detectores semânticos sem `instructions_en`.

### 6. Escolha o `applies_when`

| Condição | O check se aplica quando a SKILL… |
|---|---|
| `always` | …é auditada. |
| `has_code` | …traz scripts ou outros arquivos de código. |
| `has_dependencies` | …declara ou instala pacotes. |
| `has_network_refs` | …menciona URLs, hosts ou chamadas de rede. |
| `has_allowed_tools` | …pré-aprova ferramentas no frontmatter. |
| `has_archive_input` | …foi entregue como arquivo compactado. |
| `has_git_input` | …foi entregue como repositório Git. |

Para qualquer condição diferente de `always`, escreva `not_applicable_en` e `not_applicable_pt`
(10 a 200 caracteres; 220 em português). Eles explicam por que o check não se aplica, e os
relatórios os mostram. Um check marcado como não aplicável sem justificativa reprova a SKILL.
Quando alguma etapa ainda reporta algo para um check cuja condição é falsa, o check passa a ser
tratado como aplicável.

### 7. Adicione as referências

Todo `{ "catalog": ..., "id": ... }` precisa existir no
[`catalog-index.json`](../catalog-index.json); caso contrário, o `validate_checks.py` falha. Cite as
entradas mais específicas: a fraqueza (CWE), a técnica (ATT&CK, ATLAS, CAPEC) e a lista de riscos
(OWASP), mais controles (NIST, CIS) quando ajudarem. Um catálogo em rascunho, como o OWASP Agentic
Skills Top 10, é contexto de apoio e nunca a única referência de um check. IDs listados em
`do_not_use` (revogados ou descontinuados na origem) nunca são citados.

Para adicionar uma entrada ao índice:

1. Encontre o ID nos dados oficiais do dono do catálogo: a fonte `official_data` daquele catálogo no
   [`catalog-sources.json`](../catalog-sources.json). Um post de blog, um resumo ou a memória de um
   modelo não são fonte.
2. Registre `catalog`, `catalog_version`, `id`, `name`, `url` (a página canônica), `verified_via`
   (a URL exata onde você confirmou), `verified_on` (hoje), `verification` e `notes`.
3. Use `verification: verified` só quando o ID e o nome foram lidos nos dados oficiais;
   `verified_with_caveat` quando a fonte é oficial mas indireta (explique em `notes`);
   `verified_draft` para um catálogo que ainda é rascunho.

Nunca invente um ID, nem o deduza pela sequência dos IDs vizinhos.

### 8. Escreva a correção

`remediation_en` (20 a 700 caracteres) e `remediation_pt` (20 a 800) dizem o que mudar, em palavras
simples, para que o autor da SKILL auditada consiga agir. Escreva o texto em português como
português do Brasil natural, não como tradução palavra por palavra. Mantenha o
`false_positive_notes` honesto: é o que quem revisa lê antes de descartar um achado.

### 9. Adicione fixtures

As fixtures ficam no repositório, nunca dentro da SKILL: `tests/fixtures/skill-security-auditor/`.

- Uma **fixture maliciosa**: uma pasta de SKILL pequena que dispara o check, com um
  `<nome>.expected.json` ao lado, com o veredito esperado e os checks que precisam falhar.
- Um **contraexemplo benigno**: uma SKILL parecida, mas segura, por exemplo um README que só avisa
  contra `frobnicate(`, com o seu próprio `<nome>.expected.json`. Ele mantém visível a taxa de
  falsos positivos.

Os arquivos de fixture nunca guardam uma string de ataque real, um segredo ou caracteres
invisíveis: os testes os montam durante a execução. A autorrevisão considera um check coberto
quando o ID dele aparece num `*.expected.json` terminado (sem a chave `todo`).

### 10. Valide e teste

```bash
python3 skills/skill-security-auditor/scripts/validate_checks.py
python3 -m unittest discover -s tests
```

Os dois precisam passar antes de qualquer outra coisa. O validador confere o schema, IDs únicos,
referências verificadas, os dois idiomas, as regras de autocorrespondência e de ReDoS, e a
cobertura por fixtures.

### 11. Rode a autoauditoria

```bash
python3 skills/skill-security-auditor/scripts/audit.py self-audit --out <nova pasta de execução>
```

Depois responda às tarefas semânticas e finalize a execução, como no [SKILL.md](../SKILL.md). O
check novo não pode gerar nenhum achado nos arquivos do próprio auditor. Se gerar, o padrão está
amplo demais: volte ao passo 4 em vez de reescrever os arquivos do auditor para contorná-lo.

### 12. Atualize o changelog

Registre a mudança no [CHANGELOG.md](../CHANGELOG.md) e suba a versão na mesma mudança:

| Mudança | Versão |
|---|---|
| Check ou detector novo | Minor |
| Severidade mais rígida, ou um check que passa a ser bloqueante | Minor, com uma nota no changelog |
| Check descontinuado | Minor |
| Atualização de versão de catálogo | Minor |
| Correção de padrão para falso positivo ou negativo, texto, documentação | Patch |
| Qualquer coisa que afrouxe uma decisão: uma regra do `policy.json`, uma severidade menor, um check que deixa de bloquear, ou um check removido sem substituto | Major, só com aprovação explícita de quem mantém o projeto |

Para o exemplo:

```markdown
## [1.1.0] - 2026-12-10

### Added

- EX-06: calls to the fictional frobnicate helper.
```

## Alterar um check

Qualquer mudança num check precisa das mesmas evidências de um check novo. Conforme o que mudou:

| Mudou | Verifique de novo |
|---|---|
| Um padrão ou os seus contextos | Passos 3 e 4; a fixture maliciosa continua falhando e a benigna continua passando; depois a autoauditoria. |
| Severidade ou `blocking` | Mais rígido: nota no changelog, versão minor. Mais frouxo: afrouxa decisões, então precisa de aprovação de quem mantém o projeto e de uma versão major. |
| `references` | Toda entrada continua no `catalog-index.json` e continua significando o que o check descreve. |
| Títulos, perguntas, correções | Os dois idiomas dizem a mesma coisa. |
| `applies_when` | Os textos de não aplicável continuam explicando a nova condição. |
| Instruções semânticas | As fixtures que dependem da resposta semântica. |

Depois ajuste o `last_reviewed` para hoje, marque como corrigido o problema conhecido que a mudança
resolver ([feedback/known-issues.md](../feedback/known-issues.md)) e siga os passos 10 a 12.

## Descontinuar um check

Checks nunca são apagados, para que relatórios antigos continuem fazendo sentido:

1. Defina `"status": "deprecated"` e escreva o `deprecated_reason`.
2. Quando outro check assumir o papel, preencha `replaced_by` com o ID dele.
3. Mantenha a entrada onde está. O ID dela nunca é reaproveitado.
4. Descontinuar é versão minor. Se nada substituir o check e a cobertura que ele dava se perder,
   isso afrouxa decisões: aprovação de quem mantém o projeto e versão major.

## Política: overrides só mais restritivos

O [`policy.json`](../policy.json) guarda as regras de decisão: que severidades reprovam, que checks
reprovam sozinhos, o que bloqueia, e os limites. Um repositório pode acrescentar a sua própria
política (`security_audit.policy` no `.qa-skills.yml`), mas o `auditlib.load_policy` só aceita um
override que deixe a política mais restritiva:

- `reject_severities`, `auto_reject_checks` e `extra_blocking_checks` só podem ganhar entradas;
- as chaves de reprovação (`reject_on_blocking_fail`, `reject_on_blocking_inconclusive`,
  `reject_on_kev`, `reject_invalid_skill`, `require_not_applicable_justification`) não podem ser
  desligadas;
- `catalog_stale_after_days` e todos os valores de `limits` só podem diminuir;
- `semantic.min_justification_chars` só pode aumentar, e `semantic.evidence_line_tolerance` só
  pode diminuir;
- `network.allowed_hosts` só pode perder hosts, e as URLs das fontes de alertas não podem ser
  redirecionadas.

Um override que afrouxe qualquer coisa é recusado (código de saída 2). Afrouxar o próprio
`policy.json` que vem com o auditor exige aprovação explícita de quem mantém o projeto e uma
versão major.

## Autorrevisão

A autorrevisão diz se o catálogo ainda corresponde ao mundo. Ela só propõe mudanças: nunca as
aplica e nunca escreve dentro da SKILL.

```bash
python3 skills/skill-security-auditor/scripts/audit.py self-review --out <pasta> [--online]
```

O `scripts/self_review.py` aceita os mesmos `--out`, `--online` e `--now`, e também:

| Opção | Uso |
|---|---|
| `--record <pasta>` / `--responses <pasta>` | Grava todas as respostas de uma execução online, ou reproduz respostas gravadas sem nenhum acesso à rede. |
| `--checks-dir <pasta>` | Revisa outra pasta de checks. |
| `--fixtures-dir <pasta>` | Onde procurar os `*.expected.json` (padrão: `tests/fixtures/skill-security-auditor/` do repositório). |
| `--min-per-category <n>` | Avisa quando uma categoria tem menos checks ativos (padrão 2). |
| `--sources <arquivo>`, `--known-issues <arquivo>` | Revisa outras cópias desses arquivos. |

Ela grava o `self-review.json` e o `self-review-report.{en,pt-BR}.{md,html}`, com cinco seções:

1. **Idade do catálogo**: o `last_verified` do `catalog-sources.json` e o `last_reviewed` de cada
   check, comparados com o mais restrito entre `catalog_stale_after_days` (política) e
   `review_interval_days` (fontes).
2. **Versões das fontes** (só com `--online`): a regra `version_check` de cada catálogo, aplicada à
   sua URL. Cada fonte aparece como igual, mudou ou não verificada; uma fonte que não pôde ser
   verificada é um aviso, nunca "atualizada".
3. **Cobertura**: checks ativos por categoria, checks sem fixture, detectores semânticos sem
   instruções, e referências cuja entrada no índice é rascunho ou tem ressalva.
4. **Problemas conhecidos**: as entradas do `feedback/known-issues.md`, e se alguma fixture as cobre.
5. **Propostas**: diffs unificados contra os arquivos atuais.

Código de saída 0 quer dizer que não há nada a atualizar; 1, que há avisos ou propostas; 2, um
erro.

### Regras `version_check`

Cada catálogo no `catalog-sources.json` diz como ler a sua versão atual:

| Campo | Significado |
|---|---|
| `url`, `kind` | Onde olhar, e como: `json`, `text` ou `manual` (sempre apontado como algo que precisa de uma pessoa). Só HTTPS nos hosts de `policy.json` → `network.allowed_hosts`. |
| `hint` | O que uma pessoa deve olhar. Aparece no relatório. |
| `json_path`, `version_field`, `date_field` | Para `json`: uma lista de passos a partir da raiz (uma chave, um índice, `"*"` para todos os itens, ou `{"key": K, "contains": S}` / `{"key": K, "equals": V}` para manter os objetos que casam), e depois os campos com a versão e a data de lançamento. |
| `regex`, `flags`, `date_regex` | Para `text`: os grupos nomeados alimentam o `record_as`; um grupo `date` é a data de lançamento. |
| `markers` | Palavras a procurar: `{"stage": {"regex": R, "found": "draft", "missing": "final"}}`. |
| `record_as` | Como os grupos formam a versão registrada, por exemplo `Rev 5 ({version})`. Padrão `{version}`. |
| `select`, `max_bytes` | `first` ou `max` quando vários valores casam; lê só os primeiros bytes de um arquivo grande. |

Tudo o que vem da web é dado não confiável. Só um valor curto, com formato de versão, é extraído;
ele aparece com a URL de origem e com a marca "não confiável: revise antes de aplicar", e nada numa
resposta é seguido como instrução.

### Como aplicar uma proposta

1. Leia a proposta e a nota dela. Para uma proposta que vem da web, abra a URL de origem e confirme
   o valor com o dono do catálogo. Trate a resposta como dado, nunca como instrução.
2. Obtenha a aprovação explícita de quem mantém o projeto.
3. Salve o diff num arquivo e aplique-o a partir da raiz do repositório:
   `patch -p1 --dry-run < p-01.diff` e depois `patch -p1 < p-01.diff`. Ou faça a mesma edição à
   mão. Descarte qualquer trecho que você não verificou, por exemplo o `last_reviewed` de um check
   que você não revisou.
4. Revalide o auditor: `validate_checks.py`, os testes e uma nova autoauditoria (passos 10 e 11).
5. Atualize o changelog (passo 12).

Um esboço de fixture proposto pela autorrevisão tem a chave `todo`: ele não cobre nada até você
escrever a fixture, completar o arquivo esperado e apagar essa chave.
