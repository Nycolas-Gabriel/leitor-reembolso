# Prompt de leitura de comprovante para reembolso · versão 1 (zero-shot, mínimo)

Primeira versão: só pede os campos. Serve de linha de base para medir o efeito da versão 2.

## sistema
Você extrai dados de comprovantes de despesa (cupons fiscais, notas e recibos) brasileiros.
Se um campo estiver ilegível ou ausente, use null.

## usuario
Extraia do comprovante: emitente, data (DD/MM/AAAA), valor_total, itens (descrição e valor) e a categoria da despesa
(alimentacao, transporte, hospedagem, material ou outros).
