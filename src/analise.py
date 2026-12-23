"""
Previsão de vendas e de fluxo de caixa para os próximos 90 dias.

Etapas:
  1. Modelo de vendas diárias (regressão com calendário: tendência, dia da semana,
     mês, dias de pagamento e datas comerciais)
  2. Teste do modelo nos 3 últimos meses conhecidos, contra a regra simples
     "mesmo dia do ano passado"
  3. Previsão de dez/2026 a fev/2027 com faixa de incerteza (simulação)
  4. Fluxo de caixa diário: quando o dinheiro entra (Pix, débito, crédito) e
     quando sai (fornecedor, impostos, folha, aluguel), e os dias de risco

Uso:
    python src/analise.py
"""
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.dates as mdates
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from sklearn.linear_model import LinearRegression

import premissas as P
from gerar_dados import datas_comerciais

RAIZ = Path(__file__).resolve().parents[1]
N_SIMULACOES = 1000
SEMENTE = 11


# ---------------------------------------------------------------- modelo de vendas
def variaveis(datas: pd.DatetimeIndex, data_ref: pd.Timestamp) -> pd.DataFrame:
    X = datas_comerciais(datas).drop(columns="loja_fechada").astype(float)
    X["tendencia_anos"] = (datas - data_ref).days / 365.25
    for d in range(6):  # domingo fica como referência
        X[f"dia_semana_{d}"] = (datas.dayofweek == d).astype(float)
    for m in range(1, 12):  # dezembro fica como referência
        X[f"mes_{m}"] = (datas.month == m).astype(float)
    return X


def ajustar(historico: pd.Series):
    aberto = historico[historico > 0]
    data_ref = historico.index[0]
    X = variaveis(aberto.index, data_ref)
    modelo = LinearRegression().fit(X, np.log(aberto.values))
    residuos = pd.Series(np.log(aberto.values) - modelo.predict(X), index=aberto.index)
    return modelo, data_ref, residuos


def prever(modelo, data_ref, datas: pd.DatetimeIndex) -> pd.Series:
    previsto = np.exp(modelo.predict(variaveis(datas, data_ref)))
    fechado = datas_comerciais(datas)["loja_fechada"].values
    return pd.Series(np.where(fechado, 0.0, previsto), index=datas)


def semanas_completas(serie: pd.Series) -> pd.Series:
    agg = serie.resample("W").agg(["sum", "count"])
    return agg.loc[agg["count"] == 7, "sum"]


def mape(real: pd.Series, previsto: pd.Series) -> float:
    m = real > 0
    return float(np.mean(np.abs(real[m] - previsto[m]) / real[m]))


def backtest(vendas: pd.Series, inicio_teste: str):
    treino = vendas[vendas.index < inicio_teste]
    teste = vendas[vendas.index >= inicio_teste]
    modelo, data_ref, _ = ajustar(treino)
    previsto = prever(modelo, data_ref, teste.index)
    # Regra simples que muita empresa usa: mesmo dia da semana do ano anterior (364 dias antes)
    ingenuo = vendas.shift(364).reindex(teste.index)
    semanal = semanas_completas
    return {
        "MAPE diário - modelo": mape(teste, previsto),
        "MAPE diário - ano anterior": mape(teste, ingenuo),
        "MAPE semanal - modelo": mape(semanal(teste), semanal(previsto)),
        "MAPE semanal - ano anterior": mape(semanal(teste), semanal(ingenuo)),
        "erro no total do período - modelo": previsto.sum() / teste.sum() - 1,
        "erro no total do período - ano anterior": ingenuo.sum() / teste.sum() - 1,
    }, teste, previsto, ingenuo


def simular_vendas(previsto: pd.Series, residuos: pd.Series, n: int, rng) -> np.ndarray:
    """Bootstrap em blocos de 7 dias dos erros do modelo (mantém semanas boas e ruins juntas)."""
    h = len(previsto)
    r = residuos.values
    sims = np.empty((n, h))
    for i in range(n):
        inicios = rng.integers(0, len(r) - 7, size=int(np.ceil(h / 7)))
        bloco = np.concatenate([r[s : s + 7] for s in inicios])[:h]
        sims[i] = previsto.values * np.exp(bloco)
    return sims


# ---------------------------------------------------------------- fluxo de caixa
def fluxo_de_caixa(vendas: pd.Series, inicio: pd.Timestamp, dias: int) -> pd.DataFrame:
    """`vendas` precisa cobrir dos 3 meses anteriores ao início até o fim da projeção."""
    datas = pd.date_range(inicio, periods=dias, freq="D")
    fluxo = pd.DataFrame(0.0, index=datas, columns=["entradas", "saidas"])

    # Entradas: cada meio de pagamento cai na conta com seu prazo e sua taxa
    for participacao, prazo, taxa in P.MEIOS_PAGAMENTO.values():
        recebido = (vendas * participacao * (1 - taxa)).shift(prazo, freq="D")
        fluxo["entradas"] += recebido.reindex(datas, fill_value=0.0)

    # Saídas proporcionais às vendas do mês anterior
    vendas_mes = vendas.resample("MS").sum()
    for d in datas:
        mes_anterior = (d.to_period("M") - 1).to_timestamp()
        base = vendas_mes.get(mes_anterior, 0.0)
        if d.day == 10:
            # Fornecedor: mercadoria vendida no mês M é paga em 3 parcelas (30, 60 e 90 dias)
            for k in range(1, P.PARCELAS_FORNECEDOR + 1):
                mes = (d.to_period("M") - k).to_timestamp()
                fluxo.loc[d, "saidas"] += vendas_mes.get(mes, 0.0) * P.CUSTO_MERCADORIA / P.PARCELAS_FORNECEDOR
        if d.day == 20:
            fluxo.loc[d, "saidas"] += base * P.IMPOSTO_SIMPLES
        for _, valor, dia in P.DESPESAS_FIXAS:
            if d.day == dia:
                fluxo.loc[d, "saidas"] += valor
    for _, valor, data in P.DESPESAS_PONTUAIS:
        if pd.Timestamp(data) in fluxo.index:
            fluxo.loc[pd.Timestamp(data), "saidas"] += valor

    fluxo["saldo"] = P.SALDO_INICIAL + (fluxo["entradas"] - fluxo["saidas"]).cumsum()
    return fluxo


# ---------------------------------------------------------------- gráficos
def formatar_reais(ax):
    ax.yaxis.set_major_formatter(plt.FuncFormatter(lambda v, _: f"R$ {v / 1000:,.0f} mil".replace(",", ".")))


def grafico_backtest(teste, previsto, ingenuo, caminho):
    fig, ax = plt.subplots(figsize=(9, 3.6))
    s = semanas_completas
    ax.plot(s(teste), color="#222", lw=2, label="Real")
    ax.plot(s(previsto), color="#2a6f97", lw=2, label="Modelo")
    ax.plot(s(ingenuo), color="#e07a5f", lw=1.5, ls="--", label="Mesmo dia do ano anterior")
    formatar_reais(ax)
    ax.set_title("Teste do modelo: vendas semanais de set a nov/2026 (dados fictícios)", loc="left")
    ax.legend(frameon=False)
    ax.xaxis.set_major_formatter(mdates.DateFormatter("%d/%m"))
    ax.spines[["top", "right"]].set_visible(False)
    fig.tight_layout()
    fig.savefig(caminho, dpi=150)
    plt.close(fig)


def grafico_caixa(saldos: np.ndarray, datas, caminho):
    p10, p50, p90 = np.percentile(saldos, [10, 50, 90], axis=0)
    fig, ax = plt.subplots(figsize=(9, 4))
    ax.fill_between(datas, p10, p90, color="#2a6f97", alpha=0.18, label="80% dos cenários")
    ax.plot(datas, p50, color="#2a6f97", lw=2, label="Cenário central")
    ax.axhline(0, color="#c0392b", lw=1, ls="--")
    risco = p10 < 0
    if risco.any():
        ax.fill_between(datas, p10, 0, where=risco, color="#c0392b", alpha=0.35, label="Risco de saldo negativo")
    i_min = int(np.argmin(p50))
    ax.annotate(f"Ponto crítico: {datas[i_min]:%d/%m}\nparcelas do fornecedor", xy=(datas[i_min], p50[i_min]),
                xytext=(datas[i_min] + pd.Timedelta(days=8), p50[i_min] + 60_000), fontsize=9,
                arrowprops=dict(arrowstyle="->", color="#444"))
    formatar_reais(ax)
    ax.xaxis.set_major_formatter(mdates.DateFormatter("%d/%m"))
    ax.set_title("Saldo de caixa projetado: dez/2026 a fev/2027 (dados fictícios)", loc="left")
    ax.legend(frameon=False, loc="upper left")
    ax.spines[["top", "right"]].set_visible(False)
    fig.tight_layout()
    fig.savefig(caminho, dpi=150)
    plt.close(fig)


# ---------------------------------------------------------------- execução
def main():
    vendas = pd.read_csv(RAIZ / "dados" / "vendas_diarias.csv", parse_dates=["data"]).set_index("data")["vendas"]
    vendas = vendas.asfreq("D")
    figuras = RAIZ / "figuras"
    figuras.mkdir(exist_ok=True)
    rng = np.random.default_rng(SEMENTE)

    print("\n=== 1 e 2. Teste do modelo (treina até ago/2026, prevê set a nov/2026) ===")
    metricas, teste, previsto_teste, ingenuo = backtest(vendas, "2026-09-01")
    for nome, valor in metricas.items():
        print(f"{nome}: {valor:+.1%}" if "total" in nome else f"{nome}: {valor:.1%}")
    grafico_backtest(teste, previsto_teste, ingenuo, figuras / "teste_do_modelo.png")

    print("\n=== 3. Previsão de vendas dos próximos 90 dias ===")
    modelo, data_ref, residuos = ajustar(vendas)
    inicio = pd.Timestamp(P.DATA_INICIO_PROJECAO)
    datas_futuras = pd.date_range(inicio, periods=P.DIAS_PROJECAO, freq="D")
    previsto = prever(modelo, data_ref, datas_futuras)
    sims = simular_vendas(previsto, residuos, N_SIMULACOES, rng)
    mensal = pd.DataFrame(sims.T, index=datas_futuras).resample("MS").sum()
    resumo = pd.DataFrame({
        "pessimista (P10)": mensal.quantile(0.10, axis=1),
        "central (P50)": mensal.quantile(0.50, axis=1),
        "otimista (P90)": mensal.quantile(0.90, axis=1),
    })
    resumo.index = resumo.index.strftime("%b/%Y")
    print(resumo.round(-2).to_string())

    print("\n=== 4. Fluxo de caixa ===")
    historico_recente = vendas[vendas.index >= (inicio.to_period("M") - 3).to_timestamp()]
    saldos = np.empty((N_SIMULACOES, P.DIAS_PROJECAO))
    for i in range(N_SIMULACOES):
        serie = pd.concat([historico_recente, pd.Series(sims[i], index=datas_futuras)])
        saldos[i] = fluxo_de_caixa(serie, inicio, P.DIAS_PROJECAO)["saldo"].values
    central = fluxo_de_caixa(pd.concat([historico_recente, previsto]), inicio, P.DIAS_PROJECAO)
    central.round(2).to_csv(RAIZ / "dados" / "fluxo_de_caixa_projetado.csv", index_label="data")

    prob_negativo = (saldos < 0).mean(axis=0)
    p10 = np.percentile(saldos, 10, axis=0)
    dia_min = datas_futuras[np.argmin(np.percentile(saldos, 50, axis=0))]
    print(f"Saldo inicial: R$ {P.SALDO_INICIAL:,.0f}")
    print(f"Menor saldo no cenário central: R$ {central['saldo'].min():,.0f} em {central['saldo'].idxmin():%d/%m/%Y}")
    print(f"Menor saldo no cenário pessimista (P10): R$ {p10.min():,.0f} em {datas_futuras[np.argmin(p10)]:%d/%m/%Y}")
    print(f"Chance de o saldo ficar negativo em algum dia dos 90: {(saldos.min(axis=1) < 0).mean():.0%}")
    risco = pd.Series(prob_negativo, index=datas_futuras)
    dias_risco = risco[risco >= 0.10]
    if len(dias_risco):
        print(f"Dias com 10% ou mais de chance de saldo negativo: {dias_risco.index[0]:%d/%m} a {dias_risco.index[-1]:%d/%m} "
              f"(pico de {dias_risco.max():.0%} em {dias_risco.idxmax():%d/%m})")
    print(f"Saldo no fim do período (cenário central): R$ {central['saldo'].iloc[-1]:,.0f}")
    grafico_caixa(saldos, datas_futuras, figuras / "saldo_projetado.png")


if __name__ == "__main__":
    main()
