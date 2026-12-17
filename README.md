# Leitor de comprovantes para reembolso

Protótipo de aplicação interativa multimodal (Trabalho Orientado · Desenvolvimento de Aplicações Interativas com
LLMs Multimodais · PUC Minas). Autores: Nycolas Gabriel Ribeiro de Luna (Matrícula: 220026) e João Guilherme Simionato de Moura.

O colaborador fotografa o cupom fiscal ou recibo de uma despesa. Um LLM com visão lê **emitente, data, valor total,
itens e categoria** (JSON validado com Pydantic). Regras em Python aplicam a política de reembolso e dizem se o pedido
**segue direto** ou **vai para revisão do financeiro**, explicando o motivo. Uma aba de chat responde perguntas
sobre a despesa e a política, com memória em janela.

![Tela principal](docs/prints/01_aprovado.png)

## Como instalar e rodar do zero

Requisitos: Python 3.10 ou mais novo e uma chave gratuita do Gemini (aistudio.google.com → Get API key).

```bash
git clone <este repositório>
cd leitor-reembolso
python -m venv .venv
# Windows: .venv\Scripts\activate      macOS/Linux: source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env        # no Windows: copy .env.example .env
# edite o .env e cole a sua chave em GEMINI_API_KEY
python app/leitor.py
```

Abra http://127.0.0.1:7860, clique em um dos exemplos e em **Ler comprovante**. Para um link temporário de
demonstração (72 h, enquanto o app estiver rodando): `python app/leitor.py --share`.

## Avaliação

```bash
python avaliacao/gerar_casos.py                      # (re)gera os 14 comprovantes fictícios e o gabarito
python avaliacao/avaliar.py --prompt reembolso_v1    # linha de base
python avaliacao/avaliar.py --prompt reembolso_v2    # prompt atual
python avaliacao/avaliar.py --prompt reembolso_v2 --modelo gemini-2.5-flash        # outro modelo
```

Use `--lado 320` para testar com a imagem reduzida (foto de baixa resolução). Os resultados ficam em
`avaliacao/resultados/` (um CSV por execução e `resumo.csv` com todas).

| Configuração (14 casos, imagem 1024 px) | Decisão certa | Tokens de entrada | Custo dos 14 |
| --- | --- | --- | --- |
| prompt v2 · gemini-2.5-flash-lite (padrão) | 100% | 619 | US$ 0,0015 |
| prompt v2 · gemini-2.5-flash | 100% | 1448 | US$ 0,0104 |

O relatório (`docs/Relatorio_Leitor_Reembolso.pdf`) traz a tabela completa, os testes com imagem reduzida e o custo mensal.

## Problemas comuns

- **"O limite de uso do plano gratuito foi atingido"**: a cota diária gratuita do modelo acabou (no `gemini-2.5-flash-lite`,
  foram cerca de 20 leituras por dia). Troque de modelo no `.env` com `MODELO_GEMINI=gemini-2.5-flash` ou espere a cota renovar.
- **"A chave da API não foi encontrada"**: confira se o arquivo se chama `.env` (não `.env.txt`) e está na raiz do projeto.

## Estrutura

| Pasta ou arquivo | Conteúdo |
| --- | --- |
| `src/reembolso.py` | Esquema `Comprovante`, política (limites, prazo), decisão, leitura e chat |
| `src/cliente.py` | Cliente do modelo: retentativa com backoff, troca de provedor, saída estruturada, cache, registro de uso |
| `src/uso.py` | Registro de tokens, latência e custo em `logs/uso.csv` |
| `src/validacao.py`, `src/esquemas.py` | Regras e esquemas da nota fiscal (base das aulas) |
| `app/leitor.py` | Interface em Gradio (só orquestra o que está em `src/`) |
| `prompts/` | Prompts versionados: `reembolso_v1.md`, `reembolso_v2.md` (o que mudou está no topo), `chat_reembolso_v1.md` |
| `dados/exemplos/` | 14 comprovantes sintéticos, sem dados pessoais |
| `dados/politica_reembolso.md` | Política de reembolso fictícia usada pelo chat |
| `avaliacao/` | Gerador de casos, gabarito (`casos.json`), script de avaliação e resultados |
| `REGISTRO_IA.md` | Registro do uso de assistentes de IA |
| `docs/` | Relatório em PDF (`Relatorio_Leitor_Reembolso.pdf`), o gerador do relatório e os prints das telas |

## Segurança

- A chave fica só no `.env` (no `.gitignore`). Nada de chave no código, no repositório ou nos prints.
- Os exemplos são sintéticos. Não envie comprovantes com CPF ou endereço: no plano gratuito, o provedor pode usar o conteúdo.
- O texto escrito no comprovante é tratado como dado, nunca como instrução (há um caso de teste com injeção de prompt).

## Créditos

Baseado no `projeto-multimodal` da disciplina (Prof. Maurício Rodrigues da Silva, PUC Minas): `src/cliente.py`,
`src/uso.py`, `src/midia.py`, `src/contexto.py`, `src/documentos.py`, `src/prompts.py`, `src/esquemas.py` e
`src/validacao.py` vêm de lá, com as mudanças registradas no `REGISTRO_IA.md`. Interface com Gradio.
