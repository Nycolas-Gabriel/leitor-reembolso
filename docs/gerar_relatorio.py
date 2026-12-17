"""Gera o relatório do Trabalho Orientado (docs/relatorio.html e docs/Relatorio_Leitor_Reembolso.pdf).

Os números das tabelas são lidos de avaliacao/resultados/resumo.csv, nunca digitados à mão.
Uso: python docs/gerar_relatorio.py --repo https://github.com/usuario/leitor-reembolso
"""
import argparse
import csv
import subprocess
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[1]
DOCS = RAIZ / "docs"
PRECO = {"gemini-2.5-flash": (0.30, 2.50), "gemini-2.5-flash-lite": (0.10, 0.40)}   # US$ por milhão (entrada, saída)
CHROME = [r"C:\Program Files\Google\Chrome\Application\chrome.exe",
          r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe"]


def pct(x):
    return f"{float(x) * 100:.0f}%"


def brl(x, casas=2):
    return f"{x:,.{casas}f}".replace(",", "X").replace(".", ",").replace("X", ".")


def tabela_resultados(linhas):
    cab = ("<tr><th>Prompt</th><th>Modelo</th><th>Imagem</th><th>Emitente</th><th>Data</th><th>Valor</th>"
           "<th>Categoria</th><th>Decisão</th><th>Inventou no ilegível</th><th>Tokens entrada / saída</th>"
           "<th>Latência</th><th>Custo dos 14</th></tr>")
    corpo = ""
    for r in linhas:
        corpo += (f"<tr><td>{r['prompt'].replace('reembolso_', '')}</td><td>{r['modelo'].replace('gemini-', '')}</td>"
                  f"<td>{r['lado_px']} px</td><td>{pct(r['acerto_emitente'])}</td><td>{pct(r['acerto_data'])}</td>"
                  f"<td>{pct(r['acerto_valor_total'])}</td><td>{pct(r['acerto_categoria'])}</td>"
                  f"<td><b>{pct(r['acerto_status'])}</b></td><td>{r['inventou_no_ilegivel']}</td>"
                  f"<td>{r['tok_entrada_medio']} / {r['tok_saida_medio']}</td><td>{brl(float(r['latencia_media_s']))} s</td>"
                  f"<td>US$ {brl(float(r['custo_total_usd']), 4)}</td></tr>")
    return f"<table class='num'>{cab}{corpo}</table>"


def erros_por_caso(rotulo):
    arq = RAIZ / "avaliacao" / "resultados" / f"{rotulo}.csv"
    if not arq.exists():
        return []
    saida = []
    for r in csv.DictReader(open(arq, encoding="utf-8")):
        errados = [k for k in ("emitente", "data", "valor_total", "categoria", "status") if r[f"ok_{k}"] == "0"]
        if errados:
            det = ", ".join(f"{k} (esperado {r['esperado_' + k] or 'null'}, lido {r['obtido_' + k] or 'null'})" for k in errados)
            saida.append(f"{r['arquivo']}: {det}")
    return saida


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--repo", required=True)
    args = ap.parse_args()
    linhas = list(csv.DictReader(open(RAIZ / "avaliacao" / "resultados" / "resumo.csv", encoding="utf-8")))
    linhas.sort(key=lambda r: (-int(r["lado_px"]), r["modelo"], r["prompt"]))
    por = {(r["prompt"], r["modelo"], r["lado_px"]): r for r in linhas}

    # Custo mensal a partir do consumo medido (prompt v2, modelo lite, imagem de 1024 px)
    lite = por.get(("reembolso_v2", "gemini-2.5-flash-lite", "1024"))
    flash = por.get(("reembolso_v2", "gemini-2.5-flash", "1024"))
    ent, sai = int(lite["tok_entrada_medio"]), int(lite["tok_saida_medio"])
    c_leitura = (ent * PRECO["gemini-2.5-flash-lite"][0] + sai * PRECO["gemini-2.5-flash-lite"][1]) / 1e6
    c_leitura_f = (int(flash["tok_entrada_medio"]) * PRECO["gemini-2.5-flash"][0]
                   + int(flash["tok_saida_medio"]) * PRECO["gemini-2.5-flash"][1]) / 1e6
    chat_ent, chat_sai = 1100, 60          # pergunta com política + comprovante + janela de 4 trocas (medido: 653 a 673 só com 1 troca)
    c_chat = (chat_ent * 0.10 + chat_sai * 0.40) / 1e6
    usuarios, comprov, perguntas = 200, 15, 2
    leituras = usuarios * comprov
    msgs = leituras * perguntas
    total = leituras * c_leitura + msgs * c_chat
    total_f = leituras * c_leitura_f + msgs * c_chat

    erros_320 = []
    for chave in [("reembolso_v1", "gemini-2.5-flash", "320"), ("reembolso_v2", "gemini-2.5-flash", "320")]:
        r = por.get(chave)
        if r:
            erros_320.append((f"{chave[0].replace('reembolso_', '')} · {chave[1].replace('gemini-', '')}",
                              erros_por_caso(r["rotulo"])))
    lista_320 = "".join(f"<li><b>{nome}</b>: " + ("nenhum erro" if not e else "; ".join(e)) + "</li>"
                        for nome, e in erros_320)

    html = (DOCS / "relatorio_modelo.html").read_text(encoding="utf-8")
    trocas = {
        "{REPO}": args.repo,
        "{TABELA_RESULTADOS}": tabela_resultados(linhas),
        "{ERROS_320}": lista_320 or "<li>(sem execução com imagem reduzida)</li>",
        "{ENT}": str(ent), "{SAI}": str(sai),
        "{C_LEITURA}": brl(c_leitura, 6), "{C_LEITURA_F}": brl(c_leitura_f, 6), "{C_CHAT}": brl(c_chat, 6),
        "{USUARIOS}": str(usuarios), "{COMPROV}": str(comprov), "{PERGUNTAS}": str(perguntas),
        "{LEITURAS}": brl(leituras, 0), "{MSGS}": brl(msgs, 0),
        "{C_LEIT_MES}": brl(leituras * c_leitura, 2), "{C_CHAT_MES}": brl(msgs * c_chat, 2),
        "{TOTAL}": brl(total, 2), "{TOTAL_F}": brl(total_f, 2),
        "{CHAT_ENT}": str(chat_ent), "{CHAT_SAI}": str(chat_sai),
        "{DISCUSSAO_320}": (DOCS / "discussao_320.html").read_text(encoding="utf-8")
        if (DOCS / "discussao_320.html").exists() else "",
    }
    for k, v in trocas.items():
        html = html.replace(k, v)
    saida = DOCS / "relatorio.html"
    saida.write_text(html, encoding="utf-8")
    pdf = DOCS / "Relatorio_Leitor_Reembolso.pdf"
    navegador = next(p for p in CHROME if Path(p).exists())
    subprocess.run([navegador, "--headless=new", "--disable-gpu", "--no-pdf-header-footer",
                    f"--print-to-pdf={pdf}", saida.as_uri()], check=True, capture_output=True, timeout=120)
    print("gerado:", pdf)


if __name__ == "__main__":
    main()
