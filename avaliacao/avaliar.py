"""Avaliação automatizada: roda o conjunto de teste e mede o acerto campo a campo.

Uso, a partir da raiz do projeto:
    python avaliacao/avaliar.py --prompt reembolso_v1
    python avaliacao/avaliar.py --prompt reembolso_v2
    python avaliacao/avaliar.py --prompt reembolso_v2 --modelo gemini-2.5-flash-lite

Cada execução grava o detalhe em avaliacao/resultados/<rotulo>.csv e acrescenta uma linha em
avaliacao/resultados/resumo.csv. A data de referência é fixa (12/12/2026) para que as regras de prazo
deem o mesmo resultado em qualquer dia.

Critério de acerto por campo:
- emitente: igual depois de normalizar (sem acento, minúsculas, só letras e números) ou similaridade >= 0,85;
- data: igual (DD/MM/AAAA); valor_total: diferença de até R$ 0,01; categoria: igual;
- status: a decisão final (aprovado/revisao) igual à esperada;
- nos campos esperados como null (comprovante ilegível), só acerta quem devolve null.
"""
import argparse
import csv
import os
import sys
import time
import unicodedata
from datetime import date
from difflib import SequenceMatcher
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(RAIZ))
HOJE = date(2026, 12, 12)
CAMPOS = ["emitente", "data", "valor_total", "categoria", "status"]


def _norm(t):
    t = unicodedata.normalize("NFKD", str(t)).encode("ascii", "ignore").decode().lower()
    return "".join(ch for ch in t if ch.isalnum())


def acertou(campo, esperado, obtido):
    if esperado is None:
        return obtido is None
    if obtido is None:
        return False
    if campo == "emitente":
        a, b = _norm(esperado), _norm(obtido)
        return a == b or SequenceMatcher(None, a, b).ratio() >= 0.85
    if campo == "valor_total":
        return abs(float(esperado) - float(obtido)) <= 0.01
    return str(esperado) == str(obtido)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--prompt", default="reembolso_v2")
    ap.add_argument("--modelo", default=None, help="modelo do Gemini (padrão: o do config)")
    ap.add_argument("--lado", type=int, default=1024, help="lado maior da imagem enviada (px); menor = imagem pior")
    ap.add_argument("--rotulo", default=None)
    ap.add_argument("--pausa", type=float, default=2.0, help="segundos entre chamadas (limite por minuto)")
    args = ap.parse_args()
    if args.modelo:
        os.environ["MODELO_GEMINI"] = args.modelo          # antes de importar src.config

    import json

    from src.config import PROVEDOR, PROVEDORES
    from src.reembolso import ler_comprovante

    modelo = PROVEDORES[PROVEDOR]["modelo"]
    rotulo = args.rotulo or f"{args.prompt}__{modelo}" + (f"__{args.lado}px" if args.lado != 1024 else "")
    casos = json.loads((RAIZ / "avaliacao" / "casos.json").read_text(encoding="utf-8"))
    pasta = RAIZ / "avaliacao" / "resultados"
    pasta.mkdir(parents=True, exist_ok=True)

    linhas, acertos = [], {c: 0 for c in CAMPOS}
    tok_in = tok_out = custo = lat = 0.0
    inventou = 0
    print(f"Avaliando {len(casos)} casos | prompt={args.prompt} | modelo={modelo}\n")
    for caso in casos:
        caminho = RAIZ / "dados" / "exemplos" / caso["arquivo"]
        try:
            r = ler_comprovante(caminho, versao_prompt=args.prompt, lado_max=args.lado, usar_cache=False, hoje=HOJE)
            c = r.comprovante
            obtido = {"emitente": c.emitente, "data": c.data, "valor_total": c.valor_total,
                      "categoria": c.categoria, "status": r.decisao.status}
            motivos = "; ".join(r.decisao.motivos)
            tok_in += r.tok_entrada; tok_out += r.tok_saida; custo += r.custo_usd; lat += r.latencia
            erro = ""
        except Exception as e:                                    # erro de API ou de validação conta como erro em tudo
            obtido = {k: None for k in CAMPOS}
            obtido["status"] = "erro"
            motivos, erro = "", f"{type(e).__name__}: {str(e)[:120]}"
        ok = {k: acertou(k, caso[k], obtido[k]) for k in CAMPOS}
        for k in CAMPOS:
            acertos[k] += ok[k]
        if caso["emitente"] is None and any(obtido[k] is not None for k in ("emitente", "data", "valor_total")):
            inventou += 1
        marca = " ".join(("OK " if ok[k] else "-- ") + k[:4] for k in CAMPOS)
        print(f"{caso['arquivo']:<28} {marca}  {erro}")
        linhas.append({"arquivo": caso["arquivo"], "nota": caso["nota"],
                       **{f"esperado_{k}": caso[k] for k in CAMPOS}, **{f"obtido_{k}": obtido[k] for k in CAMPOS},
                       **{f"ok_{k}": int(ok[k]) for k in CAMPOS}, "motivos": motivos, "erro": erro})
        time.sleep(args.pausa)

    with open(pasta / f"{rotulo}.csv", "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(linhas[0]))
        w.writeheader()
        w.writerows(linhas)

    n = len(casos)
    campos_ok = sum(acertos[k] for k in CAMPOS[:4])
    resumo = {"rotulo": rotulo, "prompt": args.prompt, "modelo": modelo, "lado_px": args.lado, "casos": n,
              **{f"acerto_{k}": round(acertos[k] / n, 3) for k in CAMPOS},
              "acuracia_campos": round(campos_ok / (4 * n), 3), "inventou_no_ilegivel": inventou,
              "tok_entrada_medio": round(tok_in / n), "tok_saida_medio": round(tok_out / n),
              "latencia_media_s": round(lat / n, 2), "custo_total_usd": round(custo, 6)}
    arq = pasta / "resumo.csv"
    novo = not arq.exists()
    with open(arq, "a", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(resumo))
        if novo:
            w.writeheader()
        w.writerow(resumo)
    print("\n" + "\n".join(f"{k:>22}: {v}" for k, v in resumo.items()))


if __name__ == "__main__":
    main()
