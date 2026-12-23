"""
Gera o histórico FICTÍCIO de vendas diárias de uma pequena rede de lojas
(3 lojas de cosméticos e perfumaria) de jan/2023 a nov/2026.

Nenhum dado real é usado. A série tem o que costuma aparecer no varejo:
crescimento ao longo do tempo, dia da semana, dias de pagamento de salário,
datas comerciais (Dia das Mães, Black Friday, Natal) e feriados com loja fechada.

Uso:
    python src/gerar_dados.py
"""
from pathlib import Path

import numpy as np
import pandas as pd

SEMENTE = 2026
INICIO, FIM = "2023-01-01", "2026-11-30"
PASTA_DADOS = Path(__file__).resolve().parents[1] / "dados"

BASE_DIARIA = 15_500  # R$ por dia no começo da série (as 3 lojas juntas)
CRESCIMENTO_ANUAL = 0.09
EFEITO_DIA_SEMANA = [0.85, 0.88, 0.92, 0.97, 1.12, 1.38, 0.62]  # seg..dom
EFEITO_MES = [0.86, 0.88, 0.95, 0.97, 1.05, 0.98, 0.96, 0.98, 0.97, 1.00, 1.05, 1.32]


def datas_comerciais(datas: pd.DatetimeIndex) -> pd.DataFrame:
    """Marca as datas que mexem nas vendas. Usada também no modelo de previsão."""
    df = pd.DataFrame(index=datas)
    dia = datas.day
    df["semana_pagamento"] = ((dia >= 5) & (dia <= 10)) | ((dia >= 20) & (dia <= 22))
    # Dia das Mães: 2º domingo de maio; efeito na semana anterior
    maes = []
    black = []
    for ano in sorted(set(datas.year)):
        domingos_maio = pd.date_range(f"{ano}-05-01", f"{ano}-05-31", freq="W-SUN")
        maes.append(domingos_maio[1])
        sextas_nov = pd.date_range(f"{ano}-11-01", f"{ano}-11-30", freq="W-FRI")
        black.append(sextas_nov[-1])
    df["semana_dia_das_maes"] = False
    for d in maes:
        df.loc[(df.index > d - pd.Timedelta(days=8)) & (df.index < d), "semana_dia_das_maes"] = True
    df["black_friday"] = False
    for d in black:
        df.loc[(df.index >= d - pd.Timedelta(days=2)) & (df.index <= d + pd.Timedelta(days=3)), "black_friday"] = True
    df["vespera_natal"] = (datas.month == 12) & (dia >= 15) & (dia <= 24)
    fechado = ((datas.month == 1) & (dia == 1)) | ((datas.month == 12) & (dia == 25))
    df["loja_fechada"] = fechado
    return df


def gerar(semente: int = SEMENTE) -> pd.DataFrame:
    rng = np.random.default_rng(semente)
    datas = pd.date_range(INICIO, FIM, freq="D")
    anos = (datas - datas[0]).days / 365.25
    flags = datas_comerciais(datas)

    venda = BASE_DIARIA * (1 + CRESCIMENTO_ANUAL) ** anos
    venda = venda * np.array(EFEITO_DIA_SEMANA)[datas.dayofweek] * np.array(EFEITO_MES)[datas.month - 1]
    venda = venda * np.where(flags["semana_pagamento"], 1.10, 1.0)
    venda = venda * np.where(flags["semana_dia_das_maes"], 1.45, 1.0)
    venda = venda * np.where(flags["black_friday"], 1.70, 1.0)
    venda = venda * np.where(flags["vespera_natal"], 1.35, 1.0)
    venda = venda * rng.lognormal(0, 0.11, len(datas))
    venda = np.where(flags["loja_fechada"], 0.0, venda)

    return pd.DataFrame({"data": datas.date, "vendas": np.round(venda, 2)})


if __name__ == "__main__":
    PASTA_DADOS.mkdir(exist_ok=True)
    base = gerar()
    caminho = PASTA_DADOS / "vendas_diarias.csv"
    base.to_csv(caminho, index=False)
    print(f"{len(base):,} dias de vendas fictícias salvos em {caminho}")
