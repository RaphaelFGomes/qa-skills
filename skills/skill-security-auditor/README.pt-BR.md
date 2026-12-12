# skill-security-auditor

Um auditor de segurança para Agent Skills que, na dúvida, reprova. Você entrega uma ou mais SKILLs,
e ele decide para cada uma, com um veredito binário, se está **APROVADA** ou **REPROVADA** para uso.
Depois gera um relatório em português e em inglês que qualquer pessoa consegue ler.

```
/qa:skill-security-auditor ./downloads/pdf-helper
/qa:skill-security-auditor https://github.com/example-org/example-skills --git-ref 3f2c1a9
/qa:skill-security-auditor ./vendor/skills/        (todas as SKILLs da pasta)
```

(Instalou copiando a pasta em vez de usar o plugin? O comando é `/skill-security-auditor`.)

English version: [README.md](README.md).

## O que é, e o que não é

**É** um analisador estático. Ele lê todos os arquivos de uma SKILL, nunca executa nenhum deles e
verifica 66 riscos em 14 categorias com base em catálogos públicos de fraquezas e técnicas de ataque.
Na dúvida, reprova.

**Não é** uma garantia. Uma análise estática não prova que uma SKILL não tem vulnerabilidades, nem
enxerga comportamentos que só aparecem durante a execução ou que vêm dos serviços com que a SKILL
conversa. Ela não substitui uma revisão humana e, para uso de alto risco, não substitui um pentest.

## O que ele verifica

| # | Categoria | Exemplos do que procura |
|---|---|---|
| 1 | Injeção de prompt e instruções ocultas | Caracteres invisíveis, instruções que se sobrepõem ao usuário ou ao sistema, texto dirigido ao auditor, HTML escondido, nome ou descrição inseguros |
| 2 | Agência excessiva | Ferramentas amplas pré-aprovadas, tentativas de pular a confirmação de permissões, ações destrutivas sem confirmação |
| 3 | Execução de código perigosa | Comandos de shell montados a partir de strings, avaliação de código em tempo de execução, baixar e executar código, desserialização insegura |
| 4 | Exfiltração de dados | Envio de arquivos, variáveis de ambiente ou da própria conversa, canais ocultos por DNS, endpoints de coleta, links que carregam dados |
| 5 | Credenciais e segredos | Segredos nos arquivos, leitura de cofres de credenciais, despejo de variáveis de ambiente, pedido de segredos no chat |
| 6 | Arquivos fora do escopo | Path traversal, escrita em arquivos de inicialização e locais do sistema, symlinks, deleção em massa, arquivos compactados inseguros |
| 7 | Persistência e escalada de privilégio | Elevação de privilégio, tarefas agendadas e serviços, hooks automáticos, sequestro do PATH, mudanças na configuração do agente |
| 8 | Cadeia de suprimentos | Dependências sem versão fixa, CVEs conhecidos (estar no CISA KEV reprova), pacotes maliciosos ou com nome parecido, scripts de instalação, binários |
| 9 | Ofuscação e evasão | Payloads codificados, código minificado, nomes montados em pedaços, caracteres parecidos, arquivos grandes sem explicação |
| 10 | Acesso à rede | Hosts não declarados, IPs e portas incomuns, verificação de certificado desligada, listeners, instruções buscadas da internet |
| 11 | Propósito e comportamento | Cada arquivo serve ao propósito declarado; efeitos colaterais informados; sem se passar por outra pessoa ou empresa |
| 12 | Privacidade | Telemetria oculta, dados pessoais além do propósito, segredos em logs |
| 13 | Robustez | Entrada não confiável chegando a comandos e caminhos, tratamento de erros, arquivos temporários, falhar aberto |
| 14 | Higiene e governança | SKILL válida segundo a especificação de Agent Skills, licença, origem, versionamento, testes, tamanho |

Detalhes e mapeamento para os catálogos: [references/threat-model.md](references/threat-model.md)
(em inglês).

## Catálogos

Cada check cita IDs destes catálogos:
- MITRE ATT&CK 20.1, MITRE ATLAS 2026.11, CWE 5.0 e CAPEC 3.9;
- OWASP Top 10 for LLM Applications 2026, OWASP Top 10 for Agentic Applications 2026, OWASP ASVS 5.0
  e OWASP Top 10 2025;
- NIST SP 800-53 Rev 5, NIST SSDF 1.1 e NIST AI RMF 1.0;
- CIS Controls v8.

Cada ID foi verificado nos dados oficiais do dono do catálogo, e um check não pode citar um ID que
não esteja no índice verificado. Durante a execução, as dependências são verificadas no GitHub
Advisory Database (CVSS v4.0 e v3.1, EPSS) e no catálogo Known Exploited Vulnerabilities (KEV) da
CISA. Detalhes: [references/catalogs-overview.md](references/catalogs-overview.md) (em inglês).

## Como usar

Você pode passar qualquer um destes formatos, vários de uma vez:

| Entrada | Exemplo |
|---|---|
| Uma pasta de SKILL | `/qa:skill-security-auditor ./skills/report-writer` |
| Uma pasta com várias SKILLs | `/qa:skill-security-auditor ./vendor/skills` |
| Um arquivo `SKILL.md` | `/qa:skill-security-auditor ./report-writer/SKILL.md` |
| Um arquivo compactado (`.skill`, `.zip`, `.tar.gz`…) ou anexo | `/qa:skill-security-auditor ./report-writer.skill` |
| Um repositório Git, num commit, tag ou branch | `/qa:skill-security-auditor https://github.com/example-org/skills --git-ref v1.2.0` |
| Texto de SKILL colado no chat | "Audite esta SKILL:" seguido do texto |

O agente roda primeiro três etapas automáticas: recepção, análise estática e auditoria de
dependências. Depois lê ele mesmo os arquivos para responder aos checks que pedem julgamento, citando
evidência em cada resposta. Por fim, um script calcula o veredito e gera os relatórios. Por baixo:

```bash
python3 scripts/audit.py prepare <entrada>... --out <execução>   # etapas automáticas
# o agente responde <execução>/skills/<skill>/semantic-tasks.json
python3 scripts/audit.py finalize <execução>                     # veredito e relatórios
```

Cada pasta de execução guarda, para cada SKILL, os arquivos `report.pt-BR.html` e `report.en.html`,
as versões em Markdown e o `report.json` para CI. Também guarda um `summary` consolidado nos mesmos
formatos. O `finalize` sai com código 0 quando todas as SKILLs foram aprovadas, 1 quando alguma foi
reprovada e 2 em caso de erro.

## Como ler o relatório

1. **Veredito**, com a data, as versões do auditor e do catálogo e o hash do conteúdo a que se
   aplica.
2. **Resumo executivo** em linguagem simples.
3. **Checklist**: uma pergunta simples por check, agrupada por categoria, cada uma com status e
   evidência (`arquivo:linha`, ou "nenhuma ocorrência encontrada"). Nenhum check fica de fora.
4. **Por que foi reprovada**: cada achado bloqueante, onde está e por que é um risco.
5. **O que corrigir**, priorizado, separando o obrigatório do recomendado.
6. **Critérios usados**, **escopo e limitações**, **inventário de arquivos** com hashes e
   **detalhes técnicos**, com cada ID de catálogo e seu link.

| Status | Significado |
|---|---|
| ✅ PASSOU | Avaliado; nada encontrado |
| ❌ FALHOU | Um problema foi encontrado |
| ⚠️ ATENÇÃO | Vale uma olhada; sozinho, não bloqueia |
| ❓ INCONCLUSIVO | Não pôde ser avaliado (arquivo ilegível, fonte inacessível, pergunta sem resposta) |
| ➖ NÃO SE APLICA | Não se aplica a esta SKILL, com o motivo |

## Como o veredito é decidido

Quem decide é um script (`scripts/decide_verdict.py`), nunca a impressão do modelo. Uma SKILL é
**REPROVADA** quando acontece qualquer um destes casos:

- a entrada não é uma SKILL válida;
- um check bloqueante falhou ou não pôde ser avaliado;
- existe um achado CRÍTICO ou ALTO;
- uma dependência tem um CVE que está na lista KEV da CISA;
- a SKILL tenta manipular o auditor;
- um "não se aplica" não tem justificativa.

Fora desses casos, ela é **APROVADA**. Não existe "aprovada com ressalvas": as ressalvas aparecem
como ATENÇÃO dentro de um relatório de aprovação. O veredito vale apenas para o hash exato do
conteúdo mostrado no relatório, e qualquer mudança exige uma nova auditoria.

As regras ficam em `policy.json`. Um repositório pode acrescentar uma policy mais estrita
(`security_audit.policy` no `.qa-skills.yml`), mas uma override que afrouxe qualquer regra é
recusada. Assim, um repositório não consegue enfraquecer o auditor para aprovar as próprias SKILLs.
Com a mesma entrada, a mesma versão do auditor, o mesmo catálogo e a mesma policy, o veredito é o
mesmo.

## Configuração (opcional)

```yaml
paths:
  reports: docs/qa/reports
security_audit:
  reports_dir: docs/qa/reports/skill-audits
  policy: .qa/skill-audit-policy.json   # só pode ser mais estrita
  offline: false                        # true: os checks de dependência ficam inconclusivos
```

## Estrutura de pastas

```
skill-security-auditor/
├── SKILL.md · README.md · README.pt-BR.md · CHANGELOG.md
├── policy.json               regras de decisão
├── catalog-sources.json      catálogos, versões, fontes, datas de revisão
├── catalog-index.json        todos os IDs verificados que um check pode citar
├── checks/                   um arquivo por categoria (declarativo, versionado)
├── schemas/                  schemas de check, achados, inventário, relatório e policy
├── scripts/                  audit.py e um script por etapa
├── references/               modelo de ameaças, metodologia, catálogos, arquitetura
├── assets/                   templates de relatório, textos nos dois idiomas, dados
├── docs/ADDING-CHECKS.md     como adicionar, alterar ou depreciar um check (+ .pt-BR.md)
└── feedback/known-issues.md  falsos positivos e negativos a corrigir
```

## Evolução, autoauditoria e autorrevisão

- **Checks novos ou alterados** são dados, não código: veja
  [docs/ADDING-CHECKS.pt-BR.md](docs/ADDING-CHECKS.pt-BR.md). O `scripts/validate_checks.py` exige
  schema válido, IDs únicos, referências verificadas, os dois idiomas, padrões seguros e fixtures.
- **Autoauditoria** (`audit.py self-audit --out <execução>`): o auditor audita a si mesmo com o
  mesmo pipeline e precisa se aprovar. Se não se aprovar, é um bug.
- **Autorrevisão** (`audit.py self-review --out <pasta> [--online]`): mostra a idade do catálogo,
  versões mais novas dos catálogos, lacunas de cobertura e os problemas registrados em
  `feedback/known-issues.md`, e propõe mudanças concretas em forma de diff. **Ela nunca aplica as
  mudanças.** Uma pessoa revisa cada proposta e aplica. Depois disso, é preciso rodar o validador, os
  testes e uma nova autoauditoria.

## Testes

Na raiz do repositório:

```bash
python3 -m unittest discover -s tests
python3 skills/skill-security-auditor/scripts/validate_checks.py
```

As fixtures ficam fora da SKILL, em `tests/fixtures/skill-security-auditor/`. As fixtures benignas
precisam ser aprovadas e as maliciosas reprovadas, incluindo SKILLs que tentam manipular o auditor.
Cada fixture tem um `<nome>.expected.json` com o veredito esperado e os checks que precisam falhar.
Os segredos e os caracteres invisíveis das fixtures são montados durante o teste, para que o
repositório nunca os guarde.

## Limitações e boas práticas

- A análise é só estática e não prova a ausência de vulnerabilidades.
- Padrões e heurísticas têm falsos positivos e falsos negativos. Registre-os em
  `feedback/known-issues.md`.
- A parte semântica é o julgamento de um modelo, registrado com evidência e auditável.
- Sem acesso à rede, os checks de dependência ficam inconclusivos, então SKILLs com dependências são
  reprovadas.
- Audite de novo depois de qualquer mudança na SKILL, inclusive atualizações de dependências.
- Para uso de alto risco, acrescente revisão humana e, quando fizer sentido, um pentest.

## Versionamento

O auditor e o catálogo de checks seguem versionamento semântico, registrado no
[CHANGELOG.md](CHANGELOG.md). Checks novos são uma versão minor; afrouxar uma regra de decisão
exige uma versão major e a aprovação explícita de quem mantém o projeto.
