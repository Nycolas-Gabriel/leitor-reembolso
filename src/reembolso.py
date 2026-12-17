"""Leitor de comprovantes para reembolso: esquema, política e decisão.

Divisão de trabalho deste projeto:
- o LLM multimodal só LÊ o comprovante (emitente, data, total, itens) e sugere a categoria;
- a DECISÃO (aprovar automaticamente ou mandar para revisão) é feita por regras em Python, abaixo,
  porque regras de política precisam ser previsíveis, auditáveis e testáveis sem chamar o modelo.

A política é fictícia (empresa "Exemplo S.A."), criada para o trabalho. O texto que o usuário lê no
chat está em dados/politica_reembolso.md; os números usados pelo código estão em LIMITES e PRAZO_DIAS.
"""
from __future__ import annotations

import time
import unicodedata
from dataclasses import dataclass, field
from datetime import date, datetime
from typing import Literal

from pydantic import Field

from src.esquemas import NotaFiscal
from src.validacao import conferir

Categoria = Literal["alimentacao", "transporte", "hospedagem", "material", "outros"]

# Limite por comprovante, em reais. Acima disso, alguém do financeiro confere.
LIMITES = {"alimentacao": 80.00, "transporte": 150.00, "hospedagem": 400.00, "material": 200.00}
PRAZO_DIAS = 60                      # comprovantes mais antigos que isso não são reembolsados sem revisão
PALAVRAS_ALCOOL = ("cerveja", "chopp", "chope", "vinho", "whisky", "vodka", "cachaca", "caipirinha", "drink")


class Comprovante(NotaFiscal):
    """O que o modelo devolve: os campos da nota fiscal (Encontro 2) mais a categoria da despesa."""
    categoria: Categoria | None = Field(
        default=None,
        description="categoria da despesa: alimentacao, transporte, hospedagem, material ou outros; null se não der para saber")


@dataclass
class Decisao:
    status: Literal["aprovado", "revisao"]
    motivos: list[str] = field(default_factory=list)
    limite: float | None = None


def _sem_acento(texto: str) -> str:
    return unicodedata.normalize("NFKD", texto).encode("ascii", "ignore").decode().lower()


def decidir(c: Comprovante, hoje: date | None = None) -> Decisao:
    """Aplica a política. Qualquer motivo manda o comprovante para revisão humana."""
    hoje = hoje or date.today()
    motivos = list(conferir(c))                       # regras do Encontro 2: campos, data futura, soma, valor alto
    if c.categoria is None:
        motivos.append("categoria não identificada")
    elif c.categoria == "outros":
        motivos.append("categoria 'outros' sempre passa por revisão")
    limite = LIMITES.get(c.categoria or "")
    if limite is not None and c.valor_total is not None and c.valor_total > limite:
        motivos.append(f"valor acima do limite da categoria (R$ {limite:.2f})".replace(".", ","))
    try:
        dia = datetime.strptime(c.data or "", "%d/%m/%Y").date()
        if (hoje - dia).days > PRAZO_DIAS:
            motivos.append(f"comprovante com mais de {PRAZO_DIAS} dias")
    except ValueError:
        pass                                          # data inválida já entrou pelo conferir()
    if any(p in _sem_acento(i.descricao) for i in c.itens for p in PALAVRAS_ALCOOL):
        motivos.append("item com bebida alcoólica (não reembolsável)")
    return Decisao("revisao" if motivos else "aprovado", motivos, limite)


@dataclass
class Resultado:
    comprovante: Comprovante | None
    decisao: Decisao | None
    tok_entrada: int = 0
    tok_saida: int = 0
    latencia: float = 0.0
    custo_usd: float = 0.0
    modelo: str = ""
    erro: str | None = None


def ler_comprovante(caminho_imagem, versao_prompt="reembolso_v2", lado_max=1024, usar_cache=True,
                    hoje: date | None = None) -> Resultado:
    """Pipeline completo: imagem -> LLM (JSON validado pelo Pydantic) -> regras da política."""
    from src.cliente import chamar_modelo
    from src.midia import mensagem
    from src.prompts import carregar
    from src.uso import custo

    sistema, usuario = carregar(versao_prompt)
    imagem = carregar_imagem(caminho_imagem)
    inicio = time.time()
    r = chamar_modelo(mensagem(usuario, [imagem], lado_max=lado_max), esquema=Comprovante, sistema=sistema,
                      max_tokens=800, usar_cache=usar_cache, etiqueta=f"reembolso-{versao_prompt}")
    comp = r.conteudo
    return Resultado(comp, decidir(comp, hoje), r.tok_entrada, r.tok_saida, r.latencia or (time.time() - inicio),
                     custo(r.provedor, r.tok_entrada, r.tok_saida, r.modelo), r.modelo)


def carregar_imagem(caminho):
    """Abre a foto do comprovante. Para PDF, usa a primeira página renderizada como imagem.

    Levanta ValueError com uma mensagem para o usuário quando o arquivo não é imagem nem PDF.
    """
    from pathlib import Path

    from PIL import Image, UnidentifiedImageError

    caminho = Path(caminho)
    if caminho.suffix.lower() == ".pdf":
        import fitz
        try:
            doc = fitz.open(str(caminho))
        except Exception as e:
            raise ValueError("Não consegui abrir o PDF. Ele pode estar corrompido ou protegido por senha.") from e
        if len(doc) == 0:
            raise ValueError("O PDF não tem páginas.")
        pix = doc[0].get_pixmap(dpi=130)
        return Image.frombytes("RGB", (pix.width, pix.height), pix.samples)
    try:
        return Image.open(caminho).convert("RGB")
    except (UnidentifiedImageError, OSError) as e:
        raise ValueError("Formato não reconhecido. Envie uma foto (JPG ou PNG) ou um PDF.") from e


def responder_pergunta(pergunta, comprovante: Comprovante | None, decisao: Decisao | None, turnos, max_turnos=4):
    """Chat sobre a despesa. Memória: janela das últimas max_turnos trocas + comprovante fixo no sistema.

    turnos: lista de src.contexto.Turno já trocados (a interface guarda e devolve).
    Devolve (texto da resposta, objeto Resposta do cliente, número de mensagens reenviadas).
    """
    import json
    from pathlib import Path

    from src.cliente import chamar_modelo
    from src.contexto import montar_historico
    from src.prompts import carregar

    sistema, usuario = carregar("chat_reembolso_v1")
    politica = (Path(__file__).resolve().parents[1] / "dados" / "politica_reembolso.md").read_text(encoding="utf-8")
    dados = json.dumps(comprovante.model_dump(), ensure_ascii=False) if comprovante else "(nenhum comprovante lido ainda)"
    dec = (f"{decisao.status}: " + ("; ".join(decisao.motivos) or "nenhum problema")) if decisao else "(sem decisão)"
    sistema = sistema.replace("{politica}", politica).replace("{comprovante}", dados).replace("{decisao}", dec)
    historico = montar_historico(turnos, "janela", max_turnos=max_turnos, imagens_recentes=0)
    r = chamar_modelo(usuario.replace("{pergunta}", pergunta), sistema=sistema, historico=historico,
                      max_tokens=400, etiqueta="reembolso-chat")
    return str(r.conteudo).strip(), r, len(historico)
