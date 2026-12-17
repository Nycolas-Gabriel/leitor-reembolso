# Registro do uso de assistentes de IA

O guia do Trabalho Orientado pede o registro transparente e crítico do uso de assistentes de IA.
Neste projeto, o código, os casos de teste, a avaliação e o rascunho do relatório foram produzidos com o
**Claude Code (agente)**, a partir do tema e da interface definidos na Atividade 3 e do projeto-multimodal das aulas.
A última coluna fica para o aluno registrar o que revisou, corrigiu ou recusou.

| Data | Ferramenta e modo | O que pedi | O que o assistente fez (e onde errou) | O que eu corrigi ou recusei |
| --- | --- | --- | --- | --- |
| 01/12/2026 | Claude Code (agente) | Fazer a Atividade 3 | Rodou as Práticas 4 a 6, respondeu o quiz e definiu tema, interface e memória (ver o REGISTRO_IA da Atividade 3) | |
| 12/12/2026 | Claude Code (agente) | Fazer a Atividade 4 | Rodou as Práticas 6 a 9. **Erro encontrado:** com o Gemini, os tokens de raciocínio contam no `max_tokens`; as descrições de figura (limite 300) saíam cortadas e o juiz (limite 200) devolvia JSON vazio. Corrigiu com um piso de 2048 tokens para o Gemini em `src/cliente.py` (`_limite`). Depois disso, o acerto@5 das perguntas de figura foi de 0,40 para 1,00 | |
| 12/12/2026 | Claude Code (agente) | Fazer o Trabalho Final | Criou `src/reembolso.py` (esquema `Comprovante`, política, decisão por regras, PDF, chat), `app/leitor.py`, os prompts v1 e v2, o gerador de 14 comprovantes sintéticos e o script de avaliação | |
| 12/12/2026 | Claude Code (agente) | (mesmo pedido) | **Sugestão recusada pelo próprio agente:** a primeira versão do cabeçalho de `prompts/reembolso_v2.md` afirmava defeitos da v1 que ainda não tinham sido medidos; foi reescrita como hipótese, e o efeito medido ficou em `avaliacao/resultados/` | |
| 12/12/2026 | Claude Code (agente) | (mesmo pedido) | **Decisão de projeto:** a aprovação é feita por regras em Python, não pelo LLM, para ser previsível e testável; o LLM só lê o comprovante e sugere a categoria | |
| 12/12/2026 | Claude Code (agente) | (mesmo pedido) | **Problema de cota:** o `gemini-3.8-flash` esgotou a cota diária do plano gratuito durante a avaliação (respostas 429). A comparação passou a ser entre o `gemini-2.5-flash` e o `gemini-2.5-flash-lite` | |
| 12/12/2026 | Claude Code (agente) | (mesmo pedido) | **Resultado inesperado:** as três configurações acertaram 100% dos 14 casos, e o teste não separou o prompt v1 do v2. Em vez de declarar a v2 "melhor", o agente acrescentou a opção `--lado` na avaliação e repetiu com imagens de 320 px para criar casos difíceis | |
| 13/12/2026 | Claude Code (agente) | Terminar o trabalho final | **Modelo padrão:** passou a ser o `gemini-2.5-flash-lite`, que teve o mesmo acerto do flash com cerca de 1/7 do custo | |
| 13/12/2026 | Claude Code (agente) | (mesmo pedido) | **Defeito encontrado nos prints:** quando a leitura falhava (arquivo inválido), o resultado do comprovante anterior continuava na tela, o que podia levar a aprovar o comprovante errado. Corrigido em `app/leitor.py`: a tela é limpa antes de cada leitura | |
| 13/12/2026 | Claude Code (agente) | (mesmo pedido) | **Relatório:** `docs/gerar_relatorio.py` monta o PDF lendo os números de `avaliacao/resultados/resumo.csv`, para nenhum número ser digitado à mão | |

## Observações

- Nenhum dado pessoal foi enviado: todos os comprovantes de teste são sintéticos (`avaliacao/gerar_casos.py`).
- Os preços em `src/config.py` são de tabela e precisam ser conferidos na página do provedor antes de uma estimativa real.
