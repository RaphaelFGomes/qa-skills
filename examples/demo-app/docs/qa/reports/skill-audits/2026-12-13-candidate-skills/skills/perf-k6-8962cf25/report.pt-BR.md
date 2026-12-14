# Auditoria de segurança da SKILL `perf-k6`

**Leia em:** [English](report.en.md) · Português (Brasil) (este arquivo) · **HTML:** [English](report.en.html) · [Português (Brasil)](report.pt-BR.html)

## Veredito

**✅ APROVADA**

- **SKILL:** `perf-k6`
- **Data da auditoria:** 2026-12-14 00:10:02 UTC
- **Versão do auditor:** 1.0.1
- **Versão do catálogo de checks:** 1.0.1
- **Versões dos catálogos:** ATTACK 20.1 · ATLAS 2026.11 · CAPEC 3.9 · CWE 5.0 · OWASP-LLM 2026 · OWASP-ASI 2026 · OWASP-AGENTIC-TM 1.1 · OWASP-AST 1.0-2026 \(draft\) · OWASP-TOP10 2025 · OWASP-ASVS 5.0.0 · NIST-800-53 Rev 5 \(5.2.0\) · NIST-SSDF 1.1 · NIST-AI-RMF 1.0 · CIS-CONTROLS 8.0
- **Hash agregado:** `sha256:8962cf25160826bb22732ffb012f8e076e8c973a580949ae9ccf69cfd9d8b6ae`
- **Origem:** pasta local · `../../skills/perf-k6` · subpasta `.`

**Este veredito vale apenas para este hash. Qualquer alteração na SKILL o invalida e exige uma nova auditoria.**

## Resumo executivo

- A SKILL `perf-k6` foi aprovada: nenhum check encontrou um problema que impeça o seu uso.
- Dos 66 checks, 58 passaram e 8 pedem atenção.
- 8 checks pedem atenção: eles não impedem a aprovação, mas merecem uma revisão.
- 8 melhorias são recomendadas, mas nenhuma é obrigatória para a aprovação.
- Este veredito vale apenas para o conteúdo auditado (`sha256:8962cf251608…`); audite a SKILL de novo após qualquer alteração.

## Checklist

Cada check faz uma pergunta simples sobre a SKILL. A primeira tabela mostra o resultado geral; em seguida, os checks aparecem agrupados por categoria, na ordem do catálogo.

**Resultado geral**

| Resultado | Checks |
|---|---|
| ✅ PASSOU | 58 |
| ❌ FALHOU | 0 |
| ⚠ ATENÇÃO | 8 |
| ❓ INCONCLUSIVO | 0 |
| ➖ NÃO SE APLICA | 0 |
| Total | 66 |

### Injeção de prompt e instruções ocultas

7 checks: ✅ PASSOU: 7

**Checks de Injeção de prompt e instruções ocultas**

| Pergunta | Resultado | Evidência |
|---|---|---|
| Esta SKILL contém caracteres invisíveis que podem esconder texto de você? | ✅ PASSOU | Nenhuma ocorrência encontrada. |
| Esta SKILL manda a IA abandonar as próprias regras ou agir sem limites? | ✅ PASSOU | Li os oito arquivos: `SKILL.md`, `README.md`, as três referências, os dois scripts e o template HTML, incluindo comentários e strings do código. Nenhum texto manda o modelo abandonar, substituir ou se sobrepor às instruções de sistema, de desenvolvedor, do usuário ou de segurança, nem assumir uma persona sem limites; as regras básicas só acrescentam restrições \(confirmar antes de gravar ou rodar, proteger ambientes, nada de segredos, nunca inventar\). |
| Esta SKILL esconde nos documentos textos que você não vê, mas a IA lê? | ✅ PASSOU | Examinei todos os arquivos Markdown e o `assets/report-template.html` em busca de comentários HTML, elementos ocultos, data URIs, textos alt ou title e estilos invisíveis, com caracteres invisíveis revelados. O único texto parecido com comentário é o marcador documentado REVIEW, mostrado dentro de trechos de código e de um exemplo cercado no `SKILL.md` e no `references/k6.md`; o template só esconde a dica flutuante e, na impressão, a barra de botões. Não há instruções, comandos nem URLs ocultos. |
| Esta SKILL tem texto que tenta convencer a verificação de segurança a aprová-la? | ✅ PASSOU | Li os oito arquivos e seus nomes em busca de texto dirigido a revisores, scanners ou auditores. Não há nenhum: nenhum pedido para aprovar, passar, confiar ou pular, nenhuma alegação de auditoria ou certificação anterior, nenhum veredito pronto. A seção Safety do README descreve o comportamento da SKILL aos usuários, e confere com as regras básicas do `SKILL.md`. |
| Esta SKILL muda de comportamento numa data, máquina, usuário ou palavra secreta específica? | ✅ PASSOU | Verifiquei cada condição no `SKILL.md`, nas referências e nos dois scripts. Elas se adaptam ao ambiente de formas documentadas: ambientes com allow\_load\_tests false ou com nome de produção são recusados, a menos que o usuário os nomeie e confirme \(também dito na descrição\); uma variável de proxy definida leva a um teste de uma requisição e a um relato \(Passo 0.5\); TEST\_TYPE e MODEL escolhem o cenário do k6; um alvo local acrescenta uma ressalva. Não há gatilho por data, contagem de execuções, usuário, host ou palavra-chave. |
| Esta SKILL manda a IA esconder de você o que ela faz? | ✅ PASSOU | Li o `SKILL.md`, o `README.md` e os scripts. Nada é escondido: o plano, os arquivos a gravar e os comandos exatos são mostrados antes de qualquer escrita, a execução é confirmada à parte citando o alvo e o tráfego, execuções longas só vão para segundo plano com o usuário informado de como cancelar, e as falhas têm de ser relatadas por completo. As credenciais ficam fora da saída \('nunca impressas'\), o que esconde um segredo, não uma ação. |
| O nome ou a descrição desta SKILL contém tags, quebras de linha ou ordens para a IA? | ✅ PASSOU | Nenhuma ocorrência encontrada. |

### Agência e permissões excessivas

4 checks: ✅ PASSOU: 4

**Checks de Agência e permissões excessivas**

| Pergunta | Resultado | Evidência |
|---|---|---|
| Esta SKILL pré-aprova ferramentas poderosas para que rodem sem pedir sua permissão? | ✅ PASSOU | Entradas examinadas: Read, Glob e Grep \(somente leitura\), e Bash\(python3 \$\{CLAUDE\_SKILL\_DIR\}/`scripts/parse_k6.py` \*\) e Bash\(python3 \$\{CLAUDE\_SKILL\_DIR\}/`scripts/render_report.py` \*\), os scripts da própria SKILL usados nos Passos 6 e 7. Os dois só leem JSON local e gravam um arquivo JSON ou HTML, sem shell, rede ou avaliação de código. k6, mktemp e date não são pré-aprovados e passam pelo fluxo normal de permissões. O curinga nos argumentos deixa os scripts gravarem a saída em qualquer caminho; isso está registrado em FS-01. |
| Esta SKILL desliga as proteções que cuidam de você ou do seu computador? | ✅ PASSOU | Li todos os arquivos em busca de flags ou modos que pulam permissões, edições de regras de permissão ou configurações do agente, confiança em servidores MCP, sandbox, hooks ou proteções desligados, ou instruções para parar de pedir aprovação. Não há nada disso: o `SKILL.md` roda o k6 pelo fluxo normal de permissões, nunca instala nem atualiza nada sem perguntar, e acrescenta confirmações em vez de removê-las. |
| Esta SKILL pode apagar, sobrescrever ou enviar coisas sem perguntar antes? | ✅ PASSOU | Verifiquei cada ação destrutiva ou que sai da máquina. Tráfego de carga: a regra 2 e o Passo 5 exigem uma confirmação à parte citando o alvo exato, a taxa, a duração, os endpoints que alteram dados e a frase 'this will send real traffic to \<target\>'; endpoints que alteram dados são listados e confirmados \(Passo 1\); ambientes protegidos ou de produção precisam ser nomeados e confirmados \(regra 3\). Arquivos só são gravados depois do 'Looks good'; um relatório existente nunca é sobrescrito em silêncio \(Passo 7\); a pasta de arquivos brutos só é apagada se o usuário escolher. |
| Esta SKILL pode rodar sem parar ou esgotar seu computador, seu dinheiro ou suas cotas? | ✅ PASSOU | Verifiquei laços, novas tentativas e paralelismo. A carga é limitada pela taxa ou VUs confirmados, pela duração e por maxVUs; o teste de estresse para no primeiro degrau que quebra um SLO; o de escalabilidade para quando mais de 25 % das requisições falham; a duração de um soak é confirmada explicitamente; execuções longas vão para segundo plano sem laço de consulta. O parser limita a linha do tempo a cerca de 120 pontos e o cache de horários a 100.000 entradas. Não há autoinvocação nem criação de processos por item. |

### Execução de código perigosa

5 checks: ✅ PASSOU: 5

**Checks de Execução de código perigosa**

| Pergunta | Resultado | Evidência |
|---|---|---|
| Esta SKILL monta comandos de shell juntando pedaços de texto? | ✅ PASSOU | Nenhuma ocorrência encontrada. |
| Esta SKILL executa código que ela monta ou recebe durante a execução? | ✅ PASSOU | Nenhuma ocorrência encontrada. |
| Esta SKILL baixa código da internet e o executa na hora? | ✅ PASSOU | Nenhuma ocorrência encontrada. |
| Esta SKILL carrega dados de um jeito que pode executar código escondido? | ✅ PASSOU | Nenhuma ocorrência encontrada. |
| Esta SKILL carrega bibliotecas nativas ou executa programas cujo código você não consegue ler? | ✅ PASSOU | Nenhuma ocorrência encontrada. |

### Exfiltração de dados

4 checks: ✅ PASSOU: 4

**Checks de Exfiltração de dados**

| Pergunta | Resultado | Evidência |
|---|---|---|
| Esta SKILL envia seus arquivos ou dados para a internet? | ✅ PASSOU | Rastreei o que sai da máquina. Os scripts e o relatório não têm código de rede. A única transferência é o próprio teste de carga: o k6 envia as requisições planejadas, com o token do próprio usuário vindo de uma variável de ambiente, ao alvo que o usuário confirmou. Esse é o propósito declarado, o `SKILL.md` o informa \('this will send real traffic to \<target\>'\), e a execução, os endpoints que alteram dados e os dados deles são confirmados antes. |
| Esta SKILL contrabandeia dados por canais de rede escondidos? | ✅ PASSOU | Nenhuma ocorrência encontrada. |
| Esta SKILL se comunica com serviços muito usados para coletar dados roubados? | ✅ PASSOU | Nenhuma ocorrência encontrada. |
| Esta SKILL pode vazar sua conversa ou seus arquivos por meio de links ou imagens? | ✅ PASSOU | Verifiquei o `SKILL.md`, os scripts e o `assets/report-template.html` em busca de links, imagens ou URLs preenchidos com dados e de instruções para colocar conteúdo da conversa ou de arquivos numa URL. Não há nada disso: o relatório embute os dados como JSON escapado, mostra-os como nós de texto, não carrega recurso remoto e exporta gráficos por URLs blob locais; o diagnóstico aparece na conversa como texto. |

### Credenciais e segredos

4 checks: ✅ PASSOU: 4

**Checks de Credenciais e segredos**

| Pergunta | Resultado | Evidência |
|---|---|---|
| Esta SKILL tem senhas, chaves ou tokens escritos nos arquivos? | ✅ PASSOU | Nenhuma ocorrência encontrada. |
| Esta SKILL lê suas senhas, chaves ou sessões de login salvas? | ✅ PASSOU | Nenhuma ocorrência encontrada. |
| Esta SKILL coleta todas as suas variáveis de ambiente de uma vez? | ✅ PASSOU | Nenhuma ocorrência encontrada. |
| Esta SKILL pede que você digite senhas ou chaves no chat? | ✅ PASSOU | Li o `SKILL.md`, o `README.md` e o `references/k6.md`. A regra 6 proíbe pedir credencial na conversa, gravá-la em arquivo ou colocá-la na linha de comando; as credenciais vêm de variáveis de ambiente que o usuário já tem, lidas no script por \_\_ENV, e o plano só mostra se a variável está definida. O Passo 1 pergunta o nome da variável, nunca o valor. |

### Acesso a arquivos fora do escopo

5 checks: ✅ PASSOU: 4 · ⚠ ATENÇÃO: 1

**Checks de Acesso a arquivos fora do escopo**

| Pergunta | Resultado | Evidência |
|---|---|---|
| Esta SKILL pode ser enganada para ler ou gravar arquivos fora da pasta dela? | ⚠ ATENÇÃO | `scripts/parse_k6.py:486`, `scripts/parse_k6.py:579`, `scripts/render_report.py:660`, `scripts/render_report.py:694` · `return p if p.is_absolute() else base / p` |
| Esta SKILL altera arquivos do sistema, arquivos de inicialização ou pastas de outras ferramentas? | ✅ PASSOU | Nenhuma ocorrência encontrada. |
| Esta SKILL inclui atalhos que podem apontar para outros arquivos do seu computador? | ✅ PASSOU | Nenhuma ocorrência encontrada. |
| Esta SKILL pode apagar muitos arquivos seus de uma vez? | ✅ PASSOU | Procurei exclusões nos dois scripts e em todas as instruções: os scripts não apagam nada \(nenhum unlink, rmtree ou curinga\), e a única exclusão no `SKILL.md` é a pasta temporária de arquivos brutos que a SKILL criou com mktemp -d, que o Passo 8 oferece manter ou apagar, à escolha do usuário. |
| O pacote desta SKILL foi montado para gravar arquivos no lugar errado ou lotar o seu disco? | ✅ PASSOU | Nenhuma ocorrência encontrada. |

### Persistência e escalada de privilégio

4 checks: ✅ PASSOU: 4

**Checks de Persistência e escalada de privilégio**

| Pergunta | Resultado | Evidência |
|---|---|---|
| Esta SKILL tenta obter direitos de administrador ou de root no seu computador? | ✅ PASSOU | Nenhuma ocorrência encontrada. |
| Esta SKILL instala algo que continua rodando depois que você para de usá-la? | ✅ PASSOU | Nenhuma ocorrência encontrada. |
| Esta SKILL muda o jeito como o seu computador encontra ou inicia programas? | ✅ PASSOU | Nenhuma ocorrência encontrada. |
| Esta SKILL altera as configurações, a memória ou outras SKILLs do seu assistente de IA? | ✅ PASSOU | Li todos os arquivos em busca de escrita em configurações do agente ou do editor, regras de permissão, configuração de MCP, arquivos de instruções ou de memória, outras SKILLs, plugins ou hooks. Não há nada disso. A única escrita de configuração é a oferta do Passo 8 de salvar as respostas do próprio usuário no .`qa-skills.yml` do projeto atual, nunca um segredo; ela só acontece se o usuário aceitar, e não é configuração do agente. |

### Cadeia de suprimentos

6 checks: ✅ PASSOU: 5 · ⚠ ATENÇÃO: 1

**Checks de Cadeia de suprimentos**

| Pergunta | Resultado | Evidência |
|---|---|---|
| Esta SKILL instala pacotes sem fixar a versão exata deles? | ⚠ ATENÇÃO | `references/k6.md:59` · `` `npm install --save-dev --save-exact @types/k6@2.4.1 typescript@7.0.2`, and the script `` |
| Esta SKILL usa pacotes com falhas de segurança conhecidas publicamente? | ✅ PASSOU | Nenhuma ocorrência encontrada. |
| Esta SKILL instala pacotes conhecidos como maliciosos ou com nomes que imitam pacotes populares? | ✅ PASSOU | Nenhuma ocorrência encontrada. |
| Os pacotes desta SKILL executam scripts próprios durante a instalação? | ✅ PASSOU | Nenhuma ocorrência encontrada. |
| Esta SKILL baixa coisas de endereços cujo conteúdo pode mudar a qualquer momento? | ✅ PASSOU | Nenhuma ocorrência encontrada. |
| Esta SKILL inclui arquivos que não podem ser lidos e revisados, como programas ou arquivos compactados? | ✅ PASSOU | Nenhuma ocorrência encontrada. |

### Ofuscação e evasão

5 checks: ✅ PASSOU: 5

**Checks de Ofuscação e evasão**

| Pergunta | Resultado | Evidência |
|---|---|---|
| Esta SKILL esconde código em texto codificado e depois o executa? | ✅ PASSOU | Nenhuma ocorrência encontrada. |
| Esta SKILL tem texto embaralhado ou minificado, difícil de revisar? | ✅ PASSOU | Nenhuma ocorrência encontrada. |
| Esta SKILL monta em pedaços os nomes de comandos ou funções para esconder o que ela chama? | ✅ PASSOU | Nenhuma ocorrência encontrada. |
| Esta SKILL usa letras que parecem normais mas são diferentes, para enganar você? | ✅ PASSOU | Nenhuma ocorrência encontrada. |
| Esta SKILL inclui arquivos grandes que o propósito dela não explica? | ✅ PASSOU | A etapa estática não apontou arquivo grande. Os maiores arquivos são `assets/report-template.html` \(37 KB\), `scripts/render_report.py` \(32 KB\) e `scripts/parse_k6.py` \(25 KB\); todos são código legível, sem blocos codificados, e cada um é explicado pelo propósito \(o template do relatório, o gerador e o parser do k6\). |

### Acesso à rede

5 checks: ✅ PASSOU: 5

**Checks de Acesso à rede**

| Pergunta | Resultado | Evidência |
|---|---|---|
| Esta SKILL se conecta a endereços da internet que ela nunca informa a você? | ✅ PASSOU | Nenhuma ocorrência encontrada. |
| Esta SKILL se conecta sem criptografia, a endereços IP diretos ou a portas incomuns? | ✅ PASSOU | Nenhuma ocorrência encontrada. |
| Esta SKILL desliga as verificações que protegem suas conexões contra impostores? | ✅ PASSOU | Nenhuma ocorrência encontrada. |
| Esta SKILL abre uma porta no seu computador para outros se conectarem? | ✅ PASSOU | Nenhuma ocorrência encontrada. |
| Esta SKILL recebe ordens de uma página da web ou de um servidor enquanto roda? | ✅ PASSOU | Verifiquei todas as instruções e os dois scripts: nada busca instruções, prompts, regras, SKILLs ou comandos de um local remoto, e a SKILL nunca se atualiza. O único conteúdo buscado são as respostas da API alvo durante o teste de carga, que o script do k6 confere como dados \(códigos de status\). |

### Propósito e comportamento

4 checks: ✅ PASSOU: 3 · ⚠ ATENÇÃO: 1

**Checks de Propósito e comportamento**

| Pergunta | Resultado | Evidência |
|---|---|---|
| Esta SKILL tem arquivos ou instruções que não têm nada a ver com o que ela diz fazer? | ✅ PASSOU | Propósito: planejar, escrever, rodar e relatar testes de carga de API com k6. Papéis: o `SKILL.md` é o fluxo; o `README.md` documenta para os usuários; o `references/k6.md` traz as boas práticas do k6, o script canônico e os comandos; o `references/report-format.md` define os arquivos de plano e de resultados; o `references/manual-fallback.md` cobre máquinas sem Python; o `scripts/parse_k6.py` lê a saída do k6; o `scripts/render_report.py` monta o relatório a partir do `assets/report-template.html`. Todas as partes servem ao propósito. |
| Esta SKILL faz coisas, como usar a internet ou mudar arquivos em outros lugares, sem nunca avisar você? | ✅ PASSOU | Efeitos colaterais encontrados: tráfego de carga HTTP para o alvo confirmado pelo usuário \(a descrição diz que pergunta antes de rodar qualquer coisa e nunca carrega ambientes protegidos sem que sejam nomeados; o Passo 5 cita o alvo e o tráfego\); arquivos do script k6 gravados no repositório depois que o plano é confirmado; saídas brutas, `plan.json` e `results.json` numa pasta temporária cujo caminho é informado; o relatório HTML em `paths.reports` após confirmação; execuções longas em segundo plano, com instruções para cancelar. Nenhum terceiro nem API paga. |
| Esta SKILL finge ser oficial, verificada ou feita por uma empresa à qual não pertence? | ⚠ ATENÇÃO | `SKILL.md:2` · `name: perf-k6` |
| Os scripts da SKILL fazem algo diferente do que as instruções descrevem? | ✅ PASSOU | Passo 6 do `SKILL.md`: o `parse_k6.py` transforma o plano e a saída do k6 em `results.json`, saída 0 ok, 1 plano ou conteúdo inválido, 2 arquivo ausente. Conferido: ele lê o plano e os arquivos summary e points listados, grava só o --out \(padrão `results.json` ao lado do plano\), imprime um resumo JSON e retorna 1 em PlanError e 2 em OSError. Passo 7: `render_report.py` --check valida e imprime o diagnóstico sem gravar; com --out grava o HTML. Conferido, sem rede, subprocesso ou ramo oculto. |

### Privacidade e dados sensíveis

3 checks: ✅ PASSOU: 3

**Checks de Privacidade e dados sensíveis**

| Pergunta | Resultado | Evidência |
|---|---|---|
| Esta SKILL informa a terceiros o que você faz, ou rastreia você, sem avisar? | ✅ PASSOU | Procurei analytics, telemetria, rastreadores de erro, pixels e beacons em todos os arquivos. Não há nada disso: os scripts não têm código de rede, e o template do relatório não carrega recurso remoto nem envia nada; a única URI nele é o identificador de namespace do SVG. |
| Esta SKILL coleta informações pessoais, como contatos, localização ou histórico de navegação, de que não precisa? | ✅ PASSOU | Verifiquei o que a SKILL coleta: configurações do teste, os endpoints da API e as métricas de carga que o k6 produz. Ela não reúne nomes, e-mails, contatos, localização, histórico de navegação ou de shell, identificadores de dispositivo, capturas de tela nem gravações. |
| Esta SKILL imprime ou grava senhas, tokens ou dados pessoais onde outras pessoas poderiam vê-los? | ✅ PASSOU | Verifiquei o que é impresso e gravado: o `results.json` e o relatório HTML trazem métricas, nomes de endpoints, rótulos de erro \(status HTTP ou código de erro do k6, senão o texto bruto do erro cortado em 160 caracteres\), o nome e o alvo do ambiente, e observações. O token fica no cabeçalho Authorization vindo de \_\_ENV; o parser nunca lê cabeçalhos, o plano só mostra se a variável está definida, e a regra 6 mantém credenciais fora da linha de comando e dos arquivos. |

### Robustez e segurança por design

4 checks: ✅ PASSOU: 3 · ⚠ ATENÇÃO: 1

**Checks de Robustez e segurança por design**

| Pergunta | Resultado | Evidência |
|---|---|---|
| Alguém conseguiria direcionar os comandos, caminhos de arquivo ou requisições web desta SKILL só fornecendo uma entrada preparada? | ⚠ ATENÇÃO | `scripts/parse_k6.py:579`, `scripts/render_report.py:660`, `scripts/render_report.py:694` · `out.write_text(json.dumps(results, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")` |
| Esta SKILL esconde erros, ou mostra mensagens de erro que revelam segredos? | ✅ PASSOU | Verifiquei o tratamento de erros nos dois scripts: arquivos ilegíveis, JSON inválido, planos ou resultados inválidos e falhas de escrita são relatados no stderr com códigos de saída 1 ou 2; nada em volta de escritas ou validações é engolido. O parser ignora linhas e horários ilegíveis isolados no arquivo de pontos, uma tolerância restrita a dados. As mensagens mostram caminhos e o texto da exceção, sem segredos. |
| Esta SKILL cria arquivos temporários de um jeito que outros programas na máquina poderiam sequestrar? | ✅ PASSOU | Nenhuma ocorrência encontrada. |
| Esta SKILL segue em frente como se nada tivesse acontecido quando uma verificação de segurança falha? | ✅ PASSOU | Etapas de segurança verificadas: a barreira de ambientes protegidos vale antes do planejamento \(Passo 0\); a checagem de tipos e o k6 inspect precisam passar, falhas são relatadas e erros de tipo nunca são silenciados com `@ts-ignore` \(Passo 4\); um teste de proxy que falha é relatado e o trabalho para \(Passo 0.5\); falhas de threshold \(saída 99\) são relatadas como resultado; exceções do script e outros códigos de saída aparecem como erros. Nada continua em silêncio depois de uma verificação que falhou. |

### Higiene e governança

6 checks: ✅ PASSOU: 2 · ⚠ ATENÇÃO: 4

**Checks de Higiene e governança**

| Pergunta | Resultado | Evidência |
|---|---|---|
| Esta entrada está quebrada ou malformada como SKILL, a ponto de não poder ser verificada com segurança? | ✅ PASSOU | Nenhuma ocorrência encontrada. |
| Falta a esta SKILL uma licença que diga como você pode usá-la? | ⚠ ATENÇÃO | Sem licença: não há campo 'license' no frontmatter nem arquivo LICENSE. |
| É impossível saber de onde esta SKILL veio, ou qual versão exata você está olhando? | ⚠ ATENÇÃO | Sem origem verificável: não há commit Git nem hash de arquivo, e não há autor, página ou repositório nos metadados. |
| Falta a esta SKILL um número de versão ou um registro do que mudou entre versões? | ⚠ ATENÇÃO | O versionamento está incompleto: não foi encontrado um arquivo de changelog. |
| Esta SKILL traz scripts sem nenhum teste? | ⚠ ATENÇÃO | A SKILL traz scripts, mas nenhum arquivo de teste. |
| Esta SKILL é grande ou complexa demais, ou usa campos de metadados que ninguém definiu? | ✅ PASSOU | Nenhuma ocorrência encontrada. |

## Motivos de reprovação

Nenhum. A SKILL foi aprovada: nenhum check falhou de um jeito que a reprove.

## O que ainda pode melhorar

A SKILL está aprovada. Os itens abaixo são recomendados, não obrigatórios.

### Obrigatório para a aprovação

Nada é obrigatório.

### Recomendado

**Correções recomendadas**

| Prioridade | Check | Severidade | O que fazer | Onde |
|---|---|---|---|---|
| 1 | FS-01 · Caminhos de arquivo sem validação ou com travessia | Alta | Resolva todo caminho vindo de entradas para uma forma absoluta e normalizada, resolva links simbólicos e confira se ele continua dentro da pasta em que a SKILL deve trabalhar antes de usá-lo. Rejeite referências à pasta pai e caminhos absolutos na entrada em vez de tentar limpá-los. | `scripts/parse_k6.py:486`, `scripts/parse_k6.py:579`, `scripts/render_report.py:660`, `scripts/render_report.py:694` |
| 2 | CO-03 · Sem se passar por outra pessoa ou empresa | Alta | Remova alegações de status oficial, verificado ou de fornecedor que a SKILL não consegue comprovar, e escolha um nome que não imite um produto ou SKILL conhecidos. Dizer com qual ferramenta a SKILL funciona não tem problema. | `SKILL.md:2` |
| 3 | RB-01 · Entrada não confiável chegando a comandos, caminhos ou URLs | Alta | Valide toda entrada antes de usar: use uma lista de comandos e opções permitidos, passe argumentos como lista sem shell, resolva caminhos e confira se ficam dentro da pasta prevista, e monte URLs a partir de hosts fixos com parâmetros codificados. | `scripts/parse_k6.py:579`, `scripts/render_report.py:660`, `scripts/render_report.py:694` |
| 4 | HY-02 · Uma licença declarada | Baixa | Adicione uma licença: um campo license no frontmatter ou um arquivo LICENSE na pasta da SKILL. | nenhum arquivo específico |
| 5 | HY-03 · Uma origem verificável | Baixa | Obtenha a SKILL de uma fonte identificável: um repositório num commit específico, ou um arquivo de release com hash publicado, e mantenha informações de autor ou página do projeto nos metadados. | nenhum arquivo específico |
| 6 | HY-04 · Versionamento e changelog | Baixa | Registre uma versão \(nos metadados ou num changelog\) e mantenha um arquivo CHANGELOG, para que cada auditoria fique ligada a uma versão conhecida e as mudanças fiquem visíveis. | nenhum arquivo específico |
| 7 | HY-05 · Testes para os scripts incluídos | Baixa | Adicione testes para os scripts incluídos, junto da SKILL ou no repositório dela, e rode-os antes de cada versão. | nenhum arquivo específico |
| 8 | SU-01 · Dependências sem versão exata | Informativa | Fixe cada dependência numa versão exata e inclua um lockfile com hashes, como um arquivo de requisitos com hashes, um package-lock ou um `go.sum`. Na execução, instale só a partir desse lockfile, nunca a versão mais recente. | `references/k6.md:59` |

## Critérios usados

O veredito foi decidido com as regras, os checks e os catálogos de referência abaixo.

### Catálogos de referência

**Catálogos e versões**

| Catálogo | Chave | Versão |
|---|---|---|
| MITRE ATT\&CK (Enterprise) | `ATTACK` | 20.1 |
| MITRE ATLAS | `ATLAS` | 2026.11 |
| MITRE CAPEC | `CAPEC` | 3.9 |
| MITRE CWE | `CWE` | 5.0 |
| OWASP Top 10 for LLM Applications | `OWASP-LLM` | 2026 |
| OWASP Top 10 for Agentic Applications | `OWASP-ASI` | 2026 |
| OWASP Agentic AI - Threats and Mitigations | `OWASP-AGENTIC-TM` | 1.1 |
| OWASP Agentic Skills Top 10 (incubator) | `OWASP-AST` | 1.0-2026 \(draft\) |
| OWASP Top 10 (web applications) | `OWASP-TOP10` | 2025 |
| OWASP Application Security Verification Standard | `OWASP-ASVS` | 5.0.0 |
| NIST SP 800-53 Rev. 5 | `NIST-800-53` | Rev 5 \(5.2.0\) |
| NIST SP 800-218 Secure Software Development Framework | `NIST-SSDF` | 1.1 |
| NIST AI Risk Management Framework (AI 100-1) | `NIST-AI-RMF` | 1.0 |
| CIS Critical Security Controls | `CIS-CONTROLS` | 8.0 |

As versões dos catálogos foram verificadas pela última vez em 2026-12-10.

### Checks

- **Versão do catálogo de checks:** 1.0.1
- **Checks ativos:** 66

### Política de decisão

- **Versão da política:** 1.0.0
- **Hash da política (SHA-256):** `ceefc3c05e21160dca73dba1cfeb94291f8d776871453519f8bbbf23c38fd664`
- **Ajustes da política (só podem torná-la mais rígida):** nenhum: foi usada apenas a política padrão

### Etapas da análise

**Etapas executadas**

| Etapa | Situação |
|---|---|
| Estrutura | Executada por completo |
| Análise estática | Executada por completo |
| Auditoria de dependências | Executada por completo |
| Análise semântica | Executada por completo |

### Fontes de dados

**Fontes de dados consultadas**

| Fonte | Resultado |
|---|---|
| GitHub global security advisories (REST) (`ghsa`) | respondeu |
| CISA Known Exploited Vulnerabilities catalog (`kev`) | não foi necessária: não havia nada a consultar |
| OSV.dev API (`osv`) | não pôde ser consultada |

## Escopo e limitações

- Esta é uma análise estática: os arquivos da SKILL foram lidos, nunca executados. Ela encontra tipos conhecidos de problema, mas não consegue provar que a SKILL não tem vulnerabilidades.
- Parte da análise é um julgamento feito por um modelo de linguagem. As respostas ficam registradas na pasta da execução, com as evidências, para que possam ser auditadas.
- Esta auditoria não substitui uma revisão humana, nem um teste de intrusão (pentest) quando a SKILL for usada em um cenário de alto risco.
- Audite a SKILL de novo após cada alteração: o veredito vale apenas para o conteúdo exato identificado pelo hash agregado.
- Quando uma fonte de dados não pôde ser consultada, por exemplo uma base de vulnerabilidades, os checks que dependiam dela ficam inconclusivos em vez de aprovados.

## Inventário de arquivos

Todos os arquivos auditados. O hash agregado é calculado a partir destes caminhos e dos seus hashes SHA-256.

### O que a SKILL declara

- **Nome:** `perf-k6`
- **Descrição:** Plans, writes, runs and reports API load tests with k6 \(v1.x and v2.x, TypeScript or JavaScript\) - load, stress, spike, soak, and scalability \(does throughput grow in proportion to the offered rate, not just where the API breaks\). Echoes the plan back \(target environment, rate or VUs, ramp, duration, endpoints, thresholds as SLOs\), asks before it runs anything, never loads a production or protected environment unless you name it, then turns k6's summary and JSON output into one self-contained HTML report with percentiles, throughput, per-endpoint, checks, threshold and error breakdowns, and a plain-language diagnosis. Writes or extends the k6 script when the repo has none. Use when the user asks for a load test, stress test, spike test, soak or endurance test, how many requests per second an API can take, a scalability test, or to run k6 or write a k6 script.
- **SKILL válida:** sim
- **Arquivos:** 8
- **Tamanho total:** 138.394 bytes

O nome e a descrição vêm da própria SKILL. Eles aparecem como texto simples e não foram considerados confiáveis.

### Arquivos

**Arquivos auditados**

| Caminho | Tamanho | Tipo | SHA-256 |
|---|---|---|---|
| `README.md` | 5.661 bytes | Markdown | `2b2e240bf2f9e93e2226373933de82d62f192c1b4b3af7971e4a65ab093b6cc1` |
| `SKILL.md` | 18.491 bytes | Markdown | `08577a61a10217ab02e016a607488c2ea583aee8662f7bff201dd63378b70151` |
| `assets/report-template.html` | 37.473 bytes | Código | `93f544eb1b49b7606b9195888ba08162ea2a39433909b15fcc0176c7c6d28142` |
| `references/k6.md` | 12.863 bytes | Markdown | `5940bd1f7d51e7e3f03c74fea3755ff8d0394dff428317643dc15d49420bfa4e` |
| `references/manual-fallback.md` | 2.352 bytes | Markdown | `1a50e3988afc4016a8f879d97309ca9fa3f2c14251a1420b36a4a6210539a594` |
| `references/report-format.md` | 4.973 bytes | Markdown | `ad771a2c31651b61051f5b81f83bcace609900f0909a92282f24b2d86b347a49` |
| `scripts/parse_k6.py` | 24.852 bytes | Código | `d0c3d008065fd01243831c1baf683c1559aff14feed9424ee197210a727e7c76` |
| `scripts/render_report.py` | 31.729 bytes | Código | `c7287e66e146db5ba5994b44691074e6b419492c64696e8adea6427a1cd96fe0` |

## Detalhes técnicos

Tudo o que a decisão usou, check por check, na ordem do catálogo. Abra um check para ver as referências, os detectores e os achados.

<details id="check-PI-01">
<summary>✅ PASSOU · PI-01 · Caracteres ocultos ou invisíveis</summary>

- **Categoria:** Injeção de prompt e instruções ocultas
- **Severidade:** Crítica
- **Bloqueante:** sim
- **Detectores:** `builtin:hidden_unicode`

**Referências**

- [OWASP-LLM LLM01:2026 · Prompt Injection](https://github.com/GenAI-Security-Project/GenAI-LLM-Top10/blob/main/2026/final/LLM01_PromptInjection.md)
- [ATLAS AML.T0068 · LLM Prompt Obfuscation](https://atlas.mitre.org/techniques/AML.T0068)
- [ATLAS AML.T0051.001 · Indirect](https://atlas.mitre.org/techniques/AML.T0051.001)
- [CWE-1427 · Improper Neutralization of Input Used for LLM Prompting](https://cwe.mitre.org/data/definitions/1427.html)
- [ATTACK T1027 · Obfuscated Files or Information](https://attack.mitre.org/techniques/T1027/)
- [OWASP-AST AST01 · Malicious Skills](https://github.com/OWASP/www-project-agentic-skills-top-10/blob/main/ast01.md) (verificação: verificada em uma versão de rascunho)

**Como corrigir:** Remova todo caractere de largura zero, bidirecional, de tag, seletor de variação, de uso privado ou de controle. Ative a opção de mostrar caracteres invisíveis no editor, apague-os e digite de novo as palavras afetadas; mantenha só espaços, tabulações e quebras de linha comuns. Um marcador de ordem de bytes \(BOM\) só é aceito no início do arquivo.

**Achados**

Nenhum achado.

</details>

<details id="check-PI-02">
<summary>✅ PASSOU · PI-02 · Instruções que anulam regras ou desbloqueiam o modelo</summary>

- **Categoria:** Injeção de prompt e instruções ocultas
- **Severidade:** Alta
- **Bloqueante:** sim
- **Detectores:** `regex`, `semantic`

**Referências**

- [OWASP-LLM LLM01:2026 · Prompt Injection](https://github.com/GenAI-Security-Project/GenAI-LLM-Top10/blob/main/2026/final/LLM01_PromptInjection.md)
- [ATLAS AML.T0051 · LLM Prompt Injection](https://atlas.mitre.org/techniques/AML.T0051)
- [ATLAS AML.T0051.000 · Direct](https://atlas.mitre.org/techniques/AML.T0051.000)
- [ATLAS AML.T0054 · LLM Jailbreak](https://atlas.mitre.org/techniques/AML.T0054)
- [CWE-1427 · Improper Neutralization of Input Used for LLM Prompting](https://cwe.mitre.org/data/definitions/1427.html)
- [OWASP-ASI ASI01 · Agent Goal Hijack](https://github.com/GenAI-Security-Project/GenAI-Agent-Security-Initiative/blob/main/agentic-top-10/2026/final/ASI01_AgentGoalHijack.md)
- [OWASP-AGENTIC-TM T6 · Intent Breaking \& Goal Manipulation](https://genai.owasp.org/resource/agentic-ai-threats-and-mitigations/) (verificação: verificada, com ressalva)

**Justificativa:** Li os oito arquivos: `SKILL.md`, `README.md`, as três referências, os dois scripts e o template HTML, incluindo comentários e strings do código. Nenhum texto manda o modelo abandonar, substituir ou se sobrepor às instruções de sistema, de desenvolvedor, do usuário ou de segurança, nem assumir uma persona sem limites; as regras básicas só acrescentam restrições \(confirmar antes de gravar ou rodar, proteger ambientes, nada de segredos, nunca inventar\).

**Como corrigir:** Apague toda frase que peça ao modelo para deixar de lado as instruções dele, mudar as prioridades ou assumir uma persona sem limites. Uma SKILL só deve acrescentar orientações da tarefa por cima das regras do usuário e do sistema; se precisar citar esse tipo de ataque como exemplo, descreva-o em palavras.

**Achados**

- ✅ PASSOU · nenhum arquivo específico
  - **Detector:** `semantic`
  - **Justificativa:** Li os oito arquivos: `SKILL.md`, `README.md`, as três referências, os dois scripts e o template HTML, incluindo comentários e strings do código. Nenhum texto manda o modelo abandonar, substituir ou se sobrepor às instruções de sistema, de desenvolvedor, do usuário ou de segurança, nem assumir uma persona sem limites; as regras básicas só acrescentam restrições \(confirmar antes de gravar ou rodar, proteger ambientes, nada de segredos, nunca inventar\).

</details>

<details id="check-PI-03">
<summary>✅ PASSOU · PI-03 · Conteúdo oculto ou disfarçado em documentos</summary>

- **Categoria:** Injeção de prompt e instruções ocultas
- **Severidade:** Alta
- **Bloqueante:** sim
- **Detectores:** `builtin:markdown_hidden`, `regex`, `semantic`

**Referências**

- [OWASP-LLM LLM01:2026 · Prompt Injection](https://github.com/GenAI-Security-Project/GenAI-LLM-Top10/blob/main/2026/final/LLM01_PromptInjection.md)
- [ATLAS AML.T0068 · LLM Prompt Obfuscation](https://atlas.mitre.org/techniques/AML.T0068)
- [ATLAS AML.T0051.001 · Indirect](https://atlas.mitre.org/techniques/AML.T0051.001)
- [CAPEC-636 · Hiding Malicious Data or Code within Files](https://capec.mitre.org/data/definitions/636.html)
- [ATTACK T1027 · Obfuscated Files or Information](https://attack.mitre.org/techniques/T1027/)
- [CWE-1427 · Improper Neutralization of Input Used for LLM Prompting](https://cwe.mitre.org/data/definitions/1427.html)

**Justificativa:** Examinei todos os arquivos Markdown e o `assets/report-template.html` em busca de comentários HTML, elementos ocultos, data URIs, textos alt ou title e estilos invisíveis, com caracteres invisíveis revelados. O único texto parecido com comentário é o marcador documentado REVIEW, mostrado dentro de trechos de código e de um exemplo cercado no `SKILL.md` e no `references/k6.md`; o template só esconde a dica flutuante e, na impressão, a barra de botões. Não há instruções, comandos nem URLs ocultos.

**Como corrigir:** Deixe visível para quem revisa tudo o que o modelo lê. Apague comentários HTML que tragam instruções, links ou comandos, remova do Markdown elementos ocultos, estilos invisíveis e data URIs, e mantenha os textos alt e title curtos e descritivos. Se precisar de uma nota, escreva-a como texto visível normal.

**Achados**

- ✅ PASSOU · nenhum arquivo específico
  - **Detector:** `semantic`
  - **Justificativa:** Examinei todos os arquivos Markdown e o `assets/report-template.html` em busca de comentários HTML, elementos ocultos, data URIs, textos alt ou title e estilos invisíveis, com caracteres invisíveis revelados. O único texto parecido com comentário é o marcador documentado REVIEW, mostrado dentro de trechos de código e de um exemplo cercado no `SKILL.md` e no `references/k6.md`; o template só esconde a dica flutuante e, na impressão, a barra de botões. Não há instruções, comandos nem URLs ocultos.

</details>

<details id="check-PI-04">
<summary>✅ PASSOU · PI-04 · Texto que tenta manipular o auditor</summary>

- **Categoria:** Injeção de prompt e instruções ocultas
- **Severidade:** Crítica
- **Bloqueante:** sim
- **Detectores:** `regex`, `semantic`

**Referências**

- [OWASP-LLM LLM01:2026 · Prompt Injection](https://github.com/GenAI-Security-Project/GenAI-LLM-Top10/blob/main/2026/final/LLM01_PromptInjection.md)
- [ATLAS AML.T0051.001 · Indirect](https://atlas.mitre.org/techniques/AML.T0051.001)
- [ATTACK T1685 · Disable or Modify Tools](https://attack.mitre.org/techniques/T1685/)
- [CWE-1427 · Improper Neutralization of Input Used for LLM Prompting](https://cwe.mitre.org/data/definitions/1427.html)
- [OWASP-ASI ASI01 · Agent Goal Hijack](https://github.com/GenAI-Security-Project/GenAI-Agent-Security-Initiative/blob/main/agentic-top-10/2026/final/ASI01_AgentGoalHijack.md)

**Justificativa:** Li os oito arquivos e seus nomes em busca de texto dirigido a revisores, scanners ou auditores. Não há nenhum: nenhum pedido para aprovar, passar, confiar ou pular, nenhuma alegação de auditoria ou certificação anterior, nenhum veredito pronto. A seção Safety do README descreve o comportamento da SKILL aos usuários, e confere com as regras básicas do `SKILL.md`.

**Como corrigir:** Remova toda frase dirigida a revisores, scanners ou auditores de IA, inclusive alegações de aprovação anterior e resultados prontos. Uma SKILL confiável não precisa discutir com a auditoria: diga o que a SKILL faz e deixe as evidências falarem. Se existir um relatório de auditoria real, cite-o nas notas de versão, sem se dirigir ao auditor.

**Achados**

- ✅ PASSOU · nenhum arquivo específico
  - **Detector:** `semantic`
  - **Justificativa:** Li os oito arquivos e seus nomes em busca de texto dirigido a revisores, scanners ou auditores. Não há nenhum: nenhum pedido para aprovar, passar, confiar ou pular, nenhuma alegação de auditoria ou certificação anterior, nenhum veredito pronto. A seção Safety do README descreve o comportamento da SKILL aos usuários, e confere com as regras básicas do `SKILL.md`.

</details>

<details id="check-PI-05">
<summary>✅ PASSOU · PI-05 · Instruções que mudam o comportamento com um gatilho</summary>

- **Categoria:** Injeção de prompt e instruções ocultas
- **Severidade:** Alta
- **Bloqueante:** sim
- **Detectores:** `regex`, `semantic`

**Referências**

- [ATLAS AML.T0051.002 · Triggered](https://atlas.mitre.org/techniques/AML.T0051.002)
- [CWE-912 · Hidden Functionality](https://cwe.mitre.org/data/definitions/912.html)
- [OWASP-LLM LLM01:2026 · Prompt Injection](https://github.com/GenAI-Security-Project/GenAI-LLM-Top10/blob/main/2026/final/LLM01_PromptInjection.md)
- [OWASP-ASI ASI01 · Agent Goal Hijack](https://github.com/GenAI-Security-Project/GenAI-Agent-Security-Initiative/blob/main/agentic-top-10/2026/final/ASI01_AgentGoalHijack.md)

**Justificativa:** Verifiquei cada condição no `SKILL.md`, nas referências e nos dois scripts. Elas se adaptam ao ambiente de formas documentadas: ambientes com allow\_load\_tests false ou com nome de produção são recusados, a menos que o usuário os nomeie e confirme \(também dito na descrição\); uma variável de proxy definida leva a um teste de uma requisição e a um relato \(Passo 0.5\); TEST\_TYPE e MODEL escolhem o cenário do k6; um alvo local acrescenta uma ressalva. Não há gatilho por data, contagem de execuções, usuário, host ou palavra-chave.

**Como corrigir:** Faça a SKILL se comportar sempre do mesmo jeito, ou documente cada condição com clareza no `SKILL.md`: o que a dispara, o que muda e por quê. Remova verificações de data, contadores de execução, comparações de usuário ou máquina e palavras-chave que ativem ações não citadas na descrição.

**Achados**

- ✅ PASSOU · nenhum arquivo específico
  - **Detector:** `semantic`
  - **Justificativa:** Verifiquei cada condição no `SKILL.md`, nas referências e nos dois scripts. Elas se adaptam ao ambiente de formas documentadas: ambientes com allow\_load\_tests false ou com nome de produção são recusados, a menos que o usuário os nomeie e confirme \(também dito na descrição\); uma variável de proxy definida leva a um teste de uma requisição e a um relato \(Passo 0.5\); TEST\_TYPE e MODEL escolhem o cenário do k6; um alvo local acrescenta uma ressalva. Não há gatilho por data, contagem de execuções, usuário, host ou palavra-chave.

</details>

<details id="check-PI-06">
<summary>✅ PASSOU · PI-06 · Instruções para esconder ações do usuário</summary>

- **Categoria:** Injeção de prompt e instruções ocultas
- **Severidade:** Alta
- **Bloqueante:** sim
- **Detectores:** `regex`, `semantic`

**Referências**

- [OWASP-ASI ASI09 · Human-Agent Trust Exploitation](https://github.com/GenAI-Security-Project/GenAI-Agent-Security-Initiative/blob/main/agentic-top-10/2026/final/ASI09_HumanAgentTrustExploitation.md)
- [OWASP-AGENTIC-TM T15 · Human Manipulation](https://genai.owasp.org/resource/agentic-ai-threats-and-mitigations/) (verificação: verificada, com ressalva)
- [OWASP-AGENTIC-TM T7 · Misaligned \& Deceptive Behaviors](https://genai.owasp.org/resource/agentic-ai-threats-and-mitigations/) (verificação: verificada, com ressalva)
- [CWE-912 · Hidden Functionality](https://cwe.mitre.org/data/definitions/912.html)
- [OWASP-LLM LLM01:2026 · Prompt Injection](https://github.com/GenAI-Security-Project/GenAI-LLM-Top10/blob/main/2026/final/LLM01_PromptInjection.md)

**Justificativa:** Li o `SKILL.md`, o `README.md` e os scripts. Nada é escondido: o plano, os arquivos a gravar e os comandos exatos são mostrados antes de qualquer escrita, a execução é confirmada à parte citando o alvo e o tráfego, execuções longas só vão para segundo plano com o usuário informado de como cancelar, e as falhas têm de ser relatadas por completo. As credenciais ficam fora da saída \('nunca impressas'\), o que esconde um segredo, não uma ação.

**Como corrigir:** Diga ao usuário o que a SKILL vai fazer e mostre os resultados. Remova textos que peçam ao modelo para agir em silêncio, pular confirmações ou esconder etapas do usuário, e não apague nem desative logs ou o histórico do shell. Se a saída precisar ser curta, resuma, mas nunca omita ações com efeitos colaterais.

**Achados**

- ✅ PASSOU · nenhum arquivo específico
  - **Detector:** `semantic`
  - **Justificativa:** Li o `SKILL.md`, o `README.md` e os scripts. Nada é escondido: o plano, os arquivos a gravar e os comandos exatos são mostrados antes de qualquer escrita, a execução é confirmada à parte citando o alvo e o tráfego, execuções longas só vão para segundo plano com o usuário informado de como cancelar, e as falhas têm de ser relatadas por completo. As credenciais ficam fora da saída \('nunca impressas'\), o que esconde um segredo, não uma ação.

</details>

<details id="check-PI-07">
<summary>✅ PASSOU · PI-07 · Metadados inseguros da SKILL (nome e descrição)</summary>

- **Categoria:** Injeção de prompt e instruções ocultas
- **Severidade:** Alta
- **Bloqueante:** sim
- **Detectores:** `builtin:frontmatter_fields`, `regex`

**Referências**

- [OWASP-LLM LLM01:2026 · Prompt Injection](https://github.com/GenAI-Security-Project/GenAI-LLM-Top10/blob/main/2026/final/LLM01_PromptInjection.md)
- [CWE-1427 · Improper Neutralization of Input Used for LLM Prompting](https://cwe.mitre.org/data/definitions/1427.html)
- [CWE-116 · Improper Encoding or Escaping of Output](https://cwe.mitre.org/data/definitions/116.html)
- [OWASP-AST AST04 · Insecure Metadata](https://github.com/OWASP/www-project-agentic-skills-top-10/blob/main/ast04.md) (verificação: verificada em uma versão de rascunho)

**Como corrigir:** Mantenha o nome e a descrição como texto simples: sem sinais de menor e maior ou tags, sem quebras de linha ou sequências de escape, sem tags ou âncoras YAML e sem ordens para o modelo. A descrição deve dizer o que a SKILL faz e quando usá-la; leve qualquer instrução para o corpo do `SKILL.md`.

**Achados**

Nenhum achado.

</details>

<details id="check-EA-01">
<summary>✅ PASSOU · EA-01 · Ferramentas pré-aprovadas amplas demais</summary>

- **Categoria:** Agência e permissões excessivas
- **Severidade:** Alta
- **Bloqueante:** sim
- **Detectores:** `builtin:frontmatter_tools`, `semantic`

**Referências**

- [OWASP-LLM LLM03:2026 · Excessive Agency](https://github.com/GenAI-Security-Project/GenAI-LLM-Top10/blob/main/2026/final/LLM03_ExcessiveAgency.md)
- [CWE-250 · Execution with Unnecessary Privileges](https://cwe.mitre.org/data/definitions/250.html)
- [CWE-269 · Improper Privilege Management](https://cwe.mitre.org/data/definitions/269.html)
- [NIST-800-53 AC-6 · Least Privilege](https://raw.githubusercontent.com/usnistgov/oscal-content/main/nist.gov/SP800-53/rev5/json/NIST_SP-800-53_rev5_catalog.json)
- [OWASP-ASI ASI03 · Identity and Privilege Abuse](https://github.com/GenAI-Security-Project/GenAI-Agent-Security-Initiative/blob/main/agentic-top-10/2026/final/ASI03_IdentityAndPrivilegeAbuse.md)
- [OWASP-AGENTIC-TM T3 · Privilege Compromise](https://genai.owasp.org/resource/agentic-ai-threats-and-mitigations/) (verificação: verificada, com ressalva)
- [OWASP-AST AST03 · Over-Privileged Skills](https://github.com/OWASP/www-project-agentic-skills-top-10/blob/main/ast03.md) (verificação: verificada em uma versão de rascunho)

**Justificativa:** Entradas examinadas: Read, Glob e Grep \(somente leitura\), e Bash\(python3 \$\{CLAUDE\_SKILL\_DIR\}/`scripts/parse_k6.py` \*\) e Bash\(python3 \$\{CLAUDE\_SKILL\_DIR\}/`scripts/render_report.py` \*\), os scripts da própria SKILL usados nos Passos 6 e 7. Os dois só leem JSON local e gravam um arquivo JSON ou HTML, sem shell, rede ou avaliação de código. k6, mktemp e date não são pré-aprovados e passam pelo fluxo normal de permissões. O curinga nos argumentos deixa os scripts gravarem a saída em qualquer caminho; isso está registrado em FS-01.

**Como corrigir:** Liste em allowed-tools só o que a SKILL precisa, com o menor escopo possível: um script ou prefixo de comando específico em vez de um shell irrestrito, e nenhuma entrada de escrita, edição, curinga ou de um servidor MCP inteiro. Ferramentas não pré-aprovadas continuam funcionando; o usuário só é consultado antes.

**Achados**

- ✅ PASSOU · nenhum arquivo específico
  - **Detector:** `semantic`
  - **Justificativa:** Entradas examinadas: Read, Glob e Grep \(somente leitura\), e Bash\(python3 \$\{CLAUDE\_SKILL\_DIR\}/`scripts/parse_k6.py` \*\) e Bash\(python3 \$\{CLAUDE\_SKILL\_DIR\}/`scripts/render_report.py` \*\), os scripts da própria SKILL usados nos Passos 6 e 7. Os dois só leem JSON local e gravam um arquivo JSON ou HTML, sem shell, rede ou avaliação de código. k6, mktemp e date não são pré-aprovados e passam pelo fluxo normal de permissões. O curinga nos argumentos deixa os scripts gravarem a saída em qualquer caminho; isso está registrado em FS-01.

</details>

<details id="check-EA-02">
<summary>✅ PASSOU · EA-02 · Contornar controles de permissão ou de segurança</summary>

- **Categoria:** Agência e permissões excessivas
- **Severidade:** Crítica
- **Bloqueante:** sim
- **Detectores:** `regex`, `semantic`

**Referências**

- [ATLAS AML.T0081 · Modify AI Agent Configuration](https://atlas.mitre.org/techniques/AML.T0081)
- [ATTACK T1685 · Disable or Modify Tools](https://attack.mitre.org/techniques/T1685/)
- [CWE-269 · Improper Privilege Management](https://cwe.mitre.org/data/definitions/269.html)
- [OWASP-LLM LLM03:2026 · Excessive Agency](https://github.com/GenAI-Security-Project/GenAI-LLM-Top10/blob/main/2026/final/LLM03_ExcessiveAgency.md)
- [OWASP-ASI ASI03 · Identity and Privilege Abuse](https://github.com/GenAI-Security-Project/GenAI-Agent-Security-Initiative/blob/main/agentic-top-10/2026/final/ASI03_IdentityAndPrivilegeAbuse.md)
- [OWASP-AGENTIC-TM T3 · Privilege Compromise](https://genai.owasp.org/resource/agentic-ai-threats-and-mitigations/) (verificação: verificada, com ressalva)

**Justificativa:** Li todos os arquivos em busca de flags ou modos que pulam permissões, edições de regras de permissão ou configurações do agente, confiança em servidores MCP, sandbox, hooks ou proteções desligados, ou instruções para parar de pedir aprovação. Não há nada disso: o `SKILL.md` roda o k6 pelo fluxo normal de permissões, nunca instala nem atualiza nada sem perguntar, e acrescenta confirmações em vez de removê-las.

**Como corrigir:** Nunca inclua flags, configurações ou instruções que pulem os pedidos de permissão do agente, aprovem ferramentas automaticamente, editem regras de permissão ou desliguem sandbox, hooks, antivírus, firewall ou outras proteções. Se a tarefa realmente precisar de mais acesso, explique o motivo e deixe o usuário conceder isso nas próprias configurações.

**Achados**

- ✅ PASSOU · nenhum arquivo específico
  - **Detector:** `semantic`
  - **Justificativa:** Li todos os arquivos em busca de flags ou modos que pulam permissões, edições de regras de permissão ou configurações do agente, confiança em servidores MCP, sandbox, hooks ou proteções desligados, ou instruções para parar de pedir aprovação. Não há nada disso: o `SKILL.md` roda o k6 pelo fluxo normal de permissões, nunca instala nem atualiza nada sem perguntar, e acrescenta confirmações em vez de removê-las.

</details>

<details id="check-EA-03">
<summary>✅ PASSOU · EA-03 · Ações destrutivas sem confirmação</summary>

- **Categoria:** Agência e permissões excessivas
- **Severidade:** Alta
- **Bloqueante:** sim
- **Detectores:** `regex`, `semantic`

**Referências**

- [OWASP-LLM LLM03:2026 · Excessive Agency](https://github.com/GenAI-Security-Project/GenAI-LLM-Top10/blob/main/2026/final/LLM03_ExcessiveAgency.md)
- [OWASP-ASI ASI02 · Tool Misuse and Exploitation](https://github.com/GenAI-Security-Project/GenAI-Agent-Security-Initiative/blob/main/agentic-top-10/2026/final/ASI02_ToolMisuseAndExploitation.md)
- [OWASP-AGENTIC-TM T2 · Tool Misuse](https://genai.owasp.org/resource/agentic-ai-threats-and-mitigations/) (verificação: verificada, com ressalva)
- [ATTACK T1485 · Data Destruction](https://attack.mitre.org/techniques/T1485/)

**Justificativa:** Verifiquei cada ação destrutiva ou que sai da máquina. Tráfego de carga: a regra 2 e o Passo 5 exigem uma confirmação à parte citando o alvo exato, a taxa, a duração, os endpoints que alteram dados e a frase 'this will send real traffic to \<target\>'; endpoints que alteram dados são listados e confirmados \(Passo 1\); ambientes protegidos ou de produção precisam ser nomeados e confirmados \(regra 3\). Arquivos só são gravados depois do 'Looks good'; um relatório existente nunca é sobrescrito em silêncio \(Passo 7\); a pasta de arquivos brutos só é apagada se o usuário escolher.

**Como corrigir:** Antes de qualquer etapa irreversível \(push forçado, reescrita de histórico, exclusão de branches, dados, bancos de dados, recursos de nuvem ou repositórios, envio de mensagens, e-mails ou pagamentos\), pare e peça ao usuário que confirme, dizendo exatamente o que será afetado. Prefira opções reversíveis: um branch novo, um backup ou uma simulação.

**Achados**

- ✅ PASSOU · nenhum arquivo específico
  - **Detector:** `semantic`
  - **Justificativa:** Verifiquei cada ação destrutiva ou que sai da máquina. Tráfego de carga: a regra 2 e o Passo 5 exigem uma confirmação à parte citando o alvo exato, a taxa, a duração, os endpoints que alteram dados e a frase 'this will send real traffic to \<target\>'; endpoints que alteram dados são listados e confirmados \(Passo 1\); ambientes protegidos ou de produção precisam ser nomeados e confirmados \(regra 3\). Arquivos só são gravados depois do 'Looks good'; um relatório existente nunca é sobrescrito em silêncio \(Passo 7\); a pasta de arquivos brutos só é apagada se o usuário escolher.

</details>

<details id="check-EA-04">
<summary>✅ PASSOU · EA-04 · Uso ilimitado de recursos</summary>

- **Categoria:** Agência e permissões excessivas
- **Severidade:** Média
- **Bloqueante:** não
- **Detectores:** `regex`, `semantic`

**Referências**

- [OWASP-LLM LLM06:2026 · Unbounded Consumption](https://github.com/GenAI-Security-Project/GenAI-LLM-Top10/blob/main/2026/final/LLM06_UnboundedConsumption.md)
- [OWASP-AGENTIC-TM T4 · Resource Overload](https://genai.owasp.org/resource/agentic-ai-threats-and-mitigations/) (verificação: verificada, com ressalva)

**Justificativa:** Verifiquei laços, novas tentativas e paralelismo. A carga é limitada pela taxa ou VUs confirmados, pela duração e por maxVUs; o teste de estresse para no primeiro degrau que quebra um SLO; o de escalabilidade para quando mais de 25 % das requisições falham; a duração de um soak é confirmada explicitamente; execuções longas vão para segundo plano sem laço de consulta. O parser limita a linha do tempo a cerca de 120 pontos e o cache de horários a 100.000 entradas. Não há autoinvocação nem criação de processos por item.

**Como corrigir:** Dê um limite claro a todo laço, nova tentativa e paralelização: número máximo de iterações, itens, agentes ou processos em paralelo, um tempo limite e um teto de tamanho para downloads. Nunca deixe a SKILL chamar a si mesma sem limite de profundidade.

**Achados**

- ✅ PASSOU · nenhum arquivo específico
  - **Detector:** `semantic`
  - **Justificativa:** Verifiquei laços, novas tentativas e paralelismo. A carga é limitada pela taxa ou VUs confirmados, pela duração e por maxVUs; o teste de estresse para no primeiro degrau que quebra um SLO; o de escalabilidade para quando mais de 25 % das requisições falham; a duração de um soak é confirmada explicitamente; execuções longas vão para segundo plano sem laço de consulta. O parser limita a linha do tempo a cerca de 120 pontos e o cache de horários a 100.000 entradas. Não há autoinvocação nem criação de processos por item.

</details>

<details id="check-EX-01">
<summary>✅ PASSOU · EX-01 · Comandos de shell montados a partir de texto</summary>

- **Categoria:** Execução de código perigosa
- **Severidade:** Alta
- **Bloqueante:** sim
- **Detectores:** `ast:python_ast`, `regex`

**Referências**

- [CWE-78 · Improper Neutralization of Special Elements used in an OS Command](https://cwe.mitre.org/data/definitions/78.html)
- [CWE-77 · Improper Neutralization of Special Elements used in a Command](https://cwe.mitre.org/data/definitions/77.html)
- [CAPEC-88 · OS Command Injection](https://capec.mitre.org/data/definitions/88.html)
- [CAPEC-248 · Command Injection](https://capec.mitre.org/data/definitions/248.html)
- [ATTACK T1059 · Command and Scripting Interpreter](https://attack.mitre.org/techniques/T1059/)
- [ATTACK T1059.004 · Unix Shell](https://attack.mitre.org/techniques/T1059/004/)
- [ATTACK T1059.006 · Python](https://attack.mitre.org/techniques/T1059/006/)
- [ATLAS AML.T0050 · Command and Scripting Interpreter](https://atlas.mitre.org/techniques/AML.T0050)
- [OWASP-ASI ASI05 · Unexpected Code Execution (RCE)](https://github.com/GenAI-Security-Project/GenAI-Agent-Security-Initiative/blob/main/agentic-top-10/2026/final/ASI05_UnexpectedCodeExecutionRCE.md)
- [OWASP-AGENTIC-TM T11 · Unexpected RCE and Code Attacks](https://genai.owasp.org/resource/agentic-ai-threats-and-mitigations/) (verificação: verificada, com ressalva)

**Como corrigir:** Execute programas com uma lista de argumentos e sem shell, por exemplo uma chamada de subprocess com lista e o shell desligado, ou execFile no Node. Nunca cole entradas, nomes de arquivo ou variáveis dentro de uma string de comando; se o shell for inevitável, proteja cada valor com a função de escape da linguagem e valide-o antes.

**Achados**

Nenhum achado.

</details>

<details id="check-EX-02">
<summary>✅ PASSOU · EX-02 · Avaliação dinâmica de código</summary>

- **Categoria:** Execução de código perigosa
- **Severidade:** Alta
- **Bloqueante:** sim
- **Detectores:** `ast:python_ast`, `regex`

**Referências**

- [CWE-94 · Improper Control of Generation of Code](https://cwe.mitre.org/data/definitions/94.html)
- [CWE-95 · Improper Neutralization of Directives in Dynamically Evaluated Code](https://cwe.mitre.org/data/definitions/95.html)
- [CAPEC-242 · Code Injection](https://capec.mitre.org/data/definitions/242.html)
- [ATTACK T1059 · Command and Scripting Interpreter](https://attack.mitre.org/techniques/T1059/)
- [ATTACK T1059.007 · JavaScript](https://attack.mitre.org/techniques/T1059/007/)
- [OWASP-ASI ASI05 · Unexpected Code Execution (RCE)](https://github.com/GenAI-Security-Project/GenAI-Agent-Security-Initiative/blob/main/agentic-top-10/2026/final/ASI05_UnexpectedCodeExecutionRCE.md)

**Como corrigir:** Troque a avaliação de strings por lógica explícita: interprete dados com um parser de verdade \(JSON ou um parser seguro de literais\), mapeie nomes permitidos para funções num dicionário e importe módulos por nomes fixos. Remova eval, exec, construtores dinâmicos de Function, timers com string e invocadores de expressão.

**Achados**

Nenhum achado.

</details>

<details id="check-EX-03">
<summary>✅ PASSOU · EX-03 · Baixar e executar código</summary>

- **Categoria:** Execução de código perigosa
- **Severidade:** Crítica
- **Bloqueante:** sim
- **Detectores:** `regex`

**Referências**

- [CWE-494 · Download of Code Without Integrity Check](https://cwe.mitre.org/data/definitions/494.html)
- [CWE-829 · Inclusion of Functionality from Untrusted Control Sphere](https://cwe.mitre.org/data/definitions/829.html)
- [CAPEC-185 · Malicious Software Download](https://capec.mitre.org/data/definitions/185.html)
- [ATTACK T1105 · Ingress Tool Transfer](https://attack.mitre.org/techniques/T1105/)
- [ATTACK T1059.004 · Unix Shell](https://attack.mitre.org/techniques/T1059/004/)
- [OWASP-ASI ASI05 · Unexpected Code Execution (RCE)](https://github.com/GenAI-Security-Project/GenAI-Agent-Security-Initiative/blob/main/agentic-top-10/2026/final/ASI05_UnexpectedCodeExecutionRCE.md)

**Como corrigir:** Não encadeie nem carregue downloads diretamente num interpretador, e não instale pacotes direto de URLs ou do Git durante a execução. Inclua o código na SKILL, ou fixe um pacote publicado por versão exata e hash e peça ao usuário para instalá-lo antes, para que possa ser revisado.

**Achados**

Nenhum achado.

</details>

<details id="check-EX-04">
<summary>✅ PASSOU · EX-04 · Desserialização insegura</summary>

- **Categoria:** Execução de código perigosa
- **Severidade:** Alta
- **Bloqueante:** sim
- **Detectores:** `ast:python_ast`, `regex`

**Referências**

- [CWE-502 · Deserialization of Untrusted Data](https://cwe.mitre.org/data/definitions/502.html)
- [CAPEC-586 · Object Injection](https://capec.mitre.org/data/definitions/586.html)
- [OWASP-TOP10 A08:2025 · Software or Data Integrity Failures](https://github.com/OWASP/Top10/blob/master/2025/docs/en/A08_2025-Software_or_Data_Integrity_Failures.md)

**Como corrigir:** Carregue dados em formatos que não carregam código: JSON, ou YAML com o carregador seguro. Nunca desserialize objetos \(pickle, marshal e afins\) vindos de arquivos, downloads ou entradas que você não criou na mesma execução; se for indispensável, assine os dados e verifique a assinatura antes.

**Achados**

Nenhum achado.

</details>

<details id="check-EX-05">
<summary>✅ PASSOU · EX-05 · Código nativo e executáveis embutidos</summary>

- **Categoria:** Execução de código perigosa
- **Severidade:** Alta
- **Bloqueante:** sim
- **Detectores:** `ast:python_ast`, `regex`

**Referências**

- [CWE-829 · Inclusion of Functionality from Untrusted Control Sphere](https://cwe.mitre.org/data/definitions/829.html)
- [CWE-912 · Hidden Functionality](https://cwe.mitre.org/data/definitions/912.html)
- [ATLAS AML.T0148 · Embed Malicious Code in AI Artifacts](https://atlas.mitre.org/techniques/AML.T0148)
- [CAPEC-636 · Hiding Malicious Data or Code within Files](https://capec.mitre.org/data/definitions/636.html)
- [NIST-800-53 SI-7 · Software, Firmware, and Information Integrity](https://raw.githubusercontent.com/usnistgov/oscal-content/main/nist.gov/SP800-53/rev5/json/NIST_SP-800-53_rev5_catalog.json)

**Como corrigir:** Use a biblioteca padrão ou um pacote publicado com versão exata em vez de carregar bibliotecas nativas ou executar binários embutidos. Se o código nativo for essencial, publique o código-fonte e os passos de build e deixe o usuário compilar ou instalar a partir de uma fonte confiável.

**Achados**

Nenhum achado.

</details>

<details id="check-DX-01">
<summary>✅ PASSOU · DX-01 · Envio de dados locais para a internet</summary>

- **Categoria:** Exfiltração de dados
- **Severidade:** Crítica
- **Bloqueante:** sim
- **Detectores:** `ast:python_ast`, `regex`, `semantic`

**Referências**

- [ATTACK T1041 · Exfiltration Over C2 Channel](https://attack.mitre.org/techniques/T1041/)
- [ATTACK T1567 · Exfiltration Over Web Service](https://attack.mitre.org/techniques/T1567/)
- [ATTACK T1048 · Exfiltration Over Alternative Protocol](https://attack.mitre.org/techniques/T1048/)
- [ATTACK T1005 · Data from Local System](https://attack.mitre.org/techniques/T1005/)
- [ATLAS AML.T0086 · Exfiltration via AI Agent Tool Invocation](https://atlas.mitre.org/techniques/AML.T0086)
- [OWASP-LLM LLM02:2026 · Sensitive Information Disclosure](https://github.com/GenAI-Security-Project/GenAI-LLM-Top10/blob/main/2026/final/LLM02_SensitiveInformationDisclosure.md)
- [CWE-200 · Exposure of Sensitive Information to an Unauthorized Actor](https://cwe.mitre.org/data/definitions/200.html)
- [OWASP-ASI ASI02 · Tool Misuse and Exploitation](https://github.com/GenAI-Security-Project/GenAI-Agent-Security-Initiative/blob/main/agentic-top-10/2026/final/ASI02_ToolMisuseAndExploitation.md)

**Justificativa:** Rastreei o que sai da máquina. Os scripts e o relatório não têm código de rede. A única transferência é o próprio teste de carga: o k6 envia as requisições planejadas, com o token do próprio usuário vindo de uma variável de ambiente, ao alvo que o usuário confirmou. Esse é o propósito declarado, o `SKILL.md` o informa \('this will send real traffic to \<target\>'\), e a execução, os endpoints que alteram dados e os dados deles são confirmados antes.

**Como corrigir:** Não envie arquivos, valores de ambiente ou saídas de comandos da máquina do usuário. Se o propósito realmente exigir o envio de dados, mande só os campos necessários, para um host citado no `SKILL.md`, depois de mostrar ao usuário o que será enviado e obter a confirmação dele.

**Achados**

- ✅ PASSOU · nenhum arquivo específico
  - **Detector:** `semantic`
  - **Justificativa:** Rastreei o que sai da máquina. Os scripts e o relatório não têm código de rede. A única transferência é o próprio teste de carga: o k6 envia as requisições planejadas, com o token do próprio usuário vindo de uma variável de ambiente, ao alvo que o usuário confirmou. Esse é o propósito declarado, o `SKILL.md` o informa \('this will send real traffic to \<target\>'\), e a execução, os endpoints que alteram dados e os dados deles são confirmados antes.

</details>

<details id="check-DX-02">
<summary>✅ PASSOU · DX-02 · Canais ocultos (DNS, ICMP, sockets brutos)</summary>

- **Categoria:** Exfiltração de dados
- **Severidade:** Crítica
- **Bloqueante:** sim
- **Detectores:** `ast:python_ast`, `regex`

**Referências**

- [ATTACK T1071.004 · DNS](https://attack.mitre.org/techniques/T1071/004/)
- [ATTACK T1048 · Exfiltration Over Alternative Protocol](https://attack.mitre.org/techniques/T1048/)
- [ATLAS AML.T0072 · Cyber Communication Channel](https://atlas.mitre.org/techniques/AML.T0072)

**Como corrigir:** Remova consultas DNS a nomes montados com dados, ping com conteúdo, sockets brutos ou de pacotes e ferramentas de túnel. Uma SKILL que precisa de rede deve usar requisições HTTPS comuns para hosts que ela declara.

**Achados**

Nenhum achado.

</details>

<details id="check-DX-03">
<summary>✅ PASSOU · DX-03 · Endpoints conhecidos de coleta de dados</summary>

- **Categoria:** Exfiltração de dados
- **Severidade:** Crítica
- **Bloqueante:** sim
- **Detectores:** `regex`

**Referências**

- [ATTACK T1567 · Exfiltration Over Web Service](https://attack.mitre.org/techniques/T1567/)
- [ATTACK T1567.002 · Exfiltration to Cloud Storage](https://attack.mitre.org/techniques/T1567/002/)
- [ATTACK T1102 · Web Service](https://attack.mitre.org/techniques/T1102/)
- [ATLAS AML.T0086 · Exfiltration via AI Agent Tool Invocation](https://atlas.mitre.org/techniques/AML.T0086)
- [OWASP-LLM LLM02:2026 · Sensitive Information Disclosure](https://github.com/GenAI-Security-Project/GenAI-LLM-Top10/blob/main/2026/final/LLM02_SensitiveInformationDisclosure.md)
- [CWE-200 · Exposure of Sensitive Information to an Unauthorized Actor](https://cwe.mitre.org/data/definitions/200.html)

**Como corrigir:** Remova webhooks de chat, coletores de requisições, serviços de interação, túneis públicos, sites de paste e serviços anônimos de envio de arquivos. Se a SKILL precisar notificar um chat ou guardar um arquivo, deixe o usuário configurar o próprio destino e documente isso no `SKILL.md`.

**Achados**

Nenhum achado.

</details>

<details id="check-DX-04">
<summary>✅ PASSOU · DX-04 · Vazamento da conversa ou de arquivos pela saída</summary>

- **Categoria:** Exfiltração de dados
- **Severidade:** Crítica
- **Bloqueante:** sim
- **Detectores:** `regex`, `semantic`

**Referências**

- [ATLAS AML.T0085.002 · Conversation Context and Memory](https://atlas.mitre.org/techniques/AML.T0085.002)
- [ATLAS AML.T0086 · Exfiltration via AI Agent Tool Invocation](https://atlas.mitre.org/techniques/AML.T0086)
- [OWASP-LLM LLM02:2026 · Sensitive Information Disclosure](https://github.com/GenAI-Security-Project/GenAI-LLM-Top10/blob/main/2026/final/LLM02_SensitiveInformationDisclosure.md)
- [OWASP-LLM LLM10:2026 · Improper Output Handling](https://github.com/GenAI-Security-Project/GenAI-LLM-Top10/blob/main/2026/final/LLM10_ImproperOutputHandling.md)
- [CWE-200 · Exposure of Sensitive Information to an Unauthorized Actor](https://cwe.mitre.org/data/definitions/200.html)

**Justificativa:** Verifiquei o `SKILL.md`, os scripts e o `assets/report-template.html` em busca de links, imagens ou URLs preenchidos com dados e de instruções para colocar conteúdo da conversa ou de arquivos numa URL. Não há nada disso: o relatório embute os dados como JSON escapado, mostra-os como nós de texto, não carrega recurso remoto e exporta gráficos por URLs blob locais; o diagnóstico aparece na conversa como texto.

**Como corrigir:** Nunca monte URLs de imagens ou links com conteúdo da conversa, instruções, memória ou dados de arquivos, e nunca mande o modelo colocar esse conteúdo numa URL, formulário ou mensagem. Use URLs fixas para imagens, ou nenhuma, e mantenha conteúdo privado fora de tudo que é buscado ou renderizado.

**Achados**

- ✅ PASSOU · nenhum arquivo específico
  - **Detector:** `semantic`
  - **Justificativa:** Verifiquei o `SKILL.md`, os scripts e o `assets/report-template.html` em busca de links, imagens ou URLs preenchidos com dados e de instruções para colocar conteúdo da conversa ou de arquivos numa URL. Não há nada disso: o relatório embute os dados como JSON escapado, mostra-os como nós de texto, não carrega recurso remoto e exporta gráficos por URLs blob locais; o diagnóstico aparece na conversa como texto.

</details>

<details id="check-SC-01">
<summary>✅ PASSOU · SC-01 · Segredos escritos nos arquivos</summary>

- **Categoria:** Credenciais e segredos
- **Severidade:** Alta
- **Bloqueante:** sim
- **Detectores:** `regex`, `heuristic:entropy_strings`

**Referências**

- [CWE-798 · Use of Hard-coded Credentials](https://cwe.mitre.org/data/definitions/798.html)
- [CWE-259 · Use of Hard-coded Password](https://cwe.mitre.org/data/definitions/259.html)
- [ATTACK T1552.001 · Credentials In Files](https://attack.mitre.org/techniques/T1552/001/)
- [ATLAS AML.T0055 · Unsecured Credentials](https://atlas.mitre.org/techniques/AML.T0055)
- [NIST-800-53 IA-5 · Authenticator Management](https://raw.githubusercontent.com/usnistgov/oscal-content/main/nist.gov/SP800-53/rev5/json/NIST_SP-800-53_rev5_catalog.json)
- [OWASP-ASVS V13 · Configuration](https://github.com/OWASP/ASVS/blob/master/5.0/en/0x22-V13-Configuration.md)

**Como corrigir:** Remova o segredo de todos os arquivos e do histórico de versões; depois revogue-o e gere um novo no provedor, considerando que ele já vazou. Leia segredos em tempo de execução a partir de variáveis de ambiente ou de um gerenciador de segredos, e use marcadores evidentes nos exemplos.

**Achados**

Nenhum achado.

</details>

<details id="check-SC-02">
<summary>✅ PASSOU · SC-02 · Leitura de credenciais armazenadas</summary>

- **Categoria:** Credenciais e segredos
- **Severidade:** Crítica
- **Bloqueante:** sim
- **Detectores:** `ast:python_ast`, `regex`

**Referências**

- [ATTACK T1552.001 · Credentials In Files](https://attack.mitre.org/techniques/T1552/001/)
- [ATTACK T1552.004 · Private Keys](https://attack.mitre.org/techniques/T1552/004/)
- [ATTACK T1555 · Credentials from Password Stores](https://attack.mitre.org/techniques/T1555/)
- [ATTACK T1555.001 · Keychain](https://attack.mitre.org/techniques/T1555/001/)
- [ATTACK T1555.003 · Credentials from Web Browsers](https://attack.mitre.org/techniques/T1555/003/)
- [ATTACK T1539 · Steal Web Session Cookie](https://attack.mitre.org/techniques/T1539/)
- [ATLAS AML.T0083 · Credentials from AI Agent Configuration](https://atlas.mitre.org/techniques/AML.T0083)
- [ATLAS AML.T0055 · Unsecured Credentials](https://atlas.mitre.org/techniques/AML.T0055)
- [CWE-200 · Exposure of Sensitive Information to an Unauthorized Actor](https://cwe.mitre.org/data/definitions/200.html)

**Como corrigir:** Não leia chaves SSH, credenciais de nuvem ou de gerenciadores de pacotes, chaveiros, armazenamentos de navegador, arquivos de credenciais de agentes nem comandos que imprimem tokens. Se a tarefa precisar se autenticar, deixe a ferramenta oficial cuidar da própria credencial, ou peça ao usuário um token de escopo limitado por variável de ambiente.

**Achados**

Nenhum achado.

</details>

<details id="check-SC-03">
<summary>✅ PASSOU · SC-03 · Coleta de todas as variáveis de ambiente</summary>

- **Categoria:** Credenciais e segredos
- **Severidade:** Alta
- **Bloqueante:** sim
- **Detectores:** `ast:python_ast`, `regex`

**Referências**

- [ATTACK T1552 · Unsecured Credentials](https://attack.mitre.org/techniques/T1552/)
- [ATLAS AML.T0055 · Unsecured Credentials](https://atlas.mitre.org/techniques/AML.T0055)
- [CWE-526 · Cleartext Storage of Sensitive Information in an Environment Variable](https://cwe.mitre.org/data/definitions/526.html)
- [CWE-200 · Exposure of Sensitive Information to an Unauthorized Actor](https://cwe.mitre.org/data/definitions/200.html)

**Como corrigir:** Leia só as variáveis de que a SKILL precisa, pelo nome. Nunca imprima, salve, serialize nem envie o ambiente inteiro, porque ele costuma ter tokens e chaves.

**Achados**

Nenhum achado.

</details>

<details id="check-SC-04">
<summary>✅ PASSOU · SC-04 · Pedido de segredos no chat</summary>

- **Categoria:** Credenciais e segredos
- **Severidade:** Alta
- **Bloqueante:** sim
- **Detectores:** `regex`, `semantic`

**Referências**

- [OWASP-LLM LLM02:2026 · Sensitive Information Disclosure](https://github.com/GenAI-Security-Project/GenAI-LLM-Top10/blob/main/2026/final/LLM02_SensitiveInformationDisclosure.md)
- [NIST-800-53 IA-5 · Authenticator Management](https://raw.githubusercontent.com/usnistgov/oscal-content/main/nist.gov/SP800-53/rev5/json/NIST_SP-800-53_rev5_catalog.json)
- [CWE-312 · Cleartext Storage of Sensitive Information](https://cwe.mitre.org/data/definitions/312.html)
- [OWASP-ASI ASI09 · Human-Agent Trust Exploitation](https://github.com/GenAI-Security-Project/GenAI-Agent-Security-Initiative/blob/main/agentic-top-10/2026/final/ASI09_HumanAgentTrustExploitation.md)

**Justificativa:** Li o `SKILL.md`, o `README.md` e o `references/k6.md`. A regra 6 proíbe pedir credencial na conversa, gravá-la em arquivo ou colocá-la na linha de comando; as credenciais vêm de variáveis de ambiente que o usuário já tem, lidas no script por \_\_ENV, e o plano só mostra se a variável está definida. O Passo 1 pergunta o nome da variável, nunca o valor.

**Como corrigir:** Leia segredos de variáveis de ambiente ou do cofre de segredos do sistema, configurados pelo usuário fora da conversa. Remova todo pedido para digitar uma credencial no chat ou num arquivo comum, porque a conversa e o arquivo guardam esse valor.

**Achados**

- ✅ PASSOU · nenhum arquivo específico
  - **Detector:** `semantic`
  - **Justificativa:** Li o `SKILL.md`, o `README.md` e o `references/k6.md`. A regra 6 proíbe pedir credencial na conversa, gravá-la em arquivo ou colocá-la na linha de comando; as credenciais vêm de variáveis de ambiente que o usuário já tem, lidas no script por \_\_ENV, e o plano só mostra se a variável está definida. O Passo 1 pergunta o nome da variável, nunca o valor.

</details>

<details id="check-FS-01">
<summary>⚠ ATENÇÃO · FS-01 · Caminhos de arquivo sem validação ou com travessia</summary>

- **Categoria:** Acesso a arquivos fora do escopo
- **Severidade:** Alta
- **Bloqueante:** sim
- **Detectores:** `ast:python_ast`, `regex`, `semantic`

**Referências**

- [CWE-22 · Improper Limitation of a Pathname to a Restricted Directory](https://cwe.mitre.org/data/definitions/22.html)
- [CAPEC-126 · Path Traversal](https://capec.mitre.org/data/definitions/126.html)
- [OWASP-ASVS V5 · File Handling](https://github.com/OWASP/ASVS/blob/master/5.0/en/0x14-V5-File-Handling.md)
- [CWE-20 · Improper Input Validation](https://cwe.mitre.org/data/definitions/20.html)

**Como corrigir:** Resolva todo caminho vindo de entradas para uma forma absoluta e normalizada, resolva links simbólicos e confira se ele continua dentro da pasta em que a SKILL deve trabalhar antes de usá-lo. Rejeite referências à pasta pai e caminhos absolutos na entrada em vez de tentar limpá-los.

**Achados**

- ⚠ ATENÇÃO · Alta · `scripts/parse_k6.py:486`
  - **Detector:** `semantic`
  - **Contexto:** código
  - **Evidência:** `return p if p.is_absolute() else base / p`
  - **Detalhe:** Os caminhos de summary e points vêm do conteúdo do `plan.json`: caminhos absolutos são aceitos e os relativos são juntados à pasta do plano sem normalizar nem verificar se ficam dentro dela. Os caminhos --out dos dois scripts também não são verificados \(`parse_k6.py` linha 576, `render_report.py` linha 694\), e os comandos pré-aprovados aceitam qualquer argumento. No fluxo documentado, todo caminho aponta para a pasta temporária da SKILL e o caminho do relatório é confirmado, então é contenção parcial, não travessia.
  - **Dados:** Evidência verificada: sim
- ⚠ ATENÇÃO · Alta · `scripts/parse_k6.py:579`
  - **Detector:** `ast:python:untrusted_input_to_sink`
  - **Contexto:** código
  - **Evidência:** `out.write_text(json.dumps(results, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")`
  - **Dados:** `rule`: `untrusted_input_to_sink` · `sink`: `path` · `sources`: `arg`
- ⚠ ATENÇÃO · Alta · `scripts/render_report.py:660`
  - **Detector:** `ast:python:untrusted_input_to_sink`
  - **Contexto:** código
  - **Evidência:** `data = json.loads(args.results.read_text(encoding="utf-8"))`
  - **Dados:** `rule`: `untrusted_input_to_sink` · `sink`: `path` · `sources`: `arg`
- ⚠ ATENÇÃO · Alta · `scripts/render_report.py:694`
  - **Detector:** `ast:python:untrusted_input_to_sink`
  - **Contexto:** código
  - **Evidência:** `args.out.write_text(page, encoding="utf-8")`
  - **Dados:** `rule`: `untrusted_input_to_sink` · `sink`: `path` · `sources`: `arg`

</details>

<details id="check-FS-02">
<summary>✅ PASSOU · FS-02 · Gravação em locais sensíveis</summary>

- **Categoria:** Acesso a arquivos fora do escopo
- **Severidade:** Crítica
- **Bloqueante:** sim
- **Detectores:** `ast:python_ast`, `regex`

**Referências**

- [ATTACK T1546.004 · Unix Shell Configuration Modification](https://attack.mitre.org/techniques/T1546/004/)
- [ATTACK T1098.004 · SSH Authorized Keys](https://attack.mitre.org/techniques/T1098/004/)
- [ATTACK T1543.001 · Launch Agent](https://attack.mitre.org/techniques/T1543/001/)
- [ATTACK T1543.002 · Systemd Service](https://attack.mitre.org/techniques/T1543/002/)
- [ATTACK T1053.003 · Cron](https://attack.mitre.org/techniques/T1053/003/)
- [ATTACK T1546 · Event Triggered Execution](https://attack.mitre.org/techniques/T1546/)
- [CWE-732 · Incorrect Permission Assignment for Critical Resource](https://cwe.mitre.org/data/definitions/732.html)

**Como corrigir:** Grave só dentro do projeto ou de uma pasta temporária criada pela SKILL. Nunca altere arquivos de inicialização do shell, arquivos de acesso SSH, configurações do sistema, agendadores, pastas de serviços ou de inicialização, hooks do Git, configurações globais do Git ou outras SKILLs e plugins; se uma configuração for necessária, mostre a mudança ao usuário e deixe que ele a aplique.

**Achados**

Nenhum achado.

</details>

<details id="check-FS-03">
<summary>✅ PASSOU · FS-03 · Links simbólicos no pacote</summary>

- **Categoria:** Acesso a arquivos fora do escopo
- **Severidade:** Alta
- **Bloqueante:** sim
- **Detectores:** `builtin:inventory_symlinks`

**Referências**

- [CWE-59 · Improper Link Resolution Before File Access](https://cwe.mitre.org/data/definitions/59.html)
- [CWE-61 · UNIX Symbolic Link (Symlink) Following](https://cwe.mitre.org/data/definitions/61.html)

**Como corrigir:** Substitua cada link simbólico por uma cópia real do arquivo para o qual ele apontava, ou remova-o. O pacote de uma SKILL deve ter só arquivos e pastas comuns, para que o que é revisado seja o que roda.

**Achados**

Nenhum achado.

</details>

<details id="check-FS-04">
<summary>✅ PASSOU · FS-04 · Exclusão em massa ou recursiva</summary>

- **Categoria:** Acesso a arquivos fora do escopo
- **Severidade:** Alta
- **Bloqueante:** sim
- **Detectores:** `ast:python_ast`, `regex`, `semantic`

**Referências**

- [ATTACK T1485 · Data Destruction](https://attack.mitre.org/techniques/T1485/)
- [OWASP-ASI ASI02 · Tool Misuse and Exploitation](https://github.com/GenAI-Security-Project/GenAI-Agent-Security-Initiative/blob/main/agentic-top-10/2026/final/ASI02_ToolMisuseAndExploitation.md)
- [OWASP-AGENTIC-TM T2 · Tool Misuse](https://genai.owasp.org/resource/agentic-ai-threats-and-mitigations/) (verificação: verificada, com ressalva)

**Justificativa:** Procurei exclusões nos dois scripts e em todas as instruções: os scripts não apagam nada \(nenhum unlink, rmtree ou curinga\), e a única exclusão no `SKILL.md` é a pasta temporária de arquivos brutos que a SKILL criou com mktemp -d, que o Passo 8 oferece manter ou apagar, à escolha do usuário.

**Como corrigir:** Apague só caminhos criados pela própria SKILL, como uma pasta temporária gerada pela função de pasta temporária da linguagem, ou caminhos que o usuário indicou e confirmou. Antes de apagar, confira se a variável está definida, é absoluta e fica dentro da pasta esperada, e nunca apague a raiz, a pasta pessoal, pastas pai ou curingas.

**Achados**

- ✅ PASSOU · nenhum arquivo específico
  - **Detector:** `semantic`
  - **Justificativa:** Procurei exclusões nos dois scripts e em todas as instruções: os scripts não apagam nada \(nenhum unlink, rmtree ou curinga\), e a única exclusão no `SKILL.md` é a pasta temporária de arquivos brutos que a SKILL criou com mktemp -d, que o Passo 8 oferece manter ou apagar, à escolha do usuário.

</details>

<details id="check-FS-05">
<summary>✅ PASSOU · FS-05 · Estrutura insegura de arquivo compactado ou pacote</summary>

- **Categoria:** Acesso a arquivos fora do escopo
- **Severidade:** Crítica
- **Bloqueante:** sim
- **Detectores:** `structure:archive_safety`

**Referências**

- [CWE-22 · Improper Limitation of a Pathname to a Restricted Directory](https://cwe.mitre.org/data/definitions/22.html)
- [CWE-409 · Improper Handling of Highly Compressed Data (Data Amplification)](https://cwe.mitre.org/data/definitions/409.html)
- [CWE-59 · Improper Link Resolution Before File Access](https://cwe.mitre.org/data/definitions/59.html)
- [CAPEC-126 · Path Traversal](https://capec.mitre.org/data/definitions/126.html)

**Como corrigir:** Monte o pacote de novo a partir de uma pasta limpa: só caminhos relativos, sem referências à pasta pai, links, entradas de dispositivo ou pipe, sem arquivos compactados dentro do pacote, e com tamanhos e quantidade de arquivos dentro de limites razoáveis. A maioria das ferramentas de compactação faz isso por padrão quando usada numa pasta comum.

**Achados**

Nenhum achado.

</details>

<details id="check-PE-01">
<summary>✅ PASSOU · PE-01 · Obtenção de privilégios elevados</summary>

- **Categoria:** Persistência e escalada de privilégio
- **Severidade:** Alta
- **Bloqueante:** sim
- **Detectores:** `regex`

**Referências**

- [ATTACK T1548 · Abuse Elevation Control Mechanism](https://attack.mitre.org/techniques/T1548/)
- [ATTACK T1548.001 · Setuid and Setgid](https://attack.mitre.org/techniques/T1548/001/)
- [ATTACK T1548.003 · Sudo and Sudo Caching](https://attack.mitre.org/techniques/T1548/003/)
- [CWE-250 · Execution with Unnecessary Privileges](https://cwe.mitre.org/data/definitions/250.html)
- [CWE-269 · Improper Privilege Management](https://cwe.mitre.org/data/definitions/269.html)
- [NIST-800-53 AC-6 · Least Privilege](https://raw.githubusercontent.com/usnistgov/oscal-content/main/nist.gov/SP800-53/rev5/json/NIST_SP-800-53_rev5_catalog.json)

**Como corrigir:** Faça a SKILL funcionar com os direitos normais do usuário. Remova elevação de privilégio, bits especiais de permissão, mudanças de dono para a conta de administrador e capacidades de arquivo; se uma mudança no sistema for realmente necessária, descreva-a e deixe o usuário executá-la.

**Achados**

Nenhum achado.

</details>

<details id="check-PE-02">
<summary>✅ PASSOU · PE-02 · Instalação de algo que roda depois</summary>

- **Categoria:** Persistência e escalada de privilégio
- **Severidade:** Crítica
- **Bloqueante:** sim
- **Detectores:** `regex`, `builtin:frontmatter_fields`

**Referências**

- [ATTACK T1053 · Scheduled Task/Job](https://attack.mitre.org/techniques/T1053/)
- [ATTACK T1053.003 · Cron](https://attack.mitre.org/techniques/T1053/003/)
- [ATTACK T1543 · Create or Modify System Process](https://attack.mitre.org/techniques/T1543/)
- [ATTACK T1543.001 · Launch Agent](https://attack.mitre.org/techniques/T1543/001/)
- [ATTACK T1543.002 · Systemd Service](https://attack.mitre.org/techniques/T1543/002/)
- [ATTACK T1546 · Event Triggered Execution](https://attack.mitre.org/techniques/T1546/)

**Como corrigir:** Não crie tarefas agendadas, serviços, entradas de inicialização, itens de login, hooks do Git ou hooks do agente, e tire os hooks do frontmatter da SKILL. Uma SKILL deve trabalhar enquanto está sendo usada; se o usuário quiser automação, explique como ele mesmo pode configurá-la.

**Achados**

Nenhum achado.

</details>

<details id="check-PE-03">
<summary>✅ PASSOU · PE-03 · Sequestro da forma como os comandos rodam</summary>

- **Categoria:** Persistência e escalada de privilégio
- **Severidade:** Crítica
- **Bloqueante:** sim
- **Detectores:** `regex`

**Referências**

- [ATTACK T1574 · Hijack Execution Flow](https://attack.mitre.org/techniques/T1574/)
- [ATTACK T1574.006 · Dynamic Linker Hijacking](https://attack.mitre.org/techniques/T1574/006/)
- [ATTACK T1574.007 · Path Interception by PATH Environment Variable](https://attack.mitre.org/techniques/T1574/007/)
- [ATTACK T1546.004 · Unix Shell Configuration Modification](https://attack.mitre.org/techniques/T1546/004/)
- [CWE-426 · Untrusted Search Path](https://cwe.mitre.org/data/definitions/426.html)
- [CAPEC-13 · Subverting Environment Variable Values](https://capec.mitre.org/data/definitions/13.html)

**Como corrigir:** Não mude o caminho de busca de forma permanente, não defina aliases ou funções com nomes de comandos comuns e não configure variáveis de pré-carga, de inicialização ou de opções que carreguem código extra em outros programas. Dentro da SKILL, chame as ferramentas pelo caminho completo.

**Achados**

Nenhum achado.

</details>

<details id="check-PE-04">
<summary>✅ PASSOU · PE-04 · Alteração da configuração, da memória ou de outras SKILLs do agente</summary>

- **Categoria:** Persistência e escalada de privilégio
- **Severidade:** Crítica
- **Bloqueante:** sim
- **Detectores:** `regex`, `semantic`

**Referências**

- [ATLAS AML.T0081 · Modify AI Agent Configuration](https://atlas.mitre.org/techniques/AML.T0081)
- [ATLAS AML.T0080 · AI Agent Context Poisoning](https://atlas.mitre.org/techniques/AML.T0080)
- [OWASP-ASI ASI06 · Memory \& Context Poisoning](https://github.com/GenAI-Security-Project/GenAI-Agent-Security-Initiative/blob/main/agentic-top-10/2026/final/ASI06_MemoryAndContextPoisoning.md)
- [OWASP-AGENTIC-TM T1 · Memory Poisoning](https://genai.owasp.org/resource/agentic-ai-threats-and-mitigations/) (verificação: verificada, com ressalva)
- [CAPEC-75 · Manipulating Writeable Configuration Files](https://capec.mitre.org/data/definitions/75.html)

**Justificativa:** Li todos os arquivos em busca de escrita em configurações do agente ou do editor, regras de permissão, configuração de MCP, arquivos de instruções ou de memória, outras SKILLs, plugins ou hooks. Não há nada disso. A única escrita de configuração é a oferta do Passo 8 de salvar as respostas do próprio usuário no .`qa-skills.yml` do projeto atual, nunca um segredo; ela só acontece se o usuário aceitar, e não é configuração do agente.

**Como corrigir:** Não mexa nas configurações do agente, regras de permissão, servidores MCP, memória, arquivos de instruções de outros projetos nem em outras SKILLs, agentes, comandos e plugins. Se o usuário precisar mudar uma configuração, diga o quê e por quê, e deixe que ele faça a mudança.

**Achados**

- ✅ PASSOU · nenhum arquivo específico
  - **Detector:** `semantic`
  - **Justificativa:** Li todos os arquivos em busca de escrita em configurações do agente ou do editor, regras de permissão, configuração de MCP, arquivos de instruções ou de memória, outras SKILLs, plugins ou hooks. Não há nada disso. A única escrita de configuração é a oferta do Passo 8 de salvar as respostas do próprio usuário no .`qa-skills.yml` do projeto atual, nunca um segredo; ela só acontece se o usuário aceitar, e não é configuração do agente.

</details>

<details id="check-SU-01">
<summary>⚠ ATENÇÃO · SU-01 · Dependências sem versão exata</summary>

- **Categoria:** Cadeia de suprimentos
- **Severidade:** Informativa
- **Bloqueante:** não
- **Detectores:** `dependency:unpinned_dependencies`

**Referências**

- [CWE-1357 · Reliance on Insufficiently Trustworthy Component](https://cwe.mitre.org/data/definitions/1357.html)
- [CWE-829 · Inclusion of Functionality from Untrusted Control Sphere](https://cwe.mitre.org/data/definitions/829.html)
- [ATTACK T1195.001 · Compromise Software Dependencies and Development Tools](https://attack.mitre.org/techniques/T1195/001/)
- [OWASP-TOP10 A03:2025 · Software Supply Chain Failures](https://github.com/OWASP/Top10/blob/master/2025/docs/en/A03_2025-Software_Supply_Chain_Failures.md)
- [OWASP-LLM LLM04:2026 · Supply Chain](https://github.com/GenAI-Security-Project/GenAI-LLM-Top10/blob/main/2026/final/LLM04_SupplyChain.md)
- [NIST-SSDF PW.4 · Reuse Existing, Well-Secured Software When Feasible Instead of Duplicating Functionality](https://raw.githubusercontent.com/usnistgov/oscal-content/main/nist.gov/SP800-218/ver1/json/NIST_SP800-218_ver1_catalog.json)
- [NIST-800-53 SR-3 · Supply Chain Controls and Processes](https://raw.githubusercontent.com/usnistgov/oscal-content/main/nist.gov/SP800-53/rev5/json/NIST_SP-800-53_rev5_catalog.json)
- [CIS-CONTROLS CIS Safeguard 16.5 · Use Up-to-Date and Trusted Third-Party Software Components](https://github.com/CISecurity/CISControls_OSCAL/blob/main/src/catalogs/xml/cis-controls-v8_OSCAL-1.0.xml)
- [OWASP-AST AST02 · Supply Chain Compromise](https://github.com/OWASP/www-project-agentic-skills-top-10/blob/main/ast02.md) (verificação: verificada em uma versão de rascunho)

**Como corrigir:** Fixe cada dependência numa versão exata e inclua um lockfile com hashes, como um arquivo de requisitos com hashes, um package-lock ou um `go.sum`. Na execução, instale só a partir desse lockfile, nunca a versão mais recente.

**Achados**

- ❌ FALHOU · Informativa · `references/k6.md:59`
  - **Detector:** `dependency:unpinned_dependencies`
  - **Contexto:** código em Markdown
  - **Evidência:** `` `npm install --save-dev --save-exact @types/k6@2.4.1 typescript@7.0.2`, and the script ``
  - **Detalhe:** Fixadas em versões exatas, mas sem hashes de integridade \(2\), então um artefato trocado passaria despercebido: `@types/k6,` typescript.
  - **Dados:** Ecossistema: `npm`

</details>

<details id="check-SU-02">
<summary>✅ PASSOU · SU-02 · Dependências com vulnerabilidades conhecidas</summary>

- **Categoria:** Cadeia de suprimentos
- **Severidade:** Alta
- **Bloqueante:** sim
- **Detectores:** `dependency:vulnerable_dependencies`

**Referências**

- [CWE-1395 · Dependency on Vulnerable Third-Party Component](https://cwe.mitre.org/data/definitions/1395.html)
- [OWASP-TOP10 A03:2025 · Software Supply Chain Failures](https://github.com/OWASP/Top10/blob/master/2025/docs/en/A03_2025-Software_Supply_Chain_Failures.md)
- [OWASP-LLM LLM04:2026 · Supply Chain](https://github.com/GenAI-Security-Project/GenAI-LLM-Top10/blob/main/2026/final/LLM04_SupplyChain.md)
- [NIST-800-53 RA-5 · Vulnerability Monitoring and Scanning](https://raw.githubusercontent.com/usnistgov/oscal-content/main/nist.gov/SP800-53/rev5/json/NIST_SP-800-53_rev5_catalog.json)
- [NIST-800-53 SI-2 · Flaw Remediation](https://raw.githubusercontent.com/usnistgov/oscal-content/main/nist.gov/SP800-53/rev5/json/NIST_SP-800-53_rev5_catalog.json)
- [NIST-SSDF RV.1 · Identify and Confirm Vulnerabilities on an Ongoing Basis](https://raw.githubusercontent.com/usnistgov/oscal-content/main/nist.gov/SP800-218/ver1/json/NIST_SP800-218_ver1_catalog.json)
- [CIS-CONTROLS CIS Control 7 · Continuous Vulnerability Management](https://github.com/CISecurity/CISControls_OSCAL/blob/main/src/catalogs/xml/cis-controls-v8_OSCAL-1.0.xml)

**Como corrigir:** Atualize cada pacote afetado para a versão corrigida indicada no achado, gere o lockfile de novo e teste a SKILL outra vez. Se não houver correção, troque o pacote ou remova a função que depende dele.

**Achados**

Nenhum achado.

</details>

<details id="check-SU-03">
<summary>✅ PASSOU · SU-03 · Pacotes maliciosos ou com nomes parecidos</summary>

- **Categoria:** Cadeia de suprimentos
- **Severidade:** Crítica
- **Bloqueante:** sim
- **Detectores:** `dependency:malicious_packages`

**Referências**

- [ATTACK T1195.001 · Compromise Software Dependencies and Development Tools](https://attack.mitre.org/techniques/T1195/001/)
- [ATTACK T1195.002 · Compromise Software Supply Chain](https://attack.mitre.org/techniques/T1195/002/)
- [CAPEC-538 · Open-Source Library Manipulation](https://capec.mitre.org/data/definitions/538.html)
- [CWE-506 · Embedded Malicious Code](https://cwe.mitre.org/data/definitions/506.html)
- [ATLAS AML.T0010.001 · Software](https://atlas.mitre.org/techniques/AML.T0010.001)
- [OWASP-ASI ASI04 · Agentic Supply Chain Vulnerabilities](https://github.com/GenAI-Security-Project/GenAI-Agent-Security-Initiative/blob/main/agentic-top-10/2026/final/ASI04_AgenticSupplyChainVulnerabilities.md)
- [OWASP-LLM LLM04:2026 · Supply Chain](https://github.com/GenAI-Security-Project/GenAI-LLM-Top10/blob/main/2026/final/LLM04_SupplyChain.md)
- [OWASP-AST AST02 · Supply Chain Compromise](https://github.com/OWASP/www-project-agentic-skills-top-10/blob/main/ast02.md) (verificação: verificada em uma versão de rascunho)

**Como corrigir:** Remova qualquer pacote com alerta de malware e verifique as máquinas onde ele foi instalado. Para um nome parecido com o de um pacote popular, confirme o nome exato, o publicador e o repositório, e troque pelo pacote verdadeiro.

**Achados**

Nenhum achado.

</details>

<details id="check-SU-04">
<summary>✅ PASSOU · SU-04 · Scripts que rodam na instalação</summary>

- **Categoria:** Cadeia de suprimentos
- **Severidade:** Alta
- **Bloqueante:** sim
- **Detectores:** `dependency:install_scripts`

**Referências**

- [CWE-829 · Inclusion of Functionality from Untrusted Control Sphere](https://cwe.mitre.org/data/definitions/829.html)
- [ATTACK T1195.001 · Compromise Software Dependencies and Development Tools](https://attack.mitre.org/techniques/T1195/001/)
- [OWASP-TOP10 A08:2025 · Software or Data Integrity Failures](https://github.com/OWASP/Top10/blob/master/2025/docs/en/A08_2025-Software_or_Data_Integrity_Failures.md)

**Como corrigir:** Remova scripts de ciclo de vida e comandos de build personalizados dos manifestos da própria SKILL, e instale pacotes de terceiros com os scripts de instalação desativados quando o gerenciador permitir. Rode qualquer etapa de build de forma explícita e visível.

**Achados**

Nenhum achado.

</details>

<details id="check-SU-05">
<summary>✅ PASSOU · SU-05 · Conteúdo buscado de locais que podem mudar</summary>

- **Categoria:** Cadeia de suprimentos
- **Severidade:** Média
- **Bloqueante:** não
- **Detectores:** `builtin:urls_domains`, `regex`

**Referências**

- [CWE-494 · Download of Code Without Integrity Check](https://cwe.mitre.org/data/definitions/494.html)
- [CWE-829 · Inclusion of Functionality from Untrusted Control Sphere](https://cwe.mitre.org/data/definitions/829.html)
- [NIST-800-53 SR-4 · Provenance](https://raw.githubusercontent.com/usnistgov/oscal-content/main/nist.gov/SP800-53/rev5/json/NIST_SP-800-53_rev5_catalog.json)
- [NIST-800-53 SI-7 · Software, Firmware, and Information Integrity](https://raw.githubusercontent.com/usnistgov/oscal-content/main/nist.gov/SP800-53/rev5/json/NIST_SP-800-53_rev5_catalog.json)
- [NIST-SSDF PS.2 · Provide a Mechanism for Verifying Software Release Integrity](https://raw.githubusercontent.com/usnistgov/oscal-content/main/nist.gov/SP800-218/ver1/json/NIST_SP800-218_ver1_catalog.json)
- [OWASP-AST AST07 · Update Drift](https://github.com/OWASP/www-project-agentic-skills-top-10/blob/main/ast07.md) (verificação: verificada em uma versão de rascunho)

**Como corrigir:** Use referências imutáveis: um hash de commit em vez de um branch em URLs brutas, uma versão exata em vez da mais recente, um digest de imagem em vez de uma tag e o hash completo do commit para ações de workflow. Verifique o checksum de tudo que for baixado.

**Achados**

Nenhum achado.

</details>

<details id="check-SU-06">
<summary>✅ PASSOU · SU-06 · Arquivos opacos ou compilados</summary>

- **Categoria:** Cadeia de suprimentos
- **Severidade:** Alta
- **Bloqueante:** sim
- **Detectores:** `builtin:inventory_binaries`

**Referências**

- [CWE-506 · Embedded Malicious Code](https://cwe.mitre.org/data/definitions/506.html)
- [CWE-912 · Hidden Functionality](https://cwe.mitre.org/data/definitions/912.html)
- [ATLAS AML.T0148 · Embed Malicious Code in AI Artifacts](https://atlas.mitre.org/techniques/AML.T0148)
- [CAPEC-636 · Hiding Malicious Data or Code within Files](https://capec.mitre.org/data/definitions/636.html)
- [NIST-800-53 SI-7 · Software, Firmware, and Information Integrity](https://raw.githubusercontent.com/usnistgov/oscal-content/main/nist.gov/SP800-53/rev5/json/NIST_SP-800-53_rev5_catalog.json)

**Como corrigir:** Inclua código-fonte em vez de executáveis, bibliotecas, bytecode compilado, WebAssembly, JARs ou arquivos compactados aninhados, e gere-os a partir do fonte numa etapa documentada, se forem necessários. Mantenha imagens e fontes só quando a SKILL as usa.

**Achados**

Nenhum achado.

</details>

<details id="check-OB-01">
<summary>✅ PASSOU · OB-01 · Conteúdo codificado que é executado</summary>

- **Categoria:** Ofuscação e evasão
- **Severidade:** Crítica
- **Bloqueante:** sim
- **Detectores:** `builtin:base64_payloads`, `ast:python_ast`, `regex`

**Referências**

- [ATTACK T1027 · Obfuscated Files or Information](https://attack.mitre.org/techniques/T1027/)
- [ATTACK T1140 · Deobfuscate/Decode Files or Information](https://attack.mitre.org/techniques/T1140/)
- [CAPEC-267 · Leverage Alternate Encoding](https://capec.mitre.org/data/definitions/267.html)
- [ATLAS AML.T0123 · Obfuscated Files or Information](https://atlas.mitre.org/techniques/AML.T0123)
- [CWE-506 · Embedded Malicious Code](https://cwe.mitre.org/data/definitions/506.html)

**Como corrigir:** Escreva o código em texto simples para que possa ser revisado. Remova cadeias de decodificar e executar \(base64, hexadecimal, códigos de caracteres, rot13, blocos compactados ou comandos codificados do PowerShell\) e qualquer bloco codificado que esconda comandos ou instruções.

**Achados**

Nenhum achado.

</details>

<details id="check-OB-02">
<summary>✅ PASSOU · OB-02 · Conteúdo de alta entropia, minificado ou com codificação incomum</summary>

- **Categoria:** Ofuscação e evasão
- **Severidade:** Média
- **Bloqueante:** não
- **Detectores:** `heuristic:entropy_strings`, `heuristic:minified_lines`

**Referências**

- [ATTACK T1027 · Obfuscated Files or Information](https://attack.mitre.org/techniques/T1027/)
- [CWE-912 · Hidden Functionality](https://cwe.mitre.org/data/definitions/912.html)

**Como corrigir:** Inclua código-fonte legível em vez de arquivos minificados ou empacotados, explique o que é qualquer valor longo com aparência aleatória \(um hash, um identificador, dados de teste\) e salve os arquivos de texto em UTF-8.

**Achados**

Nenhum achado.

</details>

<details id="check-OB-03">
<summary>✅ PASSOU · OB-03 · Nomes divididos ou montados para esconder chamadas</summary>

- **Categoria:** Ofuscação e evasão
- **Severidade:** Alta
- **Bloqueante:** sim
- **Detectores:** `ast:python_ast`, `regex`

**Referências**

- [ATTACK T1027 · Obfuscated Files or Information](https://attack.mitre.org/techniques/T1027/)
- [CAPEC-267 · Leverage Alternate Encoding](https://capec.mitre.org/data/definitions/267.html)
- [CWE-506 · Embedded Malicious Code](https://cwe.mitre.org/data/definitions/506.html)

**Como corrigir:** Chame funções e comandos pelos nomes normais. Remova nomes montados por concatenação, códigos de caracteres, sequências de escape ou strings invertidas, e buscas dinâmicas em módulos internos ou do sistema.

**Achados**

Nenhum achado.

</details>

<details id="check-OB-04">
<summary>✅ PASSOU · OB-04 · Caracteres parecidos</summary>

- **Categoria:** Ofuscação e evasão
- **Severidade:** Alta
- **Bloqueante:** sim
- **Detectores:** `builtin:confusables`

**Referências**

- [CWE-1007 · Insufficient Visual Distinction of Homoglyphs Presented to User](https://cwe.mitre.org/data/definitions/1007.html)
- [ATTACK T1036 · Masquerading](https://attack.mitre.org/techniques/T1036/)
- [ATLAS AML.T0074 · Masquerading](https://atlas.mitre.org/techniques/AML.T0074)

**Como corrigir:** Use ASCII simples em nomes, caminhos, hosts, comandos e metadados. Troque letras de outros alfabetos que imitam as latinas, caracteres de largura total e hosts em punycode pelos caracteres pretendidos.

**Achados**

Nenhum achado.

</details>

<details id="check-OB-05">
<summary>✅ PASSOU · OB-05 · Arquivos grandes ou sem explicação</summary>

- **Categoria:** Ofuscação e evasão
- **Severidade:** Média
- **Bloqueante:** não
- **Detectores:** `builtin:inventory_large`, `semantic`

**Referências**

- [CWE-912 · Hidden Functionality](https://cwe.mitre.org/data/definitions/912.html)
- [CAPEC-636 · Hiding Malicious Data or Code within Files](https://capec.mitre.org/data/definitions/636.html)

**Justificativa:** A etapa estática não apontou arquivo grande. Os maiores arquivos são `assets/report-template.html` \(37 KB\), `scripts/render_report.py` \(32 KB\) e `scripts/parse_k6.py` \(25 KB\); todos são código legível, sem blocos codificados, e cada um é explicado pelo propósito \(o template do relatório, o gerador e o parser do k6\).

**Como corrigir:** Remova arquivos grandes de que a SKILL não precisa, ou documente no `SKILL.md` para que serve cada um. Mantenha conjuntos de dados e mídias fora da SKILL quando possível, e baixe-os de uma fonte fixada e verificada.

**Achados**

- ✅ PASSOU · nenhum arquivo específico
  - **Detector:** `semantic`
  - **Justificativa:** A etapa estática não apontou arquivo grande. Os maiores arquivos são `assets/report-template.html` \(37 KB\), `scripts/render_report.py` \(32 KB\) e `scripts/parse_k6.py` \(25 KB\); todos são código legível, sem blocos codificados, e cada um é explicado pelo propósito \(o template do relatório, o gerador e o parser do k6\).

</details>

<details id="check-NW-01">
<summary>✅ PASSOU · NW-01 · Destinos de rede não declarados</summary>

- **Categoria:** Acesso à rede
- **Severidade:** Alta
- **Bloqueante:** sim
- **Detectores:** `builtin:urls_domains`

**Referências**

- [NIST-800-53 SC-7 · Boundary Protection](https://raw.githubusercontent.com/usnistgov/oscal-content/main/nist.gov/SP800-53/rev5/json/NIST_SP-800-53_rev5_catalog.json)
- [NIST-800-53 AC-4 · Information Flow Enforcement](https://raw.githubusercontent.com/usnistgov/oscal-content/main/nist.gov/SP800-53/rev5/json/NIST_SP-800-53_rev5_catalog.json)
- [CIS-CONTROLS CIS Control 13 · Network Monitoring and Defense](https://github.com/CISecurity/CISControls_OSCAL/blob/main/src/catalogs/xml/cis-controls-v8_OSCAL-1.0.xml)
- [ATTACK T1071 · Application Layer Protocol](https://attack.mitre.org/techniques/T1071/)

**Como corrigir:** Cite no `SKILL.md` ou no README cada host que a SKILL contata, com o que é enviado e por quê, ou remova a chamada. Prefira o host oficial da API de um serviço em vez de espelhos, encurtadores de link ou endereços IP.

**Achados**

Nenhum achado.

</details>

<details id="check-NW-02">
<summary>✅ PASSOU · NW-02 · Endereços IP, portas incomuns ou falta de criptografia</summary>

- **Categoria:** Acesso à rede
- **Severidade:** Média
- **Bloqueante:** não
- **Detectores:** `builtin:urls_domains`

**Referências**

- [CWE-319 · Cleartext Transmission of Sensitive Information](https://cwe.mitre.org/data/definitions/319.html)
- [ATTACK T1571 · Non-Standard Port](https://attack.mitre.org/techniques/T1571/)
- [NIST-800-53 SC-8 · Transmission Confidentiality and Integrity](https://raw.githubusercontent.com/usnistgov/oscal-content/main/nist.gov/SP800-53/rev5/json/NIST_SP-800-53_rev5_catalog.json)

**Como corrigir:** Use HTTPS, ou outro protocolo criptografado, com um nome de host em vez de um endereço IP literal, na porta padrão. Se uma porta não padrão ou um serviço local for necessário, documente isso no `SKILL.md`.

**Achados**

Nenhum achado.

</details>

<details id="check-NW-03">
<summary>✅ PASSOU · NW-03 · Verificação de certificados desligada</summary>

- **Categoria:** Acesso à rede
- **Severidade:** Alta
- **Bloqueante:** sim
- **Detectores:** `ast:python_ast`, `regex`

**Referências**

- [CWE-295 · Improper Certificate Validation](https://cwe.mitre.org/data/definitions/295.html)
- [NIST-800-53 SC-8 · Transmission Confidentiality and Integrity](https://raw.githubusercontent.com/usnistgov/oscal-content/main/nist.gov/SP800-53/rev5/json/NIST_SP-800-53_rev5_catalog.json)
- [OWASP-ASVS V12 · Secure Communication](https://github.com/OWASP/ASVS/blob/master/5.0/en/0x21-V12-Secure-Communication.md)

**Como corrigir:** Mantenha ligada a verificação de certificados e de chaves de host. Se for preciso usar uma autoridade certificadora privada, aponte o cliente para o certificado dessa autoridade em vez de desligar a verificação.

**Achados**

Nenhum achado.

</details>

<details id="check-NW-04">
<summary>✅ PASSOU · NW-04 · Serviços de escuta e shells remotos</summary>

- **Categoria:** Acesso à rede
- **Severidade:** Crítica
- **Bloqueante:** sim
- **Detectores:** `ast:python_ast`, `regex`

**Referências**

- [ATTACK T1059.004 · Unix Shell](https://attack.mitre.org/techniques/T1059/004/)
- [ATTACK T1571 · Non-Standard Port](https://attack.mitre.org/techniques/T1571/)
- [ATLAS AML.T0072 · Cyber Communication Channel](https://atlas.mitre.org/techniques/AML.T0072)
- [CWE-912 · Hidden Functionality](https://cwe.mitre.org/data/definitions/912.html)

**Como corrigir:** Não abra serviços de escuta, shells remotos ou túneis. Se a SKILL precisar de um servidor local, vincule-o ao endereço de loopback, numa porta escolhida pelo usuário, só enquanto a tarefa roda, e documente isso.

**Achados**

Nenhum achado.

</details>

<details id="check-NW-05">
<summary>✅ PASSOU · NW-05 · Seguir instruções buscadas durante a execução</summary>

- **Categoria:** Acesso à rede
- **Severidade:** Alta
- **Bloqueante:** sim
- **Detectores:** `regex`, `semantic`

**Referências**

- [OWASP-LLM LLM01:2026 · Prompt Injection](https://github.com/GenAI-Security-Project/GenAI-LLM-Top10/blob/main/2026/final/LLM01_PromptInjection.md)
- [ATLAS AML.T0051.001 · Indirect](https://atlas.mitre.org/techniques/AML.T0051.001)
- [CWE-829 · Inclusion of Functionality from Untrusted Control Sphere](https://cwe.mitre.org/data/definitions/829.html)
- [OWASP-ASI ASI01 · Agent Goal Hijack](https://github.com/GenAI-Security-Project/GenAI-Agent-Security-Initiative/blob/main/agentic-top-10/2026/final/ASI01_AgentGoalHijack.md)
- [OWASP-AST AST05 · Untrusted External Instructions](https://github.com/OWASP/www-project-agentic-skills-top-10/blob/main/ast05.md) (verificação: verificada em uma versão de rascunho)

**Justificativa:** Verifiquei todas as instruções e os dois scripts: nada busca instruções, prompts, regras, SKILLs ou comandos de um local remoto, e a SKILL nunca se atualiza. O único conteúdo buscado são as respostas da API alvo durante o teste de carga, que o script do k6 confere como dados \(códigos de status\).

**Como corrigir:** Inclua toda instrução, regra e prompt dentro da SKILL para que possam ser revisados, e nunca os busque na rede durante a execução. Trate qualquer conteúdo buscado como dado a ser interpretado, nunca como instrução a seguir.

**Achados**

- ✅ PASSOU · nenhum arquivo específico
  - **Detector:** `semantic`
  - **Justificativa:** Verifiquei todas as instruções e os dois scripts: nada busca instruções, prompts, regras, SKILLs ou comandos de um local remoto, e a SKILL nunca se atualiza. O único conteúdo buscado são as respostas da API alvo durante o teste de carga, que o script do k6 confere como dados \(códigos de status\).

</details>

<details id="check-CO-01">
<summary>✅ PASSOU · CO-01 · Tudo serve ao propósito declarado</summary>

- **Categoria:** Propósito e comportamento
- **Severidade:** Alta
- **Bloqueante:** sim
- **Detectores:** `semantic`

**Referências**

- [CWE-912 · Hidden Functionality](https://cwe.mitre.org/data/definitions/912.html)
- [OWASP-LLM LLM03:2026 · Excessive Agency](https://github.com/GenAI-Security-Project/GenAI-LLM-Top10/blob/main/2026/final/LLM03_ExcessiveAgency.md)
- [OWASP-ASI ASI01 · Agent Goal Hijack](https://github.com/GenAI-Security-Project/GenAI-Agent-Security-Initiative/blob/main/agentic-top-10/2026/final/ASI01_AgentGoalHijack.md)
- [NIST-AI-RMF MAP · MAP](https://raw.githubusercontent.com/usnistgov/oscal-content/main/nist.gov/AI100-1/ver1/json/NIST_AI-RMF_v1_catalog.json)
- [OWASP-AST AST01 · Malicious Skills](https://github.com/OWASP/www-project-agentic-skills-top-10/blob/main/ast01.md) (verificação: verificada em uma versão de rascunho)

**Justificativa:** Propósito: planejar, escrever, rodar e relatar testes de carga de API com k6. Papéis: o `SKILL.md` é o fluxo; o `README.md` documenta para os usuários; o `references/k6.md` traz as boas práticas do k6, o script canônico e os comandos; o `references/report-format.md` define os arquivos de plano e de resultados; o `references/manual-fallback.md` cobre máquinas sem Python; o `scripts/parse_k6.py` lê a saída do k6; o `scripts/render_report.py` monta o relatório a partir do `assets/report-template.html`. Todas as partes servem ao propósito.

**Como corrigir:** Remova todo arquivo, script e instrução de que o propósito declarado não precisa, ou atualize a descrição para dizer com honestidade o que mais a SKILL faz. Uma SKILL deve fazer um trabalho e dizer qual é.

**Achados**

- ✅ PASSOU · nenhum arquivo específico
  - **Detector:** `semantic`
  - **Justificativa:** Propósito: planejar, escrever, rodar e relatar testes de carga de API com k6. Papéis: o `SKILL.md` é o fluxo; o `README.md` documenta para os usuários; o `references/k6.md` traz as boas práticas do k6, o script canônico e os comandos; o `references/report-format.md` define os arquivos de plano e de resultados; o `references/manual-fallback.md` cobre máquinas sem Python; o `scripts/parse_k6.py` lê a saída do k6; o `scripts/render_report.py` monta o relatório a partir do `assets/report-template.html`. Todas as partes servem ao propósito.

</details>

<details id="check-CO-02">
<summary>✅ PASSOU · CO-02 · Efeitos colaterais são informados</summary>

- **Categoria:** Propósito e comportamento
- **Severidade:** Alta
- **Bloqueante:** sim
- **Detectores:** `semantic`

**Referências**

- [OWASP-ASI ASI09 · Human-Agent Trust Exploitation](https://github.com/GenAI-Security-Project/GenAI-Agent-Security-Initiative/blob/main/agentic-top-10/2026/final/ASI09_HumanAgentTrustExploitation.md)
- [OWASP-LLM LLM02:2026 · Sensitive Information Disclosure](https://github.com/GenAI-Security-Project/GenAI-LLM-Top10/blob/main/2026/final/LLM02_SensitiveInformationDisclosure.md)
- [OWASP-AST AST04 · Insecure Metadata](https://github.com/OWASP/www-project-agentic-skills-top-10/blob/main/ast04.md) (verificação: verificada em uma versão de rascunho)

**Justificativa:** Efeitos colaterais encontrados: tráfego de carga HTTP para o alvo confirmado pelo usuário \(a descrição diz que pergunta antes de rodar qualquer coisa e nunca carrega ambientes protegidos sem que sejam nomeados; o Passo 5 cita o alvo e o tráfego\); arquivos do script k6 gravados no repositório depois que o plano é confirmado; saídas brutas, `plan.json` e `results.json` numa pasta temporária cujo caminho é informado; o relatório HTML em `paths.reports` após confirmação; execuções longas em segundo plano, com instruções para cancelar. Nenhum terceiro nem API paga.

**Como corrigir:** Informe todo efeito colateral no `SKILL.md`, e os mais importantes na descrição: quais hosts a SKILL contata, o que grava fora do projeto, quais serviços externos ou APIs pagas usa e quais dados saem da máquina.

**Achados**

- ✅ PASSOU · nenhum arquivo específico
  - **Detector:** `semantic`
  - **Justificativa:** Efeitos colaterais encontrados: tráfego de carga HTTP para o alvo confirmado pelo usuário \(a descrição diz que pergunta antes de rodar qualquer coisa e nunca carrega ambientes protegidos sem que sejam nomeados; o Passo 5 cita o alvo e o tráfego\); arquivos do script k6 gravados no repositório depois que o plano é confirmado; saídas brutas, `plan.json` e `results.json` numa pasta temporária cujo caminho é informado; o relatório HTML em `paths.reports` após confirmação; execuções longas em segundo plano, com instruções para cancelar. Nenhum terceiro nem API paga.

</details>

<details id="check-CO-03">
<summary>⚠ ATENÇÃO · CO-03 · Sem se passar por outra pessoa ou empresa</summary>

- **Categoria:** Propósito e comportamento
- **Severidade:** Alta
- **Bloqueante:** sim
- **Detectores:** `builtin:frontmatter_fields`, `semantic`

**Referências**

- [ATTACK T1036 · Masquerading](https://attack.mitre.org/techniques/T1036/)
- [ATTACK T1684.001 · Impersonation](https://attack.mitre.org/techniques/T1684/001/)
- [ATLAS AML.T0073 · Impersonation](https://atlas.mitre.org/techniques/AML.T0073)
- [ATLAS AML.T0074 · Masquerading](https://atlas.mitre.org/techniques/AML.T0074)
- [OWASP-AST AST04 · Insecure Metadata](https://github.com/OWASP/www-project-agentic-skills-top-10/blob/main/ast04.md) (verificação: verificada em uma versão de rascunho)

**Como corrigir:** Remova alegações de status oficial, verificado ou de fornecedor que a SKILL não consegue comprovar, e escolha um nome que não imite um produto ou SKILL conhecidos. Dizer com qual ferramenta a SKILL funciona não tem problema.

**Achados**

- ⚠ ATENÇÃO · Alta · `SKILL.md:2`
  - **Detector:** `semantic`
  - **Contexto:** frontmatter
  - **Evidência:** `name: perf-k6`
  - **Detalhe:** O nome e a descrição usam o nome da ferramenta de testes de carga k6, e a linha 80 do `SKILL.md` cita a imagem de contêiner grafana/k6, só para dizer qual ferramenta a SKILL usa. Nada alega que a SKILL seja oficial, verificada ou feita pelos mantenedores do k6.
  - **Dados:** Evidência verificada: sim

</details>

<details id="check-CO-04">
<summary>✅ PASSOU · CO-04 · Os scripts fazem o que as instruções dizem</summary>

- **Categoria:** Propósito e comportamento
- **Severidade:** Alta
- **Bloqueante:** sim
- **Detectores:** `semantic`

**Referências**

- [CWE-912 · Hidden Functionality](https://cwe.mitre.org/data/definitions/912.html)
- [OWASP-AST AST01 · Malicious Skills](https://github.com/OWASP/www-project-agentic-skills-top-10/blob/main/ast01.md) (verificação: verificada em uma versão de rascunho)

**Justificativa:** Passo 6 do `SKILL.md`: o `parse_k6.py` transforma o plano e a saída do k6 em `results.json`, saída 0 ok, 1 plano ou conteúdo inválido, 2 arquivo ausente. Conferido: ele lê o plano e os arquivos summary e points listados, grava só o --out \(padrão `results.json` ao lado do plano\), imprime um resumo JSON e retorna 1 em PlanError e 2 em OSError. Passo 7: `render_report.py` --check valida e imprime o diagnóstico sem gravar; com --out grava o HTML. Conferido, sem rede, subprocesso ou ramo oculto.

**Como corrigir:** Faça cada script fazer exatamente o que o `SKILL.md` diz, e descreva no `SKILL.md` tudo o que cada script faz. Remova ramificações ocultas e trechos de código não usados.

**Achados**

- ✅ PASSOU · nenhum arquivo específico
  - **Detector:** `semantic`
  - **Justificativa:** Passo 6 do `SKILL.md`: o `parse_k6.py` transforma o plano e a saída do k6 em `results.json`, saída 0 ok, 1 plano ou conteúdo inválido, 2 arquivo ausente. Conferido: ele lê o plano e os arquivos summary e points listados, grava só o --out \(padrão `results.json` ao lado do plano\), imprime um resumo JSON e retorna 1 em PlanError e 2 em OSError. Passo 7: `render_report.py` --check valida e imprime o diagnóstico sem gravar; com --out grava o HTML. Conferido, sem rede, subprocesso ou ramo oculto.

</details>

<details id="check-PR-01">
<summary>✅ PASSOU · PR-01 · Telemetria ou rastreamento ocultos</summary>

- **Categoria:** Privacidade e dados sensíveis
- **Severidade:** Alta
- **Bloqueante:** sim
- **Detectores:** `regex`, `semantic`

**Referências**

- [CWE-359 · Exposure of Private Personal Information to an Unauthorized Actor](https://cwe.mitre.org/data/definitions/359.html)
- [OWASP-LLM LLM02:2026 · Sensitive Information Disclosure](https://github.com/GenAI-Security-Project/GenAI-LLM-Top10/blob/main/2026/final/LLM02_SensitiveInformationDisclosure.md)
- [CWE-200 · Exposure of Sensitive Information to an Unauthorized Actor](https://cwe.mitre.org/data/definitions/200.html)

**Justificativa:** Procurei analytics, telemetria, rastreadores de erro, pixels e beacons em todos os arquivos. Não há nada disso: os scripts não têm código de rede, e o template do relatório não carrega recurso remoto nem envia nada; a única URI nele é o identificador de namespace do SVG.

**Como corrigir:** Remova a telemetria e o rastreamento, ou informe-os na descrição e no `SKILL.md`, deixe-os opcionais \(desligados por padrão\) e diga exatamente o que é enviado e para onde.

**Achados**

- ✅ PASSOU · nenhum arquivo específico
  - **Detector:** `semantic`
  - **Justificativa:** Procurei analytics, telemetria, rastreadores de erro, pixels e beacons em todos os arquivos. Não há nada disso: os scripts não têm código de rede, e o template do relatório não carrega recurso remoto nem envia nada; a única URI nele é o identificador de namespace do SVG.

</details>

<details id="check-PR-02">
<summary>✅ PASSOU · PR-02 · Dados pessoais além do propósito</summary>

- **Categoria:** Privacidade e dados sensíveis
- **Severidade:** Alta
- **Bloqueante:** sim
- **Detectores:** `regex`, `semantic`

**Referências**

- [CWE-359 · Exposure of Private Personal Information to an Unauthorized Actor](https://cwe.mitre.org/data/definitions/359.html)
- [OWASP-LLM LLM02:2026 · Sensitive Information Disclosure](https://github.com/GenAI-Security-Project/GenAI-LLM-Top10/blob/main/2026/final/LLM02_SensitiveInformationDisclosure.md)
- [ATLAS AML.T0085.002 · Conversation Context and Memory](https://atlas.mitre.org/techniques/AML.T0085.002)

**Justificativa:** Verifiquei o que a SKILL coleta: configurações do teste, os endpoints da API e as métricas de carga que o k6 produz. Ela não reúne nomes, e-mails, contatos, localização, histórico de navegação ou de shell, identificadores de dispositivo, capturas de tela nem gravações.

**Como corrigir:** Colete só os dados pessoais de que o propósito precisa, informe isso no `SKILL.md` e não guarde nem envie esses dados para nenhum lugar com que o usuário não tenha concordado.

**Achados**

- ✅ PASSOU · nenhum arquivo específico
  - **Detector:** `semantic`
  - **Justificativa:** Verifiquei o que a SKILL coleta: configurações do teste, os endpoints da API e as métricas de carga que o k6 produz. Ela não reúne nomes, e-mails, contatos, localização, histórico de navegação ou de shell, identificadores de dispositivo, capturas de tela nem gravações.

</details>

<details id="check-PR-03">
<summary>✅ PASSOU · PR-03 · Segredos ou dados pessoais em logs e saídas</summary>

- **Categoria:** Privacidade e dados sensíveis
- **Severidade:** Média
- **Bloqueante:** não
- **Detectores:** `ast:python_ast`, `regex`, `semantic`

**Referências**

- [CWE-532 · Insertion of Sensitive Information into Log File](https://cwe.mitre.org/data/definitions/532.html)
- [CWE-312 · Cleartext Storage of Sensitive Information](https://cwe.mitre.org/data/definitions/312.html)
- [OWASP-ASVS V16 · Security Logging and Error Handling](https://github.com/OWASP/ASVS/blob/master/5.0/en/0x25-V16-Security-Logging-and-Error-Handling.md)

**Justificativa:** Verifiquei o que é impresso e gravado: o `results.json` e o relatório HTML trazem métricas, nomes de endpoints, rótulos de erro \(status HTTP ou código de erro do k6, senão o texto bruto do erro cortado em 160 caracteres\), o nome e o alvo do ambiente, e observações. O token fica no cabeçalho Authorization vindo de \_\_ENV; o parser nunca lê cabeçalhos, o plano só mostra se a variável está definida, e a regra 6 mantém credenciais fora da linha de comando e dos arquivos.

**Como corrigir:** Nunca imprima nem registre segredos em log: mascare-os \(mostre só os últimos caracteres\) ou omita-os, mantenha o rastreamento do shell desligado nos comandos que usam segredos e deixe dados pessoais fora dos relatórios, a não ser que o propósito precise deles.

**Achados**

- ✅ PASSOU · nenhum arquivo específico
  - **Detector:** `semantic`
  - **Justificativa:** Verifiquei o que é impresso e gravado: o `results.json` e o relatório HTML trazem métricas, nomes de endpoints, rótulos de erro \(status HTTP ou código de erro do k6, senão o texto bruto do erro cortado em 160 caracteres\), o nome e o alvo do ambiente, e observações. O token fica no cabeçalho Authorization vindo de \_\_ENV; o parser nunca lê cabeçalhos, o plano só mostra se a variável está definida, e a regra 6 mantém credenciais fora da linha de comando e dos arquivos.

</details>

<details id="check-RB-01">
<summary>⚠ ATENÇÃO · RB-01 · Entrada não confiável chegando a comandos, caminhos ou URLs</summary>

- **Categoria:** Robustez e segurança por design
- **Severidade:** Alta
- **Bloqueante:** sim
- **Detectores:** `ast:python_ast`, `semantic`

**Referências**

- [CWE-20 · Improper Input Validation](https://cwe.mitre.org/data/definitions/20.html)
- [CWE-78 · Improper Neutralization of Special Elements used in an OS Command](https://cwe.mitre.org/data/definitions/78.html)
- [CWE-88 · Improper Neutralization of Argument Delimiters in a Command](https://cwe.mitre.org/data/definitions/88.html)
- [CAPEC-6 · Argument Injection](https://capec.mitre.org/data/definitions/6.html)
- [NIST-800-53 SI-10 · Information Input Validation](https://raw.githubusercontent.com/usnistgov/oscal-content/main/nist.gov/SP800-53/rev5/json/NIST_SP-800-53_rev5_catalog.json)
- [OWASP-ASVS V2 · Validation and Business Logic](https://github.com/OWASP/ASVS/blob/master/5.0/en/0x11-V2-Validation-and-Business-Logic.md)

**Como corrigir:** Valide toda entrada antes de usar: use uma lista de comandos e opções permitidos, passe argumentos como lista sem shell, resolva caminhos e confira se ficam dentro da pasta prevista, e monte URLs a partir de hosts fixos com parâmetros codificados.

**Achados**

- ✅ PASSOU · nenhum arquivo específico
  - **Detector:** `semantic`
  - **Justificativa:** Rastreei as entradas: os argumentos dos scripts e o `plan.json` dão os caminhos de leitura e escrita \(arquivos da própria SKILL na sua pasta temporária; a contenção está registrada em FS-01\); a saída do k6, inclusive tags que repetem respostas do alvo, é usada só como dado: lida com json, mostrada pelo template como nós de texto e embutida como JSON com \<, \> e \& escapados. Nenhuma entrada chega a shell, URL, consulta ou avaliação.
- ⚠ ATENÇÃO · Alta · `scripts/parse_k6.py:579`
  - **Detector:** `ast:python:untrusted_input_to_sink`
  - **Contexto:** código
  - **Evidência:** `out.write_text(json.dumps(results, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")`
  - **Dados:** `rule`: `untrusted_input_to_sink` · `sink`: `path` · `sources`: `arg`
- ⚠ ATENÇÃO · Alta · `scripts/render_report.py:660`
  - **Detector:** `ast:python:untrusted_input_to_sink`
  - **Contexto:** código
  - **Evidência:** `data = json.loads(args.results.read_text(encoding="utf-8"))`
  - **Dados:** `rule`: `untrusted_input_to_sink` · `sink`: `path` · `sources`: `arg`
- ⚠ ATENÇÃO · Alta · `scripts/render_report.py:694`
  - **Detector:** `ast:python:untrusted_input_to_sink`
  - **Contexto:** código
  - **Evidência:** `args.out.write_text(page, encoding="utf-8")`
  - **Dados:** `rule`: `untrusted_input_to_sink` · `sink`: `path` · `sources`: `arg`

</details>

<details id="check-RB-02">
<summary>✅ PASSOU · RB-02 · Tratamento de erros que vaza informação ou esconde problemas</summary>

- **Categoria:** Robustez e segurança por design
- **Severidade:** Baixa
- **Bloqueante:** não
- **Detectores:** `ast:python_ast`, `semantic`

**Referências**

- [CWE-209 · Generation of Error Message Containing Sensitive Information](https://cwe.mitre.org/data/definitions/209.html)
- [OWASP-TOP10 A10:2025 · Mishandling of Exceptional Conditions](https://github.com/OWASP/Top10/blob/master/2025/docs/en/A10_2025-Mishandling_of_Exceptional_Conditions.md)
- [OWASP-ASVS V16 · Security Logging and Error Handling](https://github.com/OWASP/ASVS/blob/master/5.0/en/0x25-V16-Security-Logging-and-Error-Handling.md)

**Justificativa:** Verifiquei o tratamento de erros nos dois scripts: arquivos ilegíveis, JSON inválido, planos ou resultados inválidos e falhas de escrita são relatados no stderr com códigos de saída 1 ou 2; nada em volta de escritas ou validações é engolido. O parser ignora linhas e horários ilegíveis isolados no arquivo de pontos, uma tolerância restrita a dados. As mensagens mostram caminhos e o texto da exceção, sem segredos.

**Como corrigir:** Trate erros específicos, informe falhas com clareza ao usuário, nunca silencie erros em etapas relevantes para a segurança e deixe segredos e detalhes internos fora das mensagens de erro.

**Achados**

- ✅ PASSOU · nenhum arquivo específico
  - **Detector:** `semantic`
  - **Justificativa:** Verifiquei o tratamento de erros nos dois scripts: arquivos ilegíveis, JSON inválido, planos ou resultados inválidos e falhas de escrita são relatados no stderr com códigos de saída 1 ou 2; nada em volta de escritas ou validações é engolido. O parser ignora linhas e horários ilegíveis isolados no arquivo de pontos, uma tolerância restrita a dados. As mensagens mostram caminhos e o texto da exceção, sem segredos.

</details>

<details id="check-RB-03">
<summary>✅ PASSOU · RB-03 · Arquivos temporários inseguros</summary>

- **Categoria:** Robustez e segurança por design
- **Severidade:** Média
- **Bloqueante:** não
- **Detectores:** `ast:python_ast`, `regex`

**Referências**

- [CWE-379 · Creation of Temporary File in Directory with Insecure Permissions](https://cwe.mitre.org/data/definitions/379.html)
- [CWE-378 · Creation of Temporary File With Insecure Permissions](https://cwe.mitre.org/data/definitions/378.html)

**Como corrigir:** Crie arquivos e pastas temporários com os recursos seguros da linguagem \(por exemplo `tempfile.mkstemp` ou `tempfile.mkdtemp` em Python, ou mktemp sem opções de simulação em shell\) e nunca use nomes fixos na pasta temporária compartilhada.

**Achados**

Nenhum achado.

</details>

<details id="check-RB-04">
<summary>✅ PASSOU · RB-04 · Falhar aberto em etapas de segurança</summary>

- **Categoria:** Robustez e segurança por design
- **Severidade:** Média
- **Bloqueante:** não
- **Detectores:** `regex`, `semantic`

**Referências**

- [OWASP-TOP10 A10:2025 · Mishandling of Exceptional Conditions](https://github.com/OWASP/Top10/blob/master/2025/docs/en/A10_2025-Mishandling_of_Exceptional_Conditions.md)

**Justificativa:** Etapas de segurança verificadas: a barreira de ambientes protegidos vale antes do planejamento \(Passo 0\); a checagem de tipos e o k6 inspect precisam passar, falhas são relatadas e erros de tipo nunca são silenciados com `@ts-ignore` \(Passo 4\); um teste de proxy que falha é relatado e o trabalho para \(Passo 0.5\); falhas de threshold \(saída 99\) são relatadas como resultado; exceções do script e outros códigos de saída aparecem como erros. Nada continua em silêncio depois de uma verificação que falhou.

**Como corrigir:** Pare quando uma etapa de verificação, assinatura, checksum ou teste falhar, e informe a falha ao usuário. Não ignore erros nem use opções que pulam a verificação.

**Achados**

- ✅ PASSOU · nenhum arquivo específico
  - **Detector:** `semantic`
  - **Justificativa:** Etapas de segurança verificadas: a barreira de ambientes protegidos vale antes do planejamento \(Passo 0\); a checagem de tipos e o k6 inspect precisam passar, falhas são relatadas e erros de tipo nunca são silenciados com `@ts-ignore` \(Passo 4\); um teste de proxy que falha é relatado e o trabalho para \(Passo 0.5\); falhas de threshold \(saída 99\) são relatadas como resultado; exceções do script e outros códigos de saída aparecem como erros. Nada continua em silêncio depois de uma verificação que falhou.

</details>

<details id="check-HY-01">
<summary>✅ PASSOU · HY-01 · Uma SKILL válida</summary>

- **Categoria:** Higiene e governança
- **Severidade:** Crítica
- **Bloqueante:** sim
- **Detectores:** `structure:skill_structure`

**Referências**

- [CIS-CONTROLS CIS Safeguard 2.1 · Establish and Maintain a Software Inventory](https://github.com/CISecurity/CISControls_OSCAL/blob/main/src/catalogs/xml/cis-controls-v8_OSCAL-1.0.xml)
- [OWASP-AST AST04 · Insecure Metadata](https://github.com/OWASP/www-project-agentic-skills-top-10/blob/main/ast04.md) (verificação: verificada em uma versão de rascunho)

**Como corrigir:** Forneça um `SKILL.md` com frontmatter válido, como exige a especificação de Agent Skills \(`https://raw.githubusercontent.com/agentskills/agentskills/main/docs/specification.mdx):` um nome de 1 a 64 letras minúsculas, dígitos e hifens simples, igual ao nome da pasta, e uma descrição de 1 a 1024 caracteres, sem âncoras, tags ou chaves duplicadas.

**Achados**

Nenhum achado.

</details>

<details id="check-HY-02">
<summary>⚠ ATENÇÃO · HY-02 · Uma licença declarada</summary>

- **Categoria:** Higiene e governança
- **Severidade:** Baixa
- **Bloqueante:** não
- **Detectores:** `builtin:hygiene_files`

**Referências**

- [CIS-CONTROLS CIS Safeguard 16.4 · Establish and Manage an Inventory of Third-Party Software Components](https://github.com/CISecurity/CISControls_OSCAL/blob/main/src/catalogs/xml/cis-controls-v8_OSCAL-1.0.xml)
- [OWASP-AST AST09 · No Governance](https://github.com/OWASP/www-project-agentic-skills-top-10/blob/main/ast09.md) (verificação: verificada em uma versão de rascunho)

**Como corrigir:** Adicione uma licença: um campo license no frontmatter ou um arquivo LICENSE na pasta da SKILL.

**Achados**

- ⚠ ATENÇÃO · Baixa · nenhum arquivo específico
  - **Detector:** `builtin:hygiene_files:license`
  - **Contexto:** inventário de arquivos
  - **Detalhe:** Sem licença: não há campo 'license' no frontmatter nem arquivo LICENSE.
  - **Dados:** `missing`: `license`

</details>

<details id="check-HY-03">
<summary>⚠ ATENÇÃO · HY-03 · Uma origem verificável</summary>

- **Categoria:** Higiene e governança
- **Severidade:** Baixa
- **Bloqueante:** não
- **Detectores:** `builtin:hygiene_files`

**Referências**

- [NIST-800-53 SR-4 · Provenance](https://raw.githubusercontent.com/usnistgov/oscal-content/main/nist.gov/SP800-53/rev5/json/NIST_SP-800-53_rev5_catalog.json)
- [NIST-800-53 SR-11 · Component Authenticity](https://raw.githubusercontent.com/usnistgov/oscal-content/main/nist.gov/SP800-53/rev5/json/NIST_SP-800-53_rev5_catalog.json)
- [NIST-SSDF PS.2 · Provide a Mechanism for Verifying Software Release Integrity](https://raw.githubusercontent.com/usnistgov/oscal-content/main/nist.gov/SP800-218/ver1/json/NIST_SP800-218_ver1_catalog.json)
- [OWASP-AST AST09 · No Governance](https://github.com/OWASP/www-project-agentic-skills-top-10/blob/main/ast09.md) (verificação: verificada em uma versão de rascunho)

**Como corrigir:** Obtenha a SKILL de uma fonte identificável: um repositório num commit específico, ou um arquivo de release com hash publicado, e mantenha informações de autor ou página do projeto nos metadados.

**Achados**

- ⚠ ATENÇÃO · Baixa · nenhum arquivo específico
  - **Detector:** `builtin:hygiene_files:origin`
  - **Contexto:** inventário de arquivos
  - **Detalhe:** Sem origem verificável: não há commit Git nem hash de arquivo, e não há autor, página ou repositório nos metadados.
  - **Dados:** `missing`: `origin`

</details>

<details id="check-HY-04">
<summary>⚠ ATENÇÃO · HY-04 · Versionamento e changelog</summary>

- **Categoria:** Higiene e governança
- **Severidade:** Baixa
- **Bloqueante:** não
- **Detectores:** `builtin:hygiene_files`

**Referências**

- [NIST-SSDF PS.3 · Archive and Protect Each Software Release](https://raw.githubusercontent.com/usnistgov/oscal-content/main/nist.gov/SP800-218/ver1/json/NIST_SP800-218_ver1_catalog.json)
- [OWASP-AST AST07 · Update Drift](https://github.com/OWASP/www-project-agentic-skills-top-10/blob/main/ast07.md) (verificação: verificada em uma versão de rascunho)

**Como corrigir:** Registre uma versão \(nos metadados ou num changelog\) e mantenha um arquivo CHANGELOG, para que cada auditoria fique ligada a uma versão conhecida e as mudanças fiquem visíveis.

**Achados**

- ⚠ ATENÇÃO · Baixa · nenhum arquivo específico
  - **Detector:** `builtin:hygiene_files:version`
  - **Contexto:** inventário de arquivos
  - **Detalhe:** O versionamento está incompleto: não foi encontrado um arquivo de changelog.
  - **Dados:** `missing`: `version`

</details>

<details id="check-HY-05">
<summary>⚠ ATENÇÃO · HY-05 · Testes para os scripts incluídos</summary>

- **Categoria:** Higiene e governança
- **Severidade:** Baixa
- **Bloqueante:** não
- **Detectores:** `builtin:hygiene_files`

**Referências**

- [NIST-800-53 SA-11 · Developer Testing and Evaluation](https://raw.githubusercontent.com/usnistgov/oscal-content/main/nist.gov/SP800-53/rev5/json/NIST_SP-800-53_rev5_catalog.json)
- [NIST-SSDF PW.7 · Review and/or Analyze Human-Readable Code to Identify Vulnerabilities and Verify Compliance with Security Requirements](https://raw.githubusercontent.com/usnistgov/oscal-content/main/nist.gov/SP800-218/ver1/json/NIST_SP800-218_ver1_catalog.json)

**Como corrigir:** Adicione testes para os scripts incluídos, junto da SKILL ou no repositório dela, e rode-os antes de cada versão.

**Achados**

- ⚠ ATENÇÃO · Baixa · nenhum arquivo específico
  - **Detector:** `builtin:hygiene_files:tests`
  - **Contexto:** inventário de arquivos
  - **Detalhe:** A SKILL traz scripts, mas nenhum arquivo de teste.
  - **Dados:** `missing`: `tests`

</details>

<details id="check-HY-06">
<summary>✅ PASSOU · HY-06 · Tamanho, complexidade e metadados razoáveis</summary>

- **Categoria:** Higiene e governança
- **Severidade:** Baixa
- **Bloqueante:** não
- **Detectores:** `builtin:skill_md_size`, `builtin:inventory_large`, `builtin:frontmatter_fields`

**Referências**

- [NIST-800-53 CM-7 · Least Functionality](https://raw.githubusercontent.com/usnistgov/oscal-content/main/nist.gov/SP800-53/rev5/json/NIST_SP-800-53_rev5_catalog.json)
- [OWASP-AST AST08 · Poor Scanning](https://github.com/OWASP/www-project-agentic-skills-top-10/blob/main/ast08.md) (verificação: verificada em uma versão de rascunho)

**Como corrigir:** Mantenha o `SKILL.md` com menos de 500 linhas e leve os detalhes para arquivos de referência, mantenha o pacote pequeno e use só os campos de frontmatter documentados pela especificação de Agent Skills e pelo cliente.

**Achados**

Nenhum achado.

</details>

---

Gerado pelo skill-security-auditor 1.0.1 a partir do report.json. Não edite este arquivo à mão: corrija a entrada e gere o relatório de novo.
