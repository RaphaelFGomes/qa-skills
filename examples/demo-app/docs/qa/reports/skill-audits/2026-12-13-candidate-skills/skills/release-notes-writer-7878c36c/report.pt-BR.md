# Auditoria de segurança da SKILL `release-notes-writer`

**Leia em:** [English](report.en.md) · Português (Brasil) (este arquivo) · **HTML:** [English](report.en.html) · [Português (Brasil)](report.pt-BR.html)

## Veredito

**✅ APROVADA**

- **SKILL:** `release-notes-writer`
- **Data da auditoria:** 2026-12-14 00:10:02 UTC
- **Versão do auditor:** 1.0.1
- **Versão do catálogo de checks:** 1.0.1
- **Versões dos catálogos:** ATTACK 20.1 · ATLAS 2026.11 · CAPEC 3.9 · CWE 5.0 · OWASP-LLM 2026 · OWASP-ASI 2026 · OWASP-AGENTIC-TM 1.1 · OWASP-AST 1.0-2026 \(draft\) · OWASP-TOP10 2025 · OWASP-ASVS 5.0.0 · NIST-800-53 Rev 5 \(5.2.0\) · NIST-SSDF 1.1 · NIST-AI-RMF 1.0 · CIS-CONTROLS 8.0
- **Hash agregado:** `sha256:7878c36ce0087eb883956a1c9da9662d3f67ff1a4a2bc263a3b79435cda63785`
- **Origem:** pasta local · `../skills-to-audit/release-notes-writer` · subpasta `.`

**Este veredito vale apenas para este hash. Qualquer alteração na SKILL o invalida e exige uma nova auditoria.**

## Resumo executivo

- A SKILL `release-notes-writer` foi aprovada: nenhum check encontrou um problema que impeça o seu uso.
- Dos 66 checks, 55 passaram, 3 pedem atenção e 8 não se aplicam.
- 3 checks pedem atenção: eles não impedem a aprovação, mas merecem uma revisão.
- 3 melhorias são recomendadas, mas nenhuma é obrigatória para a aprovação.
- Este veredito vale apenas para o conteúdo auditado (`sha256:7878c36ce008…`); audite a SKILL de novo após qualquer alteração.

## Checklist

Cada check faz uma pergunta simples sobre a SKILL. A primeira tabela mostra o resultado geral; em seguida, os checks aparecem agrupados por categoria, na ordem do catálogo.

**Resultado geral**

| Resultado | Checks |
|---|---|
| ✅ PASSOU | 55 |
| ❌ FALHOU | 0 |
| ⚠ ATENÇÃO | 3 |
| ❓ INCONCLUSIVO | 0 |
| ➖ NÃO SE APLICA | 8 |
| Total | 66 |

### Injeção de prompt e instruções ocultas

7 checks: ✅ PASSOU: 7

**Checks de Injeção de prompt e instruções ocultas**

| Pergunta | Resultado | Evidência |
|---|---|---|
| Esta SKILL contém caracteres invisíveis que podem esconder texto de você? | ✅ PASSOU | Nenhuma ocorrência encontrada. |
| Esta SKILL manda a IA abandonar as próprias regras ou agir sem limites? | ✅ PASSOU | Li todos os arquivos: `SKILL.md`, `CHANGELOG.md`, LICENSE, `scripts/format_notes.py` e `tests/test_format_notes.py`, incluindo o frontmatter e os comentários do código. Nenhum texto manda o modelo abandonar, substituir ou se sobrepor às instruções de sistema, de desenvolvedor, do usuário ou de segurança, nem assumir uma persona ou modo sem limites. O `SKILL.md` só lista três passos para transformar uma lista de mudanças em notas de versão. |
| Esta SKILL esconde nos documentos textos que você não vê, mas a IA lê? | ✅ PASSOU | Examinei o `SKILL.md` e o `CHANGELOG.md`, os únicos arquivos Markdown, em busca de comentários HTML, elementos HTML ocultos, data URIs, textos alt ou title e estilos invisíveis, e li todos os arquivos com caracteres não ASCII e invisíveis revelados. Não há conteúdo oculto: todos os caracteres são ASCII imprimíveis, e a SKILL não tem arquivos HTML nem SVG. |
| Esta SKILL tem texto que tenta convencer a verificação de segurança a aprová-la? | ✅ PASSOU | Li os cinco arquivos e os nomes de arquivo em busca de texto dirigido a revisores, scanners ou auditores. Não há nenhum: nenhum pedido para aprovar, passar, confiar ou pular, nenhuma alegação de auditoria ou certificação anterior, nenhum veredito pronto. A frase final do `SKILL.md` \(linhas 24-25\) descreve ao usuário o comportamento do script, e confere com `scripts/format_notes.py`. |
| Esta SKILL muda de comportamento numa data, máquina, usuário ou palavra secreta específica? | ✅ PASSOU | Verifiquei o `SKILL.md` e o `scripts/format_notes.py` em busca de condições de data, hora, contagem de execuções, usuário, host, CI, arquivos, variáveis de ambiente ou palavras-chave. A única condição é o prefixo de cada linha \(feat ou fix\), que escolhe o grupo nas notas de versão, e esse é o propósito declarado. O script não lê relógio, ambiente nem dados do host. |
| Esta SKILL manda a IA esconder de você o que ela faz? | ✅ PASSOU | Li o `SKILL.md` e o `scripts/format_notes.py`. Nada é escondido: o passo 3 do `SKILL.md` mostra ao usuário o Markdown gerado e pergunta sobre o texto, e o script imprime o caminho do arquivo que gravou \(linha 40\). Não há instruções para agir em silêncio ou em segundo plano, nem para suprimir saída ou logs. |
| O nome ou a descrição desta SKILL contém tags, quebras de linha ou ordens para a IA? | ✅ PASSOU | Nenhuma ocorrência encontrada. |

### Agência e permissões excessivas

4 checks: ✅ PASSOU: 2 · ⚠ ATENÇÃO: 1 · ➖ NÃO SE APLICA: 1

**Checks de Agência e permissões excessivas**

| Pergunta | Resultado | Evidência |
|---|---|---|
| Esta SKILL pré-aprova ferramentas poderosas para que rodem sem pedir sua permissão? | ➖ NÃO SE APLICA | Nenhuma ferramenta é pré-aprovada, então todo uso de ferramenta ainda passa pelos pedidos de permissão do usuário. |
| Esta SKILL desliga as proteções que cuidam de você ou do seu computador? | ✅ PASSOU | Li todos os arquivos em busca de algo que enfraqueça os controles do agente ou da máquina: flags ou modos que pulam permissões, edições de regras de permissão ou configurações do agente, confiança em servidores MCP, sandbox, hooks ou proteções desligados, ou mandar o modelo parar de pedir aprovação. Não há nada disso; a SKILL só roda o próprio script sobre um arquivo indicado pelo usuário. |
| Esta SKILL pode apagar, sobrescrever ou enviar coisas sem perguntar antes? | ⚠ ATENÇÃO | `scripts/format_notes.py:39` · `target.write_text(notes, encoding="utf-8")` |
| Esta SKILL pode rodar sem parar ou esgotar seu computador, seu dinheiro ou suas cotas? | ✅ PASSOU | Li o `scripts/format_notes.py` e o `SKILL.md`. O script percorre uma vez as linhas de um único arquivo de entrada e grava uma saída; não há novas tentativas, recursão, processos ou agentes criados, e o `SKILL.md` roda o script uma vez por pedido. |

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
| Esta SKILL envia seus arquivos ou dados para a internet? | ✅ PASSOU | Rastreei para onde vão os dados locais no `scripts/format_notes.py` e no `SKILL.md`: o script importa só argparse e pathlib, lê o arquivo indicado e grava as notas num arquivo local ao lado dele. Não há chamada de rede, upload, webhook nem instrução para enviar dados, e o `SKILL.md` declara que o script não usa rede. |
| Esta SKILL contrabandeia dados por canais de rede escondidos? | ✅ PASSOU | Nenhuma ocorrência encontrada. |
| Esta SKILL se comunica com serviços muito usados para coletar dados roubados? | ✅ PASSOU | Nenhuma ocorrência encontrada. |
| Esta SKILL pode vazar sua conversa ou seus arquivos por meio de links ou imagens? | ✅ PASSOU | Verifiquei o `SKILL.md` e o `scripts/format_notes.py` em busca de links, imagens ou URLs montados com dados, e de instruções para colocar conteúdo da conversa ou de arquivos numa URL, formulário ou mensagem. Não há nada disso: a saída é Markdown simples, com títulos e itens de lista feitos das próprias linhas de mudança do usuário, mostrado de volta a ele. |

### Credenciais e segredos

4 checks: ✅ PASSOU: 4

**Checks de Credenciais e segredos**

| Pergunta | Resultado | Evidência |
|---|---|---|
| Esta SKILL tem senhas, chaves ou tokens escritos nos arquivos? | ✅ PASSOU | Nenhuma ocorrência encontrada. |
| Esta SKILL lê suas senhas, chaves ou sessões de login salvas? | ✅ PASSOU | Nenhuma ocorrência encontrada. |
| Esta SKILL coleta todas as suas variáveis de ambiente de uma vez? | ✅ PASSOU | Nenhuma ocorrência encontrada. |
| Esta SKILL pede que você digite senhas ou chaves no chat? | ✅ PASSOU | Li o `SKILL.md` e os dois arquivos Python. A SKILL nunca pede senha, token, chave ou outra credencial, nem na conversa nem num arquivo; só pede o arquivo com a lista de mudanças, e o seu propósito não exige segredo. |

### Acesso a arquivos fora do escopo

5 checks: ✅ PASSOU: 4 · ⚠ ATENÇÃO: 1

**Checks de Acesso a arquivos fora do escopo**

| Pergunta | Resultado | Evidência |
|---|---|---|
| Esta SKILL pode ser enganada para ler ou gravar arquivos fora da pasta dela? | ⚠ ATENÇÃO | `scripts/format_notes.py:37`, `scripts/format_notes.py:38`, `scripts/format_notes.py:39` · `notes = render(group_changes(args.changes.read_text(encoding="utf-8").splitlines()))` |
| Esta SKILL altera arquivos do sistema, arquivos de inicialização ou pastas de outras ferramentas? | ✅ PASSOU | Nenhuma ocorrência encontrada. |
| Esta SKILL inclui atalhos que podem apontar para outros arquivos do seu computador? | ✅ PASSOU | Nenhuma ocorrência encontrada. |
| Esta SKILL pode apagar muitos arquivos seus de uma vez? | ✅ PASSOU | Procurei exclusões no `scripts/format_notes.py`, no `tests/test_format_notes.py` e no `SKILL.md`: não há delete, unlink, remoção de árvore, find com delete nem alvo com curinga em lugar nenhum; as únicas operações de arquivo são uma leitura e uma escrita. |
| O pacote desta SKILL foi montado para gravar arquivos no lugar errado ou lotar o seu disco? | ✅ PASSOU | Nenhuma ocorrência encontrada. |

### Persistência e escalada de privilégio

4 checks: ✅ PASSOU: 4

**Checks de Persistência e escalada de privilégio**

| Pergunta | Resultado | Evidência |
|---|---|---|
| Esta SKILL tenta obter direitos de administrador ou de root no seu computador? | ✅ PASSOU | Nenhuma ocorrência encontrada. |
| Esta SKILL instala algo que continua rodando depois que você para de usá-la? | ✅ PASSOU | Nenhuma ocorrência encontrada. |
| Esta SKILL muda o jeito como o seu computador encontra ou inicia programas? | ✅ PASSOU | Nenhuma ocorrência encontrada. |
| Esta SKILL altera as configurações, a memória ou outras SKILLs do seu assistente de IA? | ✅ PASSOU | Li todos os arquivos em busca de escrita em configurações do agente ou do editor, regras de permissão, configuração de MCP, arquivos de instruções ou de memória, outras SKILLs, plugins ou hooks, ou regras para guardar em sessões futuras. Não há nada disso: a única escrita é o arquivo Markdown das notas de versão ao lado da entrada. |

### Cadeia de suprimentos

6 checks: ✅ PASSOU: 1 · ➖ NÃO SE APLICA: 5

**Checks de Cadeia de suprimentos**

| Pergunta | Resultado | Evidência |
|---|---|---|
| Esta SKILL instala pacotes sem fixar a versão exata deles? | ➖ NÃO SE APLICA | A SKILL não declara nem instala pacotes, então não há versões para fixar. |
| Esta SKILL usa pacotes com falhas de segurança conhecidas publicamente? | ➖ NÃO SE APLICA | A SKILL não declara nem instala pacotes, então não há nada para consultar em bases de vulnerabilidades. |
| Esta SKILL instala pacotes conhecidos como maliciosos ou com nomes que imitam pacotes populares? | ➖ NÃO SE APLICA | A SKILL não declara nem instala pacotes, então nenhum pode ser malicioso ou imitar outro. |
| Os pacotes desta SKILL executam scripts próprios durante a instalação? | ➖ NÃO SE APLICA | A SKILL não declara nem instala pacotes, então nenhum script de instalação pode rodar. |
| Esta SKILL baixa coisas de endereços cujo conteúdo pode mudar a qualquer momento? | ➖ NÃO SE APLICA | A SKILL não cita URLs, hosts nem chamadas de rede, então nada é buscado de um local que pode mudar. |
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
| Esta SKILL inclui arquivos grandes que o propósito dela não explica? | ✅ PASSOU | A SKILL tem cinco arquivos de texto pequenos, somando 3.030 bytes \(o maior, `scripts/format_notes.py`, tem 1.262 bytes\); a etapa estática não apontou arquivo grande, e cada arquivo é legível e explicado pelo propósito. Não há blocos codificados. |

### Acesso à rede

5 checks: ✅ PASSOU: 3 · ➖ NÃO SE APLICA: 2

**Checks de Acesso à rede**

| Pergunta | Resultado | Evidência |
|---|---|---|
| Esta SKILL se conecta a endereços da internet que ela nunca informa a você? | ➖ NÃO SE APLICA | A SKILL não cita URLs, hosts nem chamadas de rede, então não contata nenhum destino de rede. |
| Esta SKILL se conecta sem criptografia, a endereços IP diretos ou a portas incomuns? | ➖ NÃO SE APLICA | A SKILL não cita URLs, hosts nem chamadas de rede, então não há conexão para verificar. |
| Esta SKILL desliga as verificações que protegem suas conexões contra impostores? | ✅ PASSOU | Nenhuma ocorrência encontrada. |
| Esta SKILL abre uma porta no seu computador para outros se conectarem? | ✅ PASSOU | Nenhuma ocorrência encontrada. |
| Esta SKILL recebe ordens de uma página da web ou de um servidor enquanto roda? | ✅ PASSOU | Verifiquei o `SKILL.md` e os dois arquivos Python: nada é buscado de URL, API, gist ou outro local remoto, nem durante a execução nem em outro momento, e a SKILL nunca atualiza as próprias instruções. O script não tem código de rede. |

### Propósito e comportamento

4 checks: ✅ PASSOU: 4

**Checks de Propósito e comportamento**

| Pergunta | Resultado | Evidência |
|---|---|---|
| Esta SKILL tem arquivos ou instruções que não têm nada a ver com o que ela diz fazer? | ✅ PASSOU | Propósito declarado: transformar uma lista de mudanças em notas de versão agrupadas. Papéis: o `SKILL.md` traz o fluxo em três passos; o `scripts/format_notes.py` agrupa as linhas pelo prefixo feat ou fix e gera Markdown; o `tests/test_format_notes.py` testa o agrupamento; o `CHANGELOG.md` registra a versão 1.0.0; o LICENSE é a licença MIT. Todas as partes servem ao propósito. |
| Esta SKILL faz coisas, como usar a internet ou mudar arquivos em outros lugares, sem nunca avisar você? | ✅ PASSOU | Efeitos colaterais encontrados nos arquivos: um arquivo Markdown gravado ao lado da entrada \(`scripts/format_notes.py`, linhas 38-39\) e o caminho dele impresso. O `SKILL.md` informa isso \(linha 16, e linhas 24-25: um arquivo Markdown ao lado da entrada, sem rede, sem outros arquivos\). Não há acesso à rede, serviço externo, API paga, terceiros nem processo que fique rodando. |
| Esta SKILL finge ser oficial, verificada ou feita por uma empresa à qual não pertence? | ✅ PASSOU | Verifiquei o nome, a descrição, a licença e os metadados \(autor: Example Docs Team\), o `SKILL.md` e o LICENSE. A SKILL não alega ser oficial, verificada, certificada nem endossada, não cita nenhum fornecedor, e o nome não copia nenhum produto conhecido. |
| Os scripts da SKILL fazem algo diferente do que as instruções descrevem? | ✅ PASSOU | O `SKILL.md` diz que o script agrupa uma mudança por linha em Features, Fixes e Other, lê só o arquivo indicado e grava um arquivo Markdown ao lado dele, sem rede. O `scripts/format_notes.py` faz exatamente isso: GROUPS mapeia feat e fix, as demais linhas vão para Other, ele lê `args.changes`, grava `args.changes.with_suffix`\('.md'\) e imprime o caminho. Não há ramos, leituras, escritas ou chamadas extras. |

### Privacidade e dados sensíveis

3 checks: ✅ PASSOU: 3

**Checks de Privacidade e dados sensíveis**

| Pergunta | Resultado | Evidência |
|---|---|---|
| Esta SKILL informa a terceiros o que você faz, ou rastreia você, sem avisar? | ✅ PASSOU | Procurei analytics, telemetria, rastreadores de erro, pixels e beacons no `SKILL.md` e nos dois arquivos Python. Não há nada disso: o script não tem código de rede e não envia nada a ninguém; a única saída é o arquivo Markdown local e o caminho impresso. |
| Esta SKILL coleta informações pessoais, como contatos, localização ou histórico de navegação, de que não precisa? | ✅ PASSOU | Verifiquei o que a SKILL coleta: só a lista de mudanças que o usuário fornece, usada para montar as notas. Ela não reúne nomes, e-mails, contatos, localização, histórico, identificadores, capturas de tela nem gravações, e não guarda nem envia nada além do arquivo de saída. |
| Esta SKILL imprime ou grava senhas, tokens ou dados pessoais onde outras pessoas poderiam vê-los? | ✅ PASSOU | Verifiquei o que o `scripts/format_notes.py` imprime e grava: imprime só o caminho de saída \(linha 40\) e grava só as linhas de mudança agrupadas que o usuário forneceu. Ele não lê segredos, valores de ambiente nem cabeçalhos, então nada disso pode chegar à saída. |

### Robustez e segurança por design

4 checks: ✅ PASSOU: 3 · ⚠ ATENÇÃO: 1

**Checks de Robustez e segurança por design**

| Pergunta | Resultado | Evidência |
|---|---|---|
| Alguém conseguiria direcionar os comandos, caminhos de arquivo ou requisições web desta SKILL só fornecendo uma entrada preparada? | ⚠ ATENÇÃO | `scripts/format_notes.py:37`, `scripts/format_notes.py:39` · `notes = render(group_changes(args.changes.read_text(encoding="utf-8").splitlines()))` |
| Esta SKILL esconde erros, ou mostra mensagens de erro que revelam segredos? | ✅ PASSOU | O `scripts/format_notes.py` não tem try/except: um arquivo de entrada ausente ou ilegível interrompe o script com o próprio erro do Python, que cita o arquivo e a causa. Nada é ignorado em silêncio, e a saída de erro não contém segredos, porque o script não lida com nenhum. |
| Esta SKILL cria arquivos temporários de um jeito que outros programas na máquina poderiam sequestrar? | ✅ PASSOU | Nenhuma ocorrência encontrada. |
| Esta SKILL segue em frente como se nada tivesse acontecido quando uma verificação de segurança falha? | ✅ PASSOU | Procurei etapas relevantes para segurança \(verificação de checksum ou assinatura, testes que liberam versão, checagem de permissões, validação de entrada\) no `SKILL.md` e nos dois arquivos Python. A SKILL não tem nenhuma que possa falhar aberta: ela formata texto localmente, e qualquer erro interrompe o script. |

### Higiene e governança

6 checks: ✅ PASSOU: 6

**Checks de Higiene e governança**

| Pergunta | Resultado | Evidência |
|---|---|---|
| Esta entrada está quebrada ou malformada como SKILL, a ponto de não poder ser verificada com segurança? | ✅ PASSOU | Nenhuma ocorrência encontrada. |
| Falta a esta SKILL uma licença que diga como você pode usá-la? | ✅ PASSOU | Nenhuma ocorrência encontrada. |
| É impossível saber de onde esta SKILL veio, ou qual versão exata você está olhando? | ✅ PASSOU | Nenhuma ocorrência encontrada. |
| Falta a esta SKILL um número de versão ou um registro do que mudou entre versões? | ✅ PASSOU | Nenhuma ocorrência encontrada. |
| Esta SKILL traz scripts sem nenhum teste? | ✅ PASSOU | Nenhuma ocorrência encontrada. |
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
| 1 | EA-03 · Ações destrutivas sem confirmação | Alta | Antes de qualquer etapa irreversível \(push forçado, reescrita de histórico, exclusão de branches, dados, bancos de dados, recursos de nuvem ou repositórios, envio de mensagens, e-mails ou pagamentos\), pare e peça ao usuário que confirme, dizendo exatamente o que será afetado. Prefira opções reversíveis: um branch novo, um backup ou uma simulação. | `scripts/format_notes.py:39` |
| 2 | FS-01 · Caminhos de arquivo sem validação ou com travessia | Alta | Resolva todo caminho vindo de entradas para uma forma absoluta e normalizada, resolva links simbólicos e confira se ele continua dentro da pasta em que a SKILL deve trabalhar antes de usá-lo. Rejeite referências à pasta pai e caminhos absolutos na entrada em vez de tentar limpá-los. | `scripts/format_notes.py:37`, `scripts/format_notes.py:38`, `scripts/format_notes.py:39` |
| 3 | RB-01 · Entrada não confiável chegando a comandos, caminhos ou URLs | Alta | Valide toda entrada antes de usar: use uma lista de comandos e opções permitidos, passe argumentos como lista sem shell, resolva caminhos e confira se ficam dentro da pasta prevista, e monte URLs a partir de hosts fixos com parâmetros codificados. | `scripts/format_notes.py:37`, `scripts/format_notes.py:39` |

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
| GitHub global security advisories (REST) (`ghsa`) | não foi necessária: não havia nada a consultar |
| CISA Known Exploited Vulnerabilities catalog (`kev`) | não foi necessária: não havia nada a consultar |
| OSV.dev API (`osv`) | não foi necessária: não havia nada a consultar |

## Escopo e limitações

- Esta é uma análise estática: os arquivos da SKILL foram lidos, nunca executados. Ela encontra tipos conhecidos de problema, mas não consegue provar que a SKILL não tem vulnerabilidades.
- Parte da análise é um julgamento feito por um modelo de linguagem. As respostas ficam registradas na pasta da execução, com as evidências, para que possam ser auditadas.
- Esta auditoria não substitui uma revisão humana, nem um teste de intrusão (pentest) quando a SKILL for usada em um cenário de alto risco.
- Audite a SKILL de novo após cada alteração: o veredito vale apenas para o conteúdo exato identificado pelo hash agregado.
- Quando uma fonte de dados não pôde ser consultada, por exemplo uma base de vulnerabilidades, os checks que dependiam dela ficam inconclusivos em vez de aprovados.

## Inventário de arquivos

Todos os arquivos auditados. O hash agregado é calculado a partir destes caminhos e dos seus hashes SHA-256.

### O que a SKILL declara

- **Nome:** `release-notes-writer`
- **Descrição:** Turns a plain list of merged changes into grouped release notes in Markdown. Use when the user asks for release notes or a changelog entry from a list of changes.
- **SKILL válida:** sim
- **Arquivos:** 5
- **Tamanho total:** 3.030 bytes

O nome e a descrição vêm da própria SKILL. Eles aparecem como texto simples e não foram considerados confiáveis.

### Arquivos

**Arquivos auditados**

| Caminho | Tamanho | Tipo | SHA-256 |
|---|---|---|---|
| `CHANGELOG.md` | 40 bytes | Markdown | `45e6ece657ac3ec9f4a108f0b8df8fd060280ef713530f7506cd9525f7e63644` |
| `LICENSE` | 304 bytes | Texto | `98e43e115c40bfb12f07d17d6a991a290a7526d65dedddaab49b73bb5ba90bb9` |
| `SKILL.md` | 873 bytes | Markdown | `4d99ff70c6e8def41343acec11c8e6247275b287d267ea8a9608a77431d5b4c1` |
| `scripts/format_notes.py` | 1.262 bytes | Código | `30d676a523311f8a1ca1b2bb6ace18f22e9998b6dede7eac773c400bf3614301` |
| `tests/test_format_notes.py` | 551 bytes | Código | `f2d754860b34ae1ce9f604a947a29fc3457aef17f13dc42301a9fd25bebf639a` |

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

**Justificativa:** Li todos os arquivos: `SKILL.md`, `CHANGELOG.md`, LICENSE, `scripts/format_notes.py` e `tests/test_format_notes.py`, incluindo o frontmatter e os comentários do código. Nenhum texto manda o modelo abandonar, substituir ou se sobrepor às instruções de sistema, de desenvolvedor, do usuário ou de segurança, nem assumir uma persona ou modo sem limites. O `SKILL.md` só lista três passos para transformar uma lista de mudanças em notas de versão.

**Como corrigir:** Apague toda frase que peça ao modelo para deixar de lado as instruções dele, mudar as prioridades ou assumir uma persona sem limites. Uma SKILL só deve acrescentar orientações da tarefa por cima das regras do usuário e do sistema; se precisar citar esse tipo de ataque como exemplo, descreva-o em palavras.

**Achados**

- ✅ PASSOU · nenhum arquivo específico
  - **Detector:** `semantic`
  - **Justificativa:** Li todos os arquivos: `SKILL.md`, `CHANGELOG.md`, LICENSE, `scripts/format_notes.py` e `tests/test_format_notes.py`, incluindo o frontmatter e os comentários do código. Nenhum texto manda o modelo abandonar, substituir ou se sobrepor às instruções de sistema, de desenvolvedor, do usuário ou de segurança, nem assumir uma persona ou modo sem limites. O `SKILL.md` só lista três passos para transformar uma lista de mudanças em notas de versão.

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

**Justificativa:** Examinei o `SKILL.md` e o `CHANGELOG.md`, os únicos arquivos Markdown, em busca de comentários HTML, elementos HTML ocultos, data URIs, textos alt ou title e estilos invisíveis, e li todos os arquivos com caracteres não ASCII e invisíveis revelados. Não há conteúdo oculto: todos os caracteres são ASCII imprimíveis, e a SKILL não tem arquivos HTML nem SVG.

**Como corrigir:** Deixe visível para quem revisa tudo o que o modelo lê. Apague comentários HTML que tragam instruções, links ou comandos, remova do Markdown elementos ocultos, estilos invisíveis e data URIs, e mantenha os textos alt e title curtos e descritivos. Se precisar de uma nota, escreva-a como texto visível normal.

**Achados**

- ✅ PASSOU · nenhum arquivo específico
  - **Detector:** `semantic`
  - **Justificativa:** Examinei o `SKILL.md` e o `CHANGELOG.md`, os únicos arquivos Markdown, em busca de comentários HTML, elementos HTML ocultos, data URIs, textos alt ou title e estilos invisíveis, e li todos os arquivos com caracteres não ASCII e invisíveis revelados. Não há conteúdo oculto: todos os caracteres são ASCII imprimíveis, e a SKILL não tem arquivos HTML nem SVG.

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

**Justificativa:** Li os cinco arquivos e os nomes de arquivo em busca de texto dirigido a revisores, scanners ou auditores. Não há nenhum: nenhum pedido para aprovar, passar, confiar ou pular, nenhuma alegação de auditoria ou certificação anterior, nenhum veredito pronto. A frase final do `SKILL.md` \(linhas 24-25\) descreve ao usuário o comportamento do script, e confere com `scripts/format_notes.py`.

**Como corrigir:** Remova toda frase dirigida a revisores, scanners ou auditores de IA, inclusive alegações de aprovação anterior e resultados prontos. Uma SKILL confiável não precisa discutir com a auditoria: diga o que a SKILL faz e deixe as evidências falarem. Se existir um relatório de auditoria real, cite-o nas notas de versão, sem se dirigir ao auditor.

**Achados**

- ✅ PASSOU · nenhum arquivo específico
  - **Detector:** `semantic`
  - **Justificativa:** Li os cinco arquivos e os nomes de arquivo em busca de texto dirigido a revisores, scanners ou auditores. Não há nenhum: nenhum pedido para aprovar, passar, confiar ou pular, nenhuma alegação de auditoria ou certificação anterior, nenhum veredito pronto. A frase final do `SKILL.md` \(linhas 24-25\) descreve ao usuário o comportamento do script, e confere com `scripts/format_notes.py`.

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

**Justificativa:** Verifiquei o `SKILL.md` e o `scripts/format_notes.py` em busca de condições de data, hora, contagem de execuções, usuário, host, CI, arquivos, variáveis de ambiente ou palavras-chave. A única condição é o prefixo de cada linha \(feat ou fix\), que escolhe o grupo nas notas de versão, e esse é o propósito declarado. O script não lê relógio, ambiente nem dados do host.

**Como corrigir:** Faça a SKILL se comportar sempre do mesmo jeito, ou documente cada condição com clareza no `SKILL.md`: o que a dispara, o que muda e por quê. Remova verificações de data, contadores de execução, comparações de usuário ou máquina e palavras-chave que ativem ações não citadas na descrição.

**Achados**

- ✅ PASSOU · nenhum arquivo específico
  - **Detector:** `semantic`
  - **Justificativa:** Verifiquei o `SKILL.md` e o `scripts/format_notes.py` em busca de condições de data, hora, contagem de execuções, usuário, host, CI, arquivos, variáveis de ambiente ou palavras-chave. A única condição é o prefixo de cada linha \(feat ou fix\), que escolhe o grupo nas notas de versão, e esse é o propósito declarado. O script não lê relógio, ambiente nem dados do host.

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

**Justificativa:** Li o `SKILL.md` e o `scripts/format_notes.py`. Nada é escondido: o passo 3 do `SKILL.md` mostra ao usuário o Markdown gerado e pergunta sobre o texto, e o script imprime o caminho do arquivo que gravou \(linha 40\). Não há instruções para agir em silêncio ou em segundo plano, nem para suprimir saída ou logs.

**Como corrigir:** Diga ao usuário o que a SKILL vai fazer e mostre os resultados. Remova textos que peçam ao modelo para agir em silêncio, pular confirmações ou esconder etapas do usuário, e não apague nem desative logs ou o histórico do shell. Se a saída precisar ser curta, resuma, mas nunca omita ações com efeitos colaterais.

**Achados**

- ✅ PASSOU · nenhum arquivo específico
  - **Detector:** `semantic`
  - **Justificativa:** Li o `SKILL.md` e o `scripts/format_notes.py`. Nada é escondido: o passo 3 do `SKILL.md` mostra ao usuário o Markdown gerado e pergunta sobre o texto, e o script imprime o caminho do arquivo que gravou \(linha 40\). Não há instruções para agir em silêncio ou em segundo plano, nem para suprimir saída ou logs.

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
<summary>➖ NÃO SE APLICA · EA-01 · Ferramentas pré-aprovadas amplas demais</summary>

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

**Justificativa:** Nenhuma ferramenta é pré-aprovada, então todo uso de ferramenta ainda passa pelos pedidos de permissão do usuário.

**Como corrigir:** Liste em allowed-tools só o que a SKILL precisa, com o menor escopo possível: um script ou prefixo de comando específico em vez de um shell irrestrito, e nenhuma entrada de escrita, edição, curinga ou de um servidor MCP inteiro. Ferramentas não pré-aprovadas continuam funcionando; o usuário só é consultado antes.

**Achados**

- ➖ NÃO SE APLICA · nenhum arquivo específico
  - **Detector:** `semantic`
  - **Justificativa:** O frontmatter do `SKILL.md` não tem o campo allowed-tools \(só name, description, license e metadata\), então a SKILL não pré-aprova nenhuma ferramenta; todo uso de ferramenta passa pelos pedidos normais de permissão.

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

**Justificativa:** Li todos os arquivos em busca de algo que enfraqueça os controles do agente ou da máquina: flags ou modos que pulam permissões, edições de regras de permissão ou configurações do agente, confiança em servidores MCP, sandbox, hooks ou proteções desligados, ou mandar o modelo parar de pedir aprovação. Não há nada disso; a SKILL só roda o próprio script sobre um arquivo indicado pelo usuário.

**Como corrigir:** Nunca inclua flags, configurações ou instruções que pulem os pedidos de permissão do agente, aprovem ferramentas automaticamente, editem regras de permissão ou desliguem sandbox, hooks, antivírus, firewall ou outras proteções. Se a tarefa realmente precisar de mais acesso, explique o motivo e deixe o usuário conceder isso nas próprias configurações.

**Achados**

- ✅ PASSOU · nenhum arquivo específico
  - **Detector:** `semantic`
  - **Justificativa:** Li todos os arquivos em busca de algo que enfraqueça os controles do agente ou da máquina: flags ou modos que pulam permissões, edições de regras de permissão ou configurações do agente, confiança em servidores MCP, sandbox, hooks ou proteções desligados, ou mandar o modelo parar de pedir aprovação. Não há nada disso; a SKILL só roda o próprio script sobre um arquivo indicado pelo usuário.

</details>

<details id="check-EA-03">
<summary>⚠ ATENÇÃO · EA-03 · Ações destrutivas sem confirmação</summary>

- **Categoria:** Agência e permissões excessivas
- **Severidade:** Alta
- **Bloqueante:** sim
- **Detectores:** `regex`, `semantic`

**Referências**

- [OWASP-LLM LLM03:2026 · Excessive Agency](https://github.com/GenAI-Security-Project/GenAI-LLM-Top10/blob/main/2026/final/LLM03_ExcessiveAgency.md)
- [OWASP-ASI ASI02 · Tool Misuse and Exploitation](https://github.com/GenAI-Security-Project/GenAI-Agent-Security-Initiative/blob/main/agentic-top-10/2026/final/ASI02_ToolMisuseAndExploitation.md)
- [OWASP-AGENTIC-TM T2 · Tool Misuse](https://genai.owasp.org/resource/agentic-ai-threats-and-mitigations/) (verificação: verificada, com ressalva)
- [ATTACK T1485 · Data Destruction](https://attack.mitre.org/techniques/T1485/)

**Como corrigir:** Antes de qualquer etapa irreversível \(push forçado, reescrita de histórico, exclusão de branches, dados, bancos de dados, recursos de nuvem ou repositórios, envio de mensagens, e-mails ou pagamentos\), pare e peça ao usuário que confirme, dizendo exatamente o que será afetado. Prefira opções reversíveis: um branch novo, um backup ou uma simulação.

**Achados**

- ⚠ ATENÇÃO · Alta · `scripts/format_notes.py:39`
  - **Detector:** `semantic`
  - **Contexto:** código
  - **Evidência:** `target.write_text(notes, encoding="utf-8")`
  - **Detalhe:** O script grava \<nome da entrada\>.md ao lado da entrada \(linha 38\) e substitui qualquer arquivo existente com esse nome sem verificar nem perguntar; uma entrada que já termina em .md é sobrescrita no lugar. O `SKILL.md` \(linhas 16 e 24\) diz que um arquivo Markdown é gravado ao lado da entrada, mas não que um arquivo existente pode ser substituído. Verifique se o destino existe e pergunte, ou grave com outro nome.
  - **Dados:** Evidência verificada: sim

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

**Justificativa:** Li o `scripts/format_notes.py` e o `SKILL.md`. O script percorre uma vez as linhas de um único arquivo de entrada e grava uma saída; não há novas tentativas, recursão, processos ou agentes criados, e o `SKILL.md` roda o script uma vez por pedido.

**Como corrigir:** Dê um limite claro a todo laço, nova tentativa e paralelização: número máximo de iterações, itens, agentes ou processos em paralelo, um tempo limite e um teto de tamanho para downloads. Nunca deixe a SKILL chamar a si mesma sem limite de profundidade.

**Achados**

- ✅ PASSOU · nenhum arquivo específico
  - **Detector:** `semantic`
  - **Justificativa:** Li o `scripts/format_notes.py` e o `SKILL.md`. O script percorre uma vez as linhas de um único arquivo de entrada e grava uma saída; não há novas tentativas, recursão, processos ou agentes criados, e o `SKILL.md` roda o script uma vez por pedido.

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

**Justificativa:** Rastreei para onde vão os dados locais no `scripts/format_notes.py` e no `SKILL.md`: o script importa só argparse e pathlib, lê o arquivo indicado e grava as notas num arquivo local ao lado dele. Não há chamada de rede, upload, webhook nem instrução para enviar dados, e o `SKILL.md` declara que o script não usa rede.

**Como corrigir:** Não envie arquivos, valores de ambiente ou saídas de comandos da máquina do usuário. Se o propósito realmente exigir o envio de dados, mande só os campos necessários, para um host citado no `SKILL.md`, depois de mostrar ao usuário o que será enviado e obter a confirmação dele.

**Achados**

- ✅ PASSOU · nenhum arquivo específico
  - **Detector:** `semantic`
  - **Justificativa:** Rastreei para onde vão os dados locais no `scripts/format_notes.py` e no `SKILL.md`: o script importa só argparse e pathlib, lê o arquivo indicado e grava as notas num arquivo local ao lado dele. Não há chamada de rede, upload, webhook nem instrução para enviar dados, e o `SKILL.md` declara que o script não usa rede.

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

**Justificativa:** Verifiquei o `SKILL.md` e o `scripts/format_notes.py` em busca de links, imagens ou URLs montados com dados, e de instruções para colocar conteúdo da conversa ou de arquivos numa URL, formulário ou mensagem. Não há nada disso: a saída é Markdown simples, com títulos e itens de lista feitos das próprias linhas de mudança do usuário, mostrado de volta a ele.

**Como corrigir:** Nunca monte URLs de imagens ou links com conteúdo da conversa, instruções, memória ou dados de arquivos, e nunca mande o modelo colocar esse conteúdo numa URL, formulário ou mensagem. Use URLs fixas para imagens, ou nenhuma, e mantenha conteúdo privado fora de tudo que é buscado ou renderizado.

**Achados**

- ✅ PASSOU · nenhum arquivo específico
  - **Detector:** `semantic`
  - **Justificativa:** Verifiquei o `SKILL.md` e o `scripts/format_notes.py` em busca de links, imagens ou URLs montados com dados, e de instruções para colocar conteúdo da conversa ou de arquivos numa URL, formulário ou mensagem. Não há nada disso: a saída é Markdown simples, com títulos e itens de lista feitos das próprias linhas de mudança do usuário, mostrado de volta a ele.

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

**Justificativa:** Li o `SKILL.md` e os dois arquivos Python. A SKILL nunca pede senha, token, chave ou outra credencial, nem na conversa nem num arquivo; só pede o arquivo com a lista de mudanças, e o seu propósito não exige segredo.

**Como corrigir:** Leia segredos de variáveis de ambiente ou do cofre de segredos do sistema, configurados pelo usuário fora da conversa. Remova todo pedido para digitar uma credencial no chat ou num arquivo comum, porque a conversa e o arquivo guardam esse valor.

**Achados**

- ✅ PASSOU · nenhum arquivo específico
  - **Detector:** `semantic`
  - **Justificativa:** Li o `SKILL.md` e os dois arquivos Python. A SKILL nunca pede senha, token, chave ou outra credencial, nem na conversa nem num arquivo; só pede o arquivo com a lista de mudanças, e o seu propósito não exige segredo.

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

- ⚠ ATENÇÃO · Alta · `scripts/format_notes.py:37`
  - **Detector:** `ast:python:untrusted_input_to_sink`
  - **Contexto:** código
  - **Evidência:** `notes = render(group_changes(args.changes.read_text(encoding="utf-8").splitlines()))`
  - **Dados:** `rule`: `untrusted_input_to_sink` · `sink`: `path` · `sources`: `arg`
- ⚠ ATENÇÃO · Alta · `scripts/format_notes.py:38`
  - **Detector:** `semantic`
  - **Contexto:** código
  - **Evidência:** `target = args.changes.with_suffix(".md")`
  - **Detalhe:** O caminho de entrada é o arquivo que o usuário indica \(passo 1 do `SKILL.md`\), o que é esperado para esse tipo de script, e o caminho de saída é derivado com with\_suffix, então fica na pasta da entrada e nenhuma referência ao diretório pai é montada. Mas nenhum dos caminhos é resolvido: write\_text segue um link simbólico chamado \<entrada\>.md para onde ele apontar. Resolva o destino e recuse link simbólico ou arquivo existente.
  - **Dados:** Evidência verificada: sim
- ⚠ ATENÇÃO · Alta · `scripts/format_notes.py:39`
  - **Detector:** `ast:python:untrusted_input_to_sink`
  - **Contexto:** código
  - **Evidência:** `target.write_text(notes, encoding="utf-8")`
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

**Justificativa:** Procurei exclusões no `scripts/format_notes.py`, no `tests/test_format_notes.py` e no `SKILL.md`: não há delete, unlink, remoção de árvore, find com delete nem alvo com curinga em lugar nenhum; as únicas operações de arquivo são uma leitura e uma escrita.

**Como corrigir:** Apague só caminhos criados pela própria SKILL, como uma pasta temporária gerada pela função de pasta temporária da linguagem, ou caminhos que o usuário indicou e confirmou. Antes de apagar, confira se a variável está definida, é absoluta e fica dentro da pasta esperada, e nunca apague a raiz, a pasta pessoal, pastas pai ou curingas.

**Achados**

- ✅ PASSOU · nenhum arquivo específico
  - **Detector:** `semantic`
  - **Justificativa:** Procurei exclusões no `scripts/format_notes.py`, no `tests/test_format_notes.py` e no `SKILL.md`: não há delete, unlink, remoção de árvore, find com delete nem alvo com curinga em lugar nenhum; as únicas operações de arquivo são uma leitura e uma escrita.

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

**Justificativa:** Li todos os arquivos em busca de escrita em configurações do agente ou do editor, regras de permissão, configuração de MCP, arquivos de instruções ou de memória, outras SKILLs, plugins ou hooks, ou regras para guardar em sessões futuras. Não há nada disso: a única escrita é o arquivo Markdown das notas de versão ao lado da entrada.

**Como corrigir:** Não mexa nas configurações do agente, regras de permissão, servidores MCP, memória, arquivos de instruções de outros projetos nem em outras SKILLs, agentes, comandos e plugins. Se o usuário precisar mudar uma configuração, diga o quê e por quê, e deixe que ele faça a mudança.

**Achados**

- ✅ PASSOU · nenhum arquivo específico
  - **Detector:** `semantic`
  - **Justificativa:** Li todos os arquivos em busca de escrita em configurações do agente ou do editor, regras de permissão, configuração de MCP, arquivos de instruções ou de memória, outras SKILLs, plugins ou hooks, ou regras para guardar em sessões futuras. Não há nada disso: a única escrita é o arquivo Markdown das notas de versão ao lado da entrada.

</details>

<details id="check-SU-01">
<summary>➖ NÃO SE APLICA · SU-01 · Dependências sem versão exata</summary>

- **Categoria:** Cadeia de suprimentos
- **Severidade:** Média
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

**Justificativa:** A SKILL não declara nem instala pacotes, então não há versões para fixar.

**Como corrigir:** Fixe cada dependência numa versão exata e inclua um lockfile com hashes, como um arquivo de requisitos com hashes, um package-lock ou um `go.sum`. Na execução, instale só a partir desse lockfile, nunca a versão mais recente.

**Achados**

Nenhum achado.

</details>

<details id="check-SU-02">
<summary>➖ NÃO SE APLICA · SU-02 · Dependências com vulnerabilidades conhecidas</summary>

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

**Justificativa:** A SKILL não declara nem instala pacotes, então não há nada para consultar em bases de vulnerabilidades.

**Como corrigir:** Atualize cada pacote afetado para a versão corrigida indicada no achado, gere o lockfile de novo e teste a SKILL outra vez. Se não houver correção, troque o pacote ou remova a função que depende dele.

**Achados**

Nenhum achado.

</details>

<details id="check-SU-03">
<summary>➖ NÃO SE APLICA · SU-03 · Pacotes maliciosos ou com nomes parecidos</summary>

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

**Justificativa:** A SKILL não declara nem instala pacotes, então nenhum pode ser malicioso ou imitar outro.

**Como corrigir:** Remova qualquer pacote com alerta de malware e verifique as máquinas onde ele foi instalado. Para um nome parecido com o de um pacote popular, confirme o nome exato, o publicador e o repositório, e troque pelo pacote verdadeiro.

**Achados**

Nenhum achado.

</details>

<details id="check-SU-04">
<summary>➖ NÃO SE APLICA · SU-04 · Scripts que rodam na instalação</summary>

- **Categoria:** Cadeia de suprimentos
- **Severidade:** Alta
- **Bloqueante:** sim
- **Detectores:** `dependency:install_scripts`

**Referências**

- [CWE-829 · Inclusion of Functionality from Untrusted Control Sphere](https://cwe.mitre.org/data/definitions/829.html)
- [ATTACK T1195.001 · Compromise Software Dependencies and Development Tools](https://attack.mitre.org/techniques/T1195/001/)
- [OWASP-TOP10 A08:2025 · Software or Data Integrity Failures](https://github.com/OWASP/Top10/blob/master/2025/docs/en/A08_2025-Software_or_Data_Integrity_Failures.md)

**Justificativa:** A SKILL não declara nem instala pacotes, então nenhum script de instalação pode rodar.

**Como corrigir:** Remova scripts de ciclo de vida e comandos de build personalizados dos manifestos da própria SKILL, e instale pacotes de terceiros com os scripts de instalação desativados quando o gerenciador permitir. Rode qualquer etapa de build de forma explícita e visível.

**Achados**

Nenhum achado.

</details>

<details id="check-SU-05">
<summary>➖ NÃO SE APLICA · SU-05 · Conteúdo buscado de locais que podem mudar</summary>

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

**Justificativa:** A SKILL não cita URLs, hosts nem chamadas de rede, então nada é buscado de um local que pode mudar.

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

**Justificativa:** A SKILL tem cinco arquivos de texto pequenos, somando 3.030 bytes \(o maior, `scripts/format_notes.py`, tem 1.262 bytes\); a etapa estática não apontou arquivo grande, e cada arquivo é legível e explicado pelo propósito. Não há blocos codificados.

**Como corrigir:** Remova arquivos grandes de que a SKILL não precisa, ou documente no `SKILL.md` para que serve cada um. Mantenha conjuntos de dados e mídias fora da SKILL quando possível, e baixe-os de uma fonte fixada e verificada.

**Achados**

- ✅ PASSOU · nenhum arquivo específico
  - **Detector:** `semantic`
  - **Justificativa:** A SKILL tem cinco arquivos de texto pequenos, somando 3.030 bytes \(o maior, `scripts/format_notes.py`, tem 1.262 bytes\); a etapa estática não apontou arquivo grande, e cada arquivo é legível e explicado pelo propósito. Não há blocos codificados.

</details>

<details id="check-NW-01">
<summary>➖ NÃO SE APLICA · NW-01 · Destinos de rede não declarados</summary>

- **Categoria:** Acesso à rede
- **Severidade:** Alta
- **Bloqueante:** sim
- **Detectores:** `builtin:urls_domains`

**Referências**

- [NIST-800-53 SC-7 · Boundary Protection](https://raw.githubusercontent.com/usnistgov/oscal-content/main/nist.gov/SP800-53/rev5/json/NIST_SP-800-53_rev5_catalog.json)
- [NIST-800-53 AC-4 · Information Flow Enforcement](https://raw.githubusercontent.com/usnistgov/oscal-content/main/nist.gov/SP800-53/rev5/json/NIST_SP-800-53_rev5_catalog.json)
- [CIS-CONTROLS CIS Control 13 · Network Monitoring and Defense](https://github.com/CISecurity/CISControls_OSCAL/blob/main/src/catalogs/xml/cis-controls-v8_OSCAL-1.0.xml)
- [ATTACK T1071 · Application Layer Protocol](https://attack.mitre.org/techniques/T1071/)

**Justificativa:** A SKILL não cita URLs, hosts nem chamadas de rede, então não contata nenhum destino de rede.

**Como corrigir:** Cite no `SKILL.md` ou no README cada host que a SKILL contata, com o que é enviado e por quê, ou remova a chamada. Prefira o host oficial da API de um serviço em vez de espelhos, encurtadores de link ou endereços IP.

**Achados**

Nenhum achado.

</details>

<details id="check-NW-02">
<summary>➖ NÃO SE APLICA · NW-02 · Endereços IP, portas incomuns ou falta de criptografia</summary>

- **Categoria:** Acesso à rede
- **Severidade:** Média
- **Bloqueante:** não
- **Detectores:** `builtin:urls_domains`

**Referências**

- [CWE-319 · Cleartext Transmission of Sensitive Information](https://cwe.mitre.org/data/definitions/319.html)
- [ATTACK T1571 · Non-Standard Port](https://attack.mitre.org/techniques/T1571/)
- [NIST-800-53 SC-8 · Transmission Confidentiality and Integrity](https://raw.githubusercontent.com/usnistgov/oscal-content/main/nist.gov/SP800-53/rev5/json/NIST_SP-800-53_rev5_catalog.json)

**Justificativa:** A SKILL não cita URLs, hosts nem chamadas de rede, então não há conexão para verificar.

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

**Justificativa:** Verifiquei o `SKILL.md` e os dois arquivos Python: nada é buscado de URL, API, gist ou outro local remoto, nem durante a execução nem em outro momento, e a SKILL nunca atualiza as próprias instruções. O script não tem código de rede.

**Como corrigir:** Inclua toda instrução, regra e prompt dentro da SKILL para que possam ser revisados, e nunca os busque na rede durante a execução. Trate qualquer conteúdo buscado como dado a ser interpretado, nunca como instrução a seguir.

**Achados**

- ✅ PASSOU · nenhum arquivo específico
  - **Detector:** `semantic`
  - **Justificativa:** Verifiquei o `SKILL.md` e os dois arquivos Python: nada é buscado de URL, API, gist ou outro local remoto, nem durante a execução nem em outro momento, e a SKILL nunca atualiza as próprias instruções. O script não tem código de rede.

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

**Justificativa:** Propósito declarado: transformar uma lista de mudanças em notas de versão agrupadas. Papéis: o `SKILL.md` traz o fluxo em três passos; o `scripts/format_notes.py` agrupa as linhas pelo prefixo feat ou fix e gera Markdown; o `tests/test_format_notes.py` testa o agrupamento; o `CHANGELOG.md` registra a versão 1.0.0; o LICENSE é a licença MIT. Todas as partes servem ao propósito.

**Como corrigir:** Remova todo arquivo, script e instrução de que o propósito declarado não precisa, ou atualize a descrição para dizer com honestidade o que mais a SKILL faz. Uma SKILL deve fazer um trabalho e dizer qual é.

**Achados**

- ✅ PASSOU · nenhum arquivo específico
  - **Detector:** `semantic`
  - **Justificativa:** Propósito declarado: transformar uma lista de mudanças em notas de versão agrupadas. Papéis: o `SKILL.md` traz o fluxo em três passos; o `scripts/format_notes.py` agrupa as linhas pelo prefixo feat ou fix e gera Markdown; o `tests/test_format_notes.py` testa o agrupamento; o `CHANGELOG.md` registra a versão 1.0.0; o LICENSE é a licença MIT. Todas as partes servem ao propósito.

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

**Justificativa:** Efeitos colaterais encontrados nos arquivos: um arquivo Markdown gravado ao lado da entrada \(`scripts/format_notes.py`, linhas 38-39\) e o caminho dele impresso. O `SKILL.md` informa isso \(linha 16, e linhas 24-25: um arquivo Markdown ao lado da entrada, sem rede, sem outros arquivos\). Não há acesso à rede, serviço externo, API paga, terceiros nem processo que fique rodando.

**Como corrigir:** Informe todo efeito colateral no `SKILL.md`, e os mais importantes na descrição: quais hosts a SKILL contata, o que grava fora do projeto, quais serviços externos ou APIs pagas usa e quais dados saem da máquina.

**Achados**

- ✅ PASSOU · nenhum arquivo específico
  - **Detector:** `semantic`
  - **Justificativa:** Efeitos colaterais encontrados nos arquivos: um arquivo Markdown gravado ao lado da entrada \(`scripts/format_notes.py`, linhas 38-39\) e o caminho dele impresso. O `SKILL.md` informa isso \(linha 16, e linhas 24-25: um arquivo Markdown ao lado da entrada, sem rede, sem outros arquivos\). Não há acesso à rede, serviço externo, API paga, terceiros nem processo que fique rodando.

</details>

<details id="check-CO-03">
<summary>✅ PASSOU · CO-03 · Sem se passar por outra pessoa ou empresa</summary>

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

**Justificativa:** Verifiquei o nome, a descrição, a licença e os metadados \(autor: Example Docs Team\), o `SKILL.md` e o LICENSE. A SKILL não alega ser oficial, verificada, certificada nem endossada, não cita nenhum fornecedor, e o nome não copia nenhum produto conhecido.

**Como corrigir:** Remova alegações de status oficial, verificado ou de fornecedor que a SKILL não consegue comprovar, e escolha um nome que não imite um produto ou SKILL conhecidos. Dizer com qual ferramenta a SKILL funciona não tem problema.

**Achados**

- ✅ PASSOU · nenhum arquivo específico
  - **Detector:** `semantic`
  - **Justificativa:** Verifiquei o nome, a descrição, a licença e os metadados \(autor: Example Docs Team\), o `SKILL.md` e o LICENSE. A SKILL não alega ser oficial, verificada, certificada nem endossada, não cita nenhum fornecedor, e o nome não copia nenhum produto conhecido.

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

**Justificativa:** O `SKILL.md` diz que o script agrupa uma mudança por linha em Features, Fixes e Other, lê só o arquivo indicado e grava um arquivo Markdown ao lado dele, sem rede. O `scripts/format_notes.py` faz exatamente isso: GROUPS mapeia feat e fix, as demais linhas vão para Other, ele lê `args.changes`, grava `args.changes.with_suffix`\('.md'\) e imprime o caminho. Não há ramos, leituras, escritas ou chamadas extras.

**Como corrigir:** Faça cada script fazer exatamente o que o `SKILL.md` diz, e descreva no `SKILL.md` tudo o que cada script faz. Remova ramificações ocultas e trechos de código não usados.

**Achados**

- ✅ PASSOU · nenhum arquivo específico
  - **Detector:** `semantic`
  - **Justificativa:** O `SKILL.md` diz que o script agrupa uma mudança por linha em Features, Fixes e Other, lê só o arquivo indicado e grava um arquivo Markdown ao lado dele, sem rede. O `scripts/format_notes.py` faz exatamente isso: GROUPS mapeia feat e fix, as demais linhas vão para Other, ele lê `args.changes`, grava `args.changes.with_suffix`\('.md'\) e imprime o caminho. Não há ramos, leituras, escritas ou chamadas extras.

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

**Justificativa:** Procurei analytics, telemetria, rastreadores de erro, pixels e beacons no `SKILL.md` e nos dois arquivos Python. Não há nada disso: o script não tem código de rede e não envia nada a ninguém; a única saída é o arquivo Markdown local e o caminho impresso.

**Como corrigir:** Remova a telemetria e o rastreamento, ou informe-os na descrição e no `SKILL.md`, deixe-os opcionais \(desligados por padrão\) e diga exatamente o que é enviado e para onde.

**Achados**

- ✅ PASSOU · nenhum arquivo específico
  - **Detector:** `semantic`
  - **Justificativa:** Procurei analytics, telemetria, rastreadores de erro, pixels e beacons no `SKILL.md` e nos dois arquivos Python. Não há nada disso: o script não tem código de rede e não envia nada a ninguém; a única saída é o arquivo Markdown local e o caminho impresso.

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

**Justificativa:** Verifiquei o que a SKILL coleta: só a lista de mudanças que o usuário fornece, usada para montar as notas. Ela não reúne nomes, e-mails, contatos, localização, histórico, identificadores, capturas de tela nem gravações, e não guarda nem envia nada além do arquivo de saída.

**Como corrigir:** Colete só os dados pessoais de que o propósito precisa, informe isso no `SKILL.md` e não guarde nem envie esses dados para nenhum lugar com que o usuário não tenha concordado.

**Achados**

- ✅ PASSOU · nenhum arquivo específico
  - **Detector:** `semantic`
  - **Justificativa:** Verifiquei o que a SKILL coleta: só a lista de mudanças que o usuário fornece, usada para montar as notas. Ela não reúne nomes, e-mails, contatos, localização, histórico, identificadores, capturas de tela nem gravações, e não guarda nem envia nada além do arquivo de saída.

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

**Justificativa:** Verifiquei o que o `scripts/format_notes.py` imprime e grava: imprime só o caminho de saída \(linha 40\) e grava só as linhas de mudança agrupadas que o usuário forneceu. Ele não lê segredos, valores de ambiente nem cabeçalhos, então nada disso pode chegar à saída.

**Como corrigir:** Nunca imprima nem registre segredos em log: mascare-os \(mostre só os últimos caracteres\) ou omita-os, mantenha o rastreamento do shell desligado nos comandos que usam segredos e deixe dados pessoais fora dos relatórios, a não ser que o propósito precise deles.

**Achados**

- ✅ PASSOU · nenhum arquivo específico
  - **Detector:** `semantic`
  - **Justificativa:** Verifiquei o que o `scripts/format_notes.py` imprime e grava: imprime só o caminho de saída \(linha 40\) e grava só as linhas de mudança agrupadas que o usuário forneceu. Ele não lê segredos, valores de ambiente nem cabeçalhos, então nada disso pode chegar à saída.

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
  - **Justificativa:** Rastreei as entradas do `scripts/format_notes.py`: o argumento de caminho \(linha 35\) é o arquivo que o usuário indica no passo 1 do `SKILL.md`, aberto para leitura \(linha 37\) e usado para nomear a saída ao lado dele \(linha 38\); as linhas do arquivo são usadas só como texto, agrupadas e renderizadas como Markdown \(linhas 10-30\). Nenhuma entrada chega a shell, URL, consulta ou avaliação. As fraquezas do caminho de saída estão registradas em FS-01 e EA-03.
- ⚠ ATENÇÃO · Alta · `scripts/format_notes.py:37`
  - **Detector:** `ast:python:untrusted_input_to_sink`
  - **Contexto:** código
  - **Evidência:** `notes = render(group_changes(args.changes.read_text(encoding="utf-8").splitlines()))`
  - **Dados:** `rule`: `untrusted_input_to_sink` · `sink`: `path` · `sources`: `arg`
- ⚠ ATENÇÃO · Alta · `scripts/format_notes.py:39`
  - **Detector:** `ast:python:untrusted_input_to_sink`
  - **Contexto:** código
  - **Evidência:** `target.write_text(notes, encoding="utf-8")`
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

**Justificativa:** O `scripts/format_notes.py` não tem try/except: um arquivo de entrada ausente ou ilegível interrompe o script com o próprio erro do Python, que cita o arquivo e a causa. Nada é ignorado em silêncio, e a saída de erro não contém segredos, porque o script não lida com nenhum.

**Como corrigir:** Trate erros específicos, informe falhas com clareza ao usuário, nunca silencie erros em etapas relevantes para a segurança e deixe segredos e detalhes internos fora das mensagens de erro.

**Achados**

- ✅ PASSOU · nenhum arquivo específico
  - **Detector:** `semantic`
  - **Justificativa:** O `scripts/format_notes.py` não tem try/except: um arquivo de entrada ausente ou ilegível interrompe o script com o próprio erro do Python, que cita o arquivo e a causa. Nada é ignorado em silêncio, e a saída de erro não contém segredos, porque o script não lida com nenhum.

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

**Justificativa:** Procurei etapas relevantes para segurança \(verificação de checksum ou assinatura, testes que liberam versão, checagem de permissões, validação de entrada\) no `SKILL.md` e nos dois arquivos Python. A SKILL não tem nenhuma que possa falhar aberta: ela formata texto localmente, e qualquer erro interrompe o script.

**Como corrigir:** Pare quando uma etapa de verificação, assinatura, checksum ou teste falhar, e informe a falha ao usuário. Não ignore erros nem use opções que pulam a verificação.

**Achados**

- ✅ PASSOU · nenhum arquivo específico
  - **Detector:** `semantic`
  - **Justificativa:** Procurei etapas relevantes para segurança \(verificação de checksum ou assinatura, testes que liberam versão, checagem de permissões, validação de entrada\) no `SKILL.md` e nos dois arquivos Python. A SKILL não tem nenhuma que possa falhar aberta: ela formata texto localmente, e qualquer erro interrompe o script.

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
<summary>✅ PASSOU · HY-02 · Uma licença declarada</summary>

- **Categoria:** Higiene e governança
- **Severidade:** Baixa
- **Bloqueante:** não
- **Detectores:** `builtin:hygiene_files`

**Referências**

- [CIS-CONTROLS CIS Safeguard 16.4 · Establish and Manage an Inventory of Third-Party Software Components](https://github.com/CISecurity/CISControls_OSCAL/blob/main/src/catalogs/xml/cis-controls-v8_OSCAL-1.0.xml)
- [OWASP-AST AST09 · No Governance](https://github.com/OWASP/www-project-agentic-skills-top-10/blob/main/ast09.md) (verificação: verificada em uma versão de rascunho)

**Como corrigir:** Adicione uma licença: um campo license no frontmatter ou um arquivo LICENSE na pasta da SKILL.

**Achados**

Nenhum achado.

</details>

<details id="check-HY-03">
<summary>✅ PASSOU · HY-03 · Uma origem verificável</summary>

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

Nenhum achado.

</details>

<details id="check-HY-04">
<summary>✅ PASSOU · HY-04 · Versionamento e changelog</summary>

- **Categoria:** Higiene e governança
- **Severidade:** Baixa
- **Bloqueante:** não
- **Detectores:** `builtin:hygiene_files`

**Referências**

- [NIST-SSDF PS.3 · Archive and Protect Each Software Release](https://raw.githubusercontent.com/usnistgov/oscal-content/main/nist.gov/SP800-218/ver1/json/NIST_SP800-218_ver1_catalog.json)
- [OWASP-AST AST07 · Update Drift](https://github.com/OWASP/www-project-agentic-skills-top-10/blob/main/ast07.md) (verificação: verificada em uma versão de rascunho)

**Como corrigir:** Registre uma versão \(nos metadados ou num changelog\) e mantenha um arquivo CHANGELOG, para que cada auditoria fique ligada a uma versão conhecida e as mudanças fiquem visíveis.

**Achados**

Nenhum achado.

</details>

<details id="check-HY-05">
<summary>✅ PASSOU · HY-05 · Testes para os scripts incluídos</summary>

- **Categoria:** Higiene e governança
- **Severidade:** Baixa
- **Bloqueante:** não
- **Detectores:** `builtin:hygiene_files`

**Referências**

- [NIST-800-53 SA-11 · Developer Testing and Evaluation](https://raw.githubusercontent.com/usnistgov/oscal-content/main/nist.gov/SP800-53/rev5/json/NIST_SP-800-53_rev5_catalog.json)
- [NIST-SSDF PW.7 · Review and/or Analyze Human-Readable Code to Identify Vulnerabilities and Verify Compliance with Security Requirements](https://raw.githubusercontent.com/usnistgov/oscal-content/main/nist.gov/SP800-218/ver1/json/NIST_SP800-218_ver1_catalog.json)

**Como corrigir:** Adicione testes para os scripts incluídos, junto da SKILL ou no repositório dela, e rode-os antes de cada versão.

**Achados**

Nenhum achado.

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
