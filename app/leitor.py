"""Leitor de comprovantes para reembolso · interface em Gradio.

A interface é uma camada fina: toda a lógica está em src/ (src/reembolso.py, src/cliente.py).

Como rodar, a partir da pasta raiz do projeto:
    python app/leitor.py
e abra http://127.0.0.1:7860. Para um link temporário de demonstração: python app/leitor.py --share
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import gradio as gr  # noqa: E402
from pydantic import ValidationError  # noqa: E402

from src.cliente import clientes  # noqa: E402
from src.contexto import Turno  # noqa: E402
from src.reembolso import carregar_imagem, ler_comprovante, responder_pergunta  # noqa: E402
from src.uso import custo  # noqa: E402

RAIZ = Path(__file__).resolve().parents[1]
EXEMPLOS = RAIZ / "dados" / "exemplos"
NOMES_CATEGORIA = {"alimentacao": "Alimentação", "transporte": "Transporte", "hospedagem": "Hospedagem",
                   "material": "Material de trabalho", "outros": "Outros", None: "não identificada"}


def _brl(v):
    return "—" if v is None else "R$ " + f"{v:,.2f}".replace(",", "X").replace(".", ",").replace("X", ".")


def _mensagem_de_erro(e):
    """Traduz o erro técnico em algo que o usuário entende e sabe o que fazer."""
    texto = str(e)
    if isinstance(e, ValueError):
        return texto
    if isinstance(e, ValidationError):
        return "O modelo respondeu fora do formato esperado mesmo depois de duas correções. Tente de novo ou use uma foto mais nítida."
    if "429" in texto or "quota" in texto.lower() or "RESOURCE_EXHAUSTED" in texto:
        return "O limite de uso do plano gratuito foi atingido. Espere um minuto e tente de novo."
    if "Nenhuma chave" in texto or "401" in texto or "API key" in texto:
        return "A chave da API não foi encontrada ou é inválida. Confira o arquivo .env (veja o README)."
    if "timed out" in texto.lower() or "timeout" in texto.lower() or "Connection" in texto:
        return "Não consegui falar com o modelo (sem internet ou serviço fora do ar). Tente de novo em instantes."
    return f"Algo deu errado ao ler o comprovante ({type(e).__name__}). Tente de novo; se persistir, use outra foto."


def ler(arquivo, estado):
    if not arquivo:
        raise gr.Error("Envie a foto ou o PDF de um comprovante, ou clique em um dos exemplos.", title="Nada para ler")
    try:
        vista = carregar_imagem(arquivo)
        r = ler_comprovante(arquivo)
    except Exception as e:  # noqa: BLE001 - toda falha vira mensagem para o usuário
        raise gr.Error(_mensagem_de_erro(e), title="Não foi possível ler o comprovante")

    c, d = r.comprovante, r.decisao
    if d.status == "aprovado":
        selo = ("<div style='padding:12px;border-radius:8px;background:#e6f4ea;color:#1e4620;font-size:1.1em'>"
                "<b>✔ Aprovado automaticamente</b> · dentro da política</div>")
    else:
        itens = "".join(f"<li>{m}</li>" for m in d.motivos)
        selo = ("<div style='padding:12px;border-radius:8px;background:#fdecea;color:#611a15;font-size:1.1em'>"
                f"<b>⚠ Vai para revisão do financeiro</b><ul style='margin:6px 0 0 18px'>{itens}</ul></div>")
    campos = [["Emitente", c.emitente or "— (não lido)"], ["Data", c.data or "— (não lida)"],
              ["Valor total", _brl(c.valor_total)], ["Categoria", NOMES_CATEGORIA.get(c.categoria, c.categoria)],
              ["Limite da categoria", _brl(d.limite)]]
    itens = [[i.descricao, _brl(i.valor)] for i in c.itens] or [["(nenhum item listado)", ""]]
    consumo = (f"`{r.modelo}` · {r.tok_entrada} tokens de entrada · {r.tok_saida} de saída · "
               f"{r.latencia:.1f} s · US$ {r.custo_usd:.5f}")
    estado = {"comprovante": c, "decisao": d}
    return vista, selo, campos, itens, consumo, estado, [], []


def conversar(pergunta, chat, turnos, estado):
    if not pergunta.strip():
        return "", chat, turnos, gr.skip()
    estado = estado or {}
    try:
        texto, r, reenviadas = responder_pergunta(pergunta, estado.get("comprovante"), estado.get("decisao"), turnos)
    except Exception as e:  # noqa: BLE001
        raise gr.Error(_mensagem_de_erro(e), title="Não foi possível responder")
    turnos = turnos + [Turno("user", pergunta), Turno("assistant", texto)]
    chat = chat + [{"role": "user", "content": pergunta}, {"role": "assistant", "content": texto}]
    info = (f"Memória: janela de 4 trocas ({reenviadas} mensagens reenviadas) + comprovante fixo · "
            f"{r.tok_entrada} tokens de entrada · {r.tok_saida} de saída · {r.latencia:.1f} s · "
            f"US$ {custo(r.provedor, r.tok_entrada, r.tok_saida, r.modelo):.5f}")
    return "", chat, turnos, info


with gr.Blocks(title="Leitor de comprovantes para reembolso") as demo:
    gr.Markdown("# Leitor de comprovantes para reembolso\n"
                "Fotografe o cupom ou recibo da despesa: o sistema lê emitente, data, valor e categoria, "
                "confere a política de reembolso e diz se o pedido segue direto ou vai para revisão. "
                "**Não envie documentos com dados pessoais** (CPF, endereço): as imagens vão para uma API externa.")
    if not clientes:
        gr.Markdown("> ⚠ **Nenhuma chave de API configurada.** Copie `.env.example` para `.env` e preencha a chave.")
    estado = gr.State({})
    turnos = gr.State([])
    with gr.Tab("1. Ler comprovante"):
        with gr.Row():
            with gr.Column(scale=1):
                arquivo = gr.File(label="Comprovante (foto JPG/PNG ou PDF)", file_types=["image", ".pdf"], type="filepath")
                botao = gr.Button("Ler comprovante", variant="primary")
                gr.Examples([[str(p)] for p in sorted(EXEMPLOS.glob("c*.png"))], inputs=[arquivo],
                            label="Exemplos (comprovantes fictícios)", examples_per_page=7)
            with gr.Column(scale=1):
                vista = gr.Image(label="O que o modelo recebeu", height=300, interactive=False)
                selo = gr.HTML()
                campos = gr.Dataframe(headers=["Campo", "Lido"], label="O que o sistema entendeu", interactive=False)
                itens = gr.Dataframe(headers=["Item", "Valor"], label="Itens", interactive=False)
                consumo = gr.Markdown()
    with gr.Tab("2. Perguntar sobre a despesa"):
        gr.Markdown("Pergunte sobre o comprovante lido e a política (ex.: *Por que foi para revisão?*, "
                    "*Qual o limite de transporte?*, *Quando vou receber?*).")
        chat = gr.Chatbot(label="Assistente de reembolso", height=360)
        pergunta = gr.Textbox(label="Sua pergunta", placeholder="Por que este comprovante foi para revisão?")
        info_chat = gr.Markdown()
        enviar = gr.Button("Enviar")

    # Limpa a tela antes de ler: se a leitura falhar, o resultado do comprovante anterior não fica à mostra
    botao.click(lambda: (None, "", None, None, "", {}, [], []), None,
                [vista, selo, campos, itens, consumo, estado, chat, turnos], queue=False
                ).then(ler, [arquivo, estado], [vista, selo, campos, itens, consumo, estado, chat, turnos], api_name="ler")
    enviar.click(conversar, [pergunta, chat, turnos, estado], [pergunta, chat, turnos, info_chat], api_name="perguntar")
    pergunta.submit(conversar, [pergunta, chat, turnos, estado], [pergunta, chat, turnos, info_chat])


if __name__ == "__main__":
    demo.launch(share="--share" in sys.argv, theme=gr.themes.Soft(primary_hue="teal"))
