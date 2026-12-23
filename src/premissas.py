"""
Premissas FICTÍCIAS do fluxo de caixa. Numa empresa real, estes números vêm
do financeiro (contas a pagar, contrato de aluguel, folha, maquininha).
"""

SALDO_INICIAL = 210_000.00         # saldo em conta em 01/12/2026
DATA_INICIO_PROJECAO = "2026-12-01"
DIAS_PROJECAO = 90

# Como os clientes pagam e quando o dinheiro cai na conta
MEIOS_PAGAMENTO = {
    #            participação, dias até cair, taxa
    "pix_dinheiro": (0.35, 0, 0.000),
    "debito":       (0.20, 1, 0.012),
    "credito":      (0.45, 30, 0.031),
}

# Saídas
CUSTO_MERCADORIA = 0.52            # % das vendas do mês que é custo de mercadoria
PARCELAS_FORNECEDOR = 3            # pago em 3 parcelas, no dia 10 dos 3 meses seguintes
IMPOSTO_SIMPLES = 0.085            # % das vendas do mês, pago no dia 20 do mês seguinte
DESPESAS_FIXAS = [
    # (descrição, valor, dia do mês)
    ("Aluguel das 3 lojas", 36_000, 5),
    ("Salários (saldo)", 62_000, 5),
    ("Salários (adiantamento)", 41_000, 20),
    ("Energia, internet e sistemas", 9_500, 15),
    ("Marketing e outras despesas", 12_000, 15),
]
DESPESAS_PONTUAIS = [
    # (descrição, valor, data)
    ("13º salário, 2ª parcela", 51_000, "2026-12-18"),
]
