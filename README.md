# Previsão de vendas e fluxo de caixa para pequenas e médias empresas

> Projeto de portfólio com **dados fictícios**, gerados pelo próprio código. A empresa, as vendas e as despesas são inventadas.

## A pergunta de negócio

Uma pequena rede de 3 lojas de cosméticos fatura bem, mas o dono sente que **"o dinheiro some" em alguns dias do mês**. Ele quer saber:

1. **Quanto a empresa vai vender nos próximos 3 meses?**
2. **Vai faltar dinheiro no caixa em algum dia? Em qual, e por quê?**

Ter essa resposta com antecedência é o que permite negociar prazo com fornecedor, decidir se antecipa recebíveis do cartão ou programar uma compra grande sem susto.

## Os dados

- `src/gerar_dados.py` cria o histórico de vendas diárias de jan/2023 a nov/2026, com crescimento ao longo do tempo, diferença entre dias da semana, dias de pagamento de salário, Dia das Mães, Black Friday, Natal e lojas fechadas em 1º de janeiro e 25 de dezembro.
- `src/premissas.py` reúne as regras do caixa, que numa empresa real viriam do financeiro: como os clientes pagam (Pix e dinheiro na hora, débito em 1 dia, crédito em 30 dias, com as taxas da maquininha), fornecedor pago em 3 parcelas, Simples Nacional, aluguel, salários e o 13º.

## 1. O modelo de vendas, testado antes de ser usado

O modelo é uma regressão com o calendário da loja: tendência, dia da semana, mês, dias de pagamento e datas comerciais. Para saber se ele presta, treinei só com os dados até agosto de 2026 e pedi que previsse setembro a novembro, comparando com a regra que muita empresa usa: **"vender igual ao mesmo dia do ano passado"**.

![Teste do modelo](figuras/teste_do_modelo.png)

| Erro médio | Modelo | Mesmo dia do ano anterior |
|---|---|---|
| Por dia | 9,0% | 11,6% |
| Por semana | **3,8%** | 8,3% |
| No total dos 3 meses | **−1,0%** | −7,5% |

A regra do ano anterior ignora o crescimento da empresa e subestima as vendas em 7,5%. Para o caixa, esse erro faz diferença.

## 2. Previsão de vendas: dezembro a fevereiro

Para não entregar um número só, simulei 1.000 cenários a partir dos erros que o modelo já cometeu no passado:

| Mês | Pessimista (P10) | Central | Otimista (P90) |
|---|---|---|---|
| Dez/2026 | R$ 911 mil | **R$ 933 mil** | R$ 963 mil |
| Jan/2027 | R$ 544 mil | **R$ 559 mil** | R$ 574 mil |
| Fev/2027 | R$ 531 mil | **R$ 546 mil** | R$ 562 mil |

## 3. Fluxo de caixa: o dia que pede atenção

![Saldo projetado](figuras/saldo_projetado.png)

- A empresa começa dezembro com **R$ 210 mil** em conta e termina fevereiro com cerca de **R$ 415 mil**. No total, o trimestre fecha bem.
- Mas **no dia 10/12 o saldo cai para cerca de R$ 10 mil**. É quando vencem, no mesmo dia, as parcelas do fornecedor das compras de setembro, outubro e novembro (incluindo o estoque da Black Friday), cerca de R$ 353 mil, logo depois do aluguel e dos salários do dia 5.
- No cenário pessimista o saldo desse dia fica em torno de R$ 4 mil, e a chance de ficar negativo em algum dia dos 90 é de cerca de 1%. Ou seja: não falta dinheiro, mas **a folga é mínima justamente no mês de maior movimento**.

**O que eu recomendaria ao dono:**

1. Negociar com o fornecedor para que uma das parcelas de dezembro vença depois do dia 20, quando os recebíveis das vendas de novembro no crédito já entraram.
2. Deixar combinado, sem usar, um limite de antecipação de recebíveis do cartão para o começo de dezembro, como reserva.
3. Rodar a projeção todo mês com as vendas reais, para que o próximo aperto apareça com semanas de antecedência, e não no dia.

O arquivo `dados/fluxo_de_caixa_projetado.csv` traz entradas, saídas e saldo dia a dia do cenário central, pronto para virar um painel.

## Como rodar

```bash
pip install -r requirements.txt
python src/gerar_dados.py   # cria dados/vendas_diarias.csv
python src/analise.py       # testa o modelo, projeta vendas e caixa e salva os gráficos
```

Para usar com uma empresa real, basta trocar o arquivo de vendas e ajustar `src/premissas.py`.

## Estrutura

```
├── dados/
│   ├── vendas_diarias.csv               # histórico fictício de vendas
│   └── fluxo_de_caixa_projetado.csv     # resultado: caixa dia a dia (cenário central)
├── figuras/                             # gráficos usados neste README
└── src/
    ├── gerar_dados.py                   # simulação das vendas e calendário comercial
    ├── premissas.py                     # regras de recebimento e despesas
    └── analise.py                       # modelo, teste, simulação e fluxo de caixa
```

---
Feito por [Marcela Masiero](https://github.com/marcelamasiero) · [LinkedIn](https://www.linkedin.com/in/marcelacmasiero)
