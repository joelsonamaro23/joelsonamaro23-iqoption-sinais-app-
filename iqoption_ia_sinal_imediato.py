import streamlit as st
import pandas as pd
import numpy as np
import time
from datetime import datetime, timedelta
import pytz
from iqoptionapi.stable_api import IQ_Option

def rsi(series, period=14):
    delta = series.diff()
    up = delta.clip(lower=0)
    down = -delta.clip(upper=0)
    ma_up = up.ewm(alpha=1/period, adjust=False).mean()
    ma_down = down.ewm(alpha=1/period, adjust=False).mean()
    rs = ma_up / ma_down
    return 100 - (100 / (1 + rs))

def ema(series, period):
    return series.ewm(span=period, adjust=False).mean()

def decidir_direcao_candle(open_, close):
    if close > open_:
        return "CALL"
    elif close < open_:
        return "PUT"
    else:
        return "NEUTRO"

def calcular_momentum(df):
    return df['close'].diff()

def calcular_zona_toques(df, threshold=3, range_perc=0.001):
    levels = []
    closes = df['close'].values
    for price in closes:
        count = sum(abs(closes - price) / price < range_perc)
        if count >= threshold:
            levels.append(price)
    return sorted(set(levels))

def esta_proximo_zona(preco_atual, zonas, range_perc=0.001):
    for zona in zonas:
        if abs(preco_atual - zona)/zona < range_perc:
            return True
    return False

def analisar_ativo(iq, ativo_selecionado):
    agora = datetime.now(pytz.timezone('America/Sao_Paulo'))

    candles_m5 = iq.get_candles(ativo_selecionado, 300, 30, time.time())
    df_m5 = pd.DataFrame(candles_m5)
    df_m5.rename(columns={'max':'high', 'min':'low', 'from':'timestamp'}, inplace=True)
    df_m5['timestamp'] = pd.to_datetime(df_m5['timestamp'], unit='s').dt.tz_localize('UTC').dt.tz_convert('America/Sao_Paulo')
    df_m5 = df_m5[['timestamp', 'open', 'close', 'high', 'low']]
    df_m5.sort_values('timestamp', inplace=True)
    df_m5['EMA20'] = ema(df_m5['close'], 20)
    df_m5['EMA50'] = ema(df_m5['close'], 50)

    tendencia = None
    if df_m5['EMA20'].iloc[-1] > df_m5['EMA50'].iloc[-1]:
        tendencia = "CALL"
    elif df_m5['EMA20'].iloc[-1] < df_m5['EMA50'].iloc[-1]:
        tendencia = "PUT"

    candles_m1 = iq.get_candles(ativo_selecionado, 60, 30, time.time())
    df_m1 = pd.DataFrame(candles_m1)
    df_m1.rename(columns={'max':'high', 'min':'low', 'from':'timestamp'}, inplace=True)
    df_m1['timestamp'] = pd.to_datetime(df_m1['timestamp'], unit='s').dt.tz_localize('UTC').dt.tz_convert('America/Sao_Paulo')
    df_m1 = df_m1[['timestamp', 'open', 'close', 'high', 'low']]
    df_m1.sort_values('timestamp', inplace=True)

    rsi_m1 = rsi(df_m1['close']).iloc[-1]
    momentum = calcular_momentum(df_m1).iloc[-1]
    open_ = df_m1['open'].iloc[-1]
    close = df_m1['close'].iloc[-1]
    direcao_candle = decidir_direcao_candle(open_, close)

    zonas = calcular_zona_toques(df_m1, threshold=3, range_perc=0.001)
    perto_zona = esta_proximo_zona(close, zonas, range_perc=0.001)

    sinal = None
    if (tendencia == "CALL" and
        direcao_candle == "CALL" and
        rsi_m1 < 50 and
        momentum > 0):
        sinal = "CALL"
    elif (tendencia == "PUT" and
          direcao_candle == "PUT" and
          rsi_m1 > 50 and
          momentum < 0):
        sinal = "PUT"

    return sinal, agora

def main():
    st.title("IA IQ Option - Sinal Imediato (Normais + OTC)")

    email = st.text_input("Email IQ Option (demo)")
    password = st.text_input("Senha IQ Option (demo)", type="password")

    ativos_normais = [
        "EURUSD", "GBPUSD", "USDJPY", "AUDUSD", "USDCAD", "USDCHF", "EURGBP",
        "EURJPY", "GBPJPY", "AUDCAD", "AUDJPY", "NZDUSD"
    ]
    ativos_otc = [
        "EURUSD-OTC", "USDJPY-OTC", "GBPUSD-OTC", "AUDUSD-OTC", "USDCAD-OTC",
        "USDCHF-OTC", "EURJPY-OTC", "GBPJPY-OTC", "AUDCAD-OTC", "AUDJPY-OTC",
        "NZDUSD-OTC"
    ]
    todos_ativos = ativos_normais + ativos_otc

    ativo_selecionado = st.selectbox("Selecione o ativo", todos_ativos)

    if st.button("Analisar e Enviar Sinal Agora"):
        if not email or not password:
            st.error("Preencha email e senha IQ Option.")
            return

        iq = IQ_Option(email, password)
        conectado, motivo = iq.connect()
        if not conectado:
            st.error(f"Falha ao conectar: {motivo}")
            return
        iq.change_balance("PRACTICE")

        with st.spinner("Analisando..."):
            sinal, agora = analisar_ativo(iq, ativo_selecionado)

        if sinal:
            entrada_hora = (agora + timedelta(minutes=1)).replace(second=0, microsecond=0)
            entrada_hora_str = entrada_hora.strftime('%H:%M:%S')
            st.success(f"SINAL IMEDIATO: {sinal} para {ativo_selecionado} — Entrada prevista para: {entrada_hora_str}")
        else:
            st.info("Sem sinal forte no momento")

if __name__ == "__main__":
    main()
