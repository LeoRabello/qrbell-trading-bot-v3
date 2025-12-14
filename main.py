# ============================================================
# QRλBEL — Robo de Trading Institucional
# Arquivo: main.py (versão final corrigida)
# ============================================================

import MetaTrader5 as mt5
import pandas as pd
import numpy as np
import time
import sys
import os
import json
import traceback
from datetime import datetime, timedelta, date

from Estrategia.estrategia_institucional import EstrategiaInstitucionalPro

from telegram_bot import (
    robo_ativado,
    heartbeat,
    alerta,
    erro,
    abertura_trade,
    fechamento_trade
)


BASE_DIR = os.path.dirname(os.path.abspath(__file__))
LOG_DIR = os.path.join(BASE_DIR, "Logs")
os.makedirs(LOG_DIR, exist_ok=True)

# ============================================================
# Carregar Config
# ============================================================
def carregar_config():
    try:
        with open("config.json", "r", encoding="utf-8") as f:
            return json.load(f)
    except Exception as e:
        print("Erro ao carregar config.json:", e)
        sys.exit(1)

# ============================================================
# MT5 — Inicialização
# ============================================================
def iniciar_mt5(cfg):
    if not mt5.initialize(path=cfg["MT5"]["PATH"]):
        print("Erro ao iniciar MT5:", mt5.last_error())
        sys.exit(1)

    login_ok = mt5.login(
        cfg["MT5"]["LOGIN"],
        server=cfg["MT5"]["SERVER"]
    )

    if not login_ok:
        print("Erro no login MT5:", mt5.last_error())
        sys.exit(1)

    print("MT5 conectado com sucesso.")

# ============================================================
# HELPER: Obter dados do ativo
# ============================================================
def obter_dados_ativos(ativo, timeframe):
    tf = {
        1: mt5.TIMEFRAME_M1,
        5: mt5.TIMEFRAME_M5,
        15: mt5.TIMEFRAME_M15,
        30: mt5.TIMEFRAME_M30,
        60: mt5.TIMEFRAME_H1
    }.get(timeframe, mt5.TIMEFRAME_M30)

    candles = mt5.copy_rates_from_pos(ativo, tf, 0, 5000)
    if candles is None:
        return pd.DataFrame()

    df = pd.DataFrame(candles)
    df.rename(columns={
        "open": "abertura",
        "high": "maxima",
        "low": "minima",
        "close": "fechamento",
        "time": "tempo"
    }, inplace=True)

    df["tempo"] = pd.to_datetime(df["tempo"], unit="s")
    return df

# ============================================================
# SALVAR LOGS
# ============================================================
def salvar_sinal(ativo, timeframe, sinal_dict):
    path = os.path.join(LOG_DIR, f"log_sinais_{ativo}.csv")
    df = pd.DataFrame([sinal_dict])
    if not os.path.exists(path):
        df.to_csv(path, index=False)
    else:
        df.to_csv(path, index=False, mode="a", header=False)

def salvar_entrada(ativo, tipo, lote, entry, sl, tp):
    registro = {
        "time": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
        "tipo": tipo,
        "lote": lote,
        "entry": entry,
        "sl": sl,
        "tp": tp,
        "PnL": 0
    }
    path = os.path.join(LOG_DIR, f"log_trades_{ativo}.csv")
    df = pd.DataFrame([registro])
    if not os.path.exists(path):
        df.to_csv(path, index=False)
    else:
        df.to_csv(path, index=False, mode="a", header=False)

def salvar_fechamento(ativo, tipo, lucro, preco):
    registro = {
        "time": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
        "tipo": tipo,
        "PnL": lucro,
        "preco_fechado": preco
    }
    path = os.path.join(LOG_DIR, f"log_trades_{ativo}.csv")
    df = pd.DataFrame([registro])
    if not os.path.exists(path):
        df.to_csv(path, index=False)
    else:
        df.to_csv(path, index=False, mode="a", header=False)

# ============================================================
# SALVAR STATUS REALTIME — MULTIATIVO (PATCH)
# ============================================================
def salvar_status_realtime(status_dict, ativo):
    try:
        caminho = os.path.join(LOG_DIR, f"realtime_{ativo}.json")
        with open(caminho, "w", encoding="utf-8") as f:
            json.dump(status_dict, f, indent=2, ensure_ascii=False)
    except Exception as e:
        print("Erro ao salvar realtime:", e)

# ============================================================
# CALCULAR LOTE PELO RISCO
# ============================================================
def calcular_lote_risco(ativo, entry, sl, risk_pct, saldo, lot_min, lot_max):
    risco = abs(entry - sl)
    if risco <= 0:
        return 0

    valor_risco = saldo * risk_pct
    lote = valor_risco / risco

    lote = max(lote_min, min(lote, lot_max))
    return round(lote, 2)

# ============================================================
# ENVIO DE ORDENS STOP
# ============================================================
def enviar_ordem_stop(ativo, direcao, entry, sl, tp, lote, magic, cfg_mode="live"):

    tipo = mt5.ORDER_TYPE_BUY_STOP if direcao == "buy" else mt5.ORDER_TYPE_SELL_STOP

    ordem = {
        "action": mt5.TRADE_ACTION_PENDING,
        "symbol": ativo,
        "volume": lote,
        "type": tipo,
        "price": entry,
        "sl": sl,
        "tp": tp,
        "magic": magic,
        "type_time": mt5.ORDER_TIME_GTC,
        "type_filling": mt5.ORDER_FILLING_RETURN
    }

    if cfg_mode.lower() == "demo":
        print("[DEMO] Ordem enviada:", ordem)
        return True

    resultado = mt5.order_send(ordem)

    if resultado.retcode != mt5.TRADE_RETCODE_DONE:
        print("Erro ao enviar ordem:", resultado)
        return False

    return True

# ============================================================
# LOGS DE SISTEMA (alertas)
# ============================================================
def erro(msg):
    print("❌ ERRO:", msg)

def alerta(msg):
    print("⚠️ ALERTA:", msg)

def aviso_sinal(titulo, msg):
    print(f"📡 {titulo}: {msg}")

def abertura_trade(tipo, lote, entry, sl, tp):
    print(f"🟩 ABERTURA {tipo} | lote={lote} | entry={entry} | sl={sl} | tp={tp}")

def fechamento_trade(tipo, lucro, preco):
    print(f"🟥 FECHAMENTO {tipo} | lucro={lucro} | preco={preco}")

# ============================================================
# HEARTBEAT (ping do robô)
# ============================================================
def heartbeat():
    print(f"⏳ HEARTBEAT — {datetime.now().strftime('%H:%M:%S')}")


# ============================================================
# RESUMO DIÁRIO
# ============================================================
def resumo_diario(trades, lucro, winrate, drawdown):
    print(f"📘 RESUMO DIÁRIO | Trades={trades} | Lucro={lucro:.2f} | WR={winrate:.1f}% | DD={drawdown:.2f}%")


# ============================================================
# STATUS DO ROBÔ (enviado ao dashboard)
# ============================================================
def status_robo(ativo, timeframe, ultimo_candle, ultimo_trade, posicoes_abertas, saldo, equity):
    status_dict = {
        "timestamp": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
        "ativo": ativo,
        "timeframe": timeframe,
        "modo": "live",
        "saldo": saldo,
        "equity": equity,
        "ultimo_candle": str(ultimo_candle),
        "ultimo_trade": ultimo_trade,
        "posicoes_abertas": posicoes_abertas
    }

    salvar_status_realtime(status_dict)


# ============================================================
# LOOP PRINCIPAL
# ============================================================
def loop_principal(cfg):

    mode = cfg["ROBO"]["MODE"]
    magic = cfg["ROBO"]["MAGIC_NUMBER"]
    heartbeat_minutos = cfg["ROBO"]["HEARTBEAT_MINUTOS"]
    drawdown_max = cfg["ROBO"]["DRAWDOWN_MAXIMO"]

    ativos_cfg = cfg["MULTIATIVOS"]

    # =====================================
    # 🔹 CRIA UMA ESTRATÉGIA POR ATIVO (UMA VEZ)
    # =====================================
    estrategias = {}

    for ativo_cfg in ativos_cfg:
        ativo = ativo_cfg["ativo"]

        # 🔒 PERFIL BLINDADO (ATIVO → GLOBAL)
        perfil = ativo_cfg.get(
            "PERFIL_MERCADO",
            cfg["ROBO"]["PERFIL_MERCADO"]
        )

        estrategia_cfg = cfg["ESTRATEGIA"][perfil]
        estrategias[ativo] = EstrategiaInstitucionalPro(estrategia_cfg)

    # =====================================
    # 🔹 ESTADO POR ATIVO
    # =====================================
    estado = {
        ativo_cfg["ativo"]: {
            "data_atual": date.today(),
            "saldo_inicio_dia": mt5.account_info().balance,
            "trades_hoje": 0,
            "lucro_hoje": 0,
            "ganhos": 0,
            "perdas": 0,
            "historico_posicoes": set(),
            "ultimo_trade": "-",
            "ultima_vela": None
        }
        for ativo_cfg in ativos_cfg
    }

    ultimo_heartbeat = datetime.now()

    # =========================================================
    # LOOP GLOBAL DO ROBÔ
    # =========================================================
    while True:
        try:
            # -------------------------------------------------
            # HEARTBEAT GLOBAL
            # -------------------------------------------------
            if datetime.now() - ultimo_heartbeat > timedelta(minutes=heartbeat_minutos):
                heartbeat()
                ultimo_heartbeat = datetime.now()

            # =================================================
            # LOOP POR ATIVO
            # =================================================
            for ativo_cfg in ativos_cfg:
                try:
                    ativo     = ativo_cfg["ativo"]
                    timeframe = ativo_cfg["timeframe"]
                    risk_pct  = ativo_cfg["RISK_PCT"]
                    lot_min   = ativo_cfg["LOT_MIN"]
                    lot_max   = ativo_cfg["LOT_MAX"]
                    max_trades_dia = ativo_cfg.get("MAX_TRADES_DIA", 999)

                    # 🔒 PERFIL BLINDADO
                    perfil = ativo_cfg.get(
                        "PERFIL_MERCADO",
                        cfg["ROBO"]["PERFIL_MERCADO"]
                    )

                    estrategia = estrategias[ativo]
                    estrategia_cfg = cfg["ESTRATEGIA"][perfil]

                    e = estado[ativo]

                    # ---------------------------------------------
                    # HEARTBEAT REALTIME (MULTIATIVO)
                    # ---------------------------------------------
                    try:
                        acc = mt5.account_info()
                        status_dict = {
                            "timestamp": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
                            "ativo": ativo,
                            "timeframe": timeframe,
                            "modo": mode,
                            "perfil": perfil,
                            "saldo": acc.balance if acc else None,
                            "equity": acc.equity if acc else None,
                            "posicoes_abertas": len(mt5.positions_get(symbol=ativo) or []),
                            "status": "ONLINE"
                        }
                        salvar_status_realtime(status_dict, ativo)
                    except Exception as erro_rt:
                        print("Erro heartbeat realtime:", erro_rt)

                    # ---------------------------------------------
                    # RESET DIÁRIO
                    # ---------------------------------------------
                    if date.today() != e["data_atual"]:
                        win_rate = (e["ganhos"] / e["trades_hoje"] * 100) if e["trades_hoje"] > 0 else 0
                        drawdown_pct = abs((e["lucro_hoje"] / e["saldo_inicio_dia"]) * 100) if e["saldo_inicio_dia"] else 0

                        resumo_diario(
                            e["trades_hoje"],
                            e["lucro_hoje"],
                            win_rate,
                            drawdown_pct
                        )

                        e["data_atual"] = date.today()
                        e["saldo_inicio_dia"] = mt5.account_info().balance
                        e["trades_hoje"] = 0
                        e["lucro_hoje"] = 0
                        e["ganhos"] = 0
                        e["perdas"] = 0

                    # ---------------------------------------------
                    # OBTÉM DADOS
                    # ---------------------------------------------
                    df = obter_dados_ativos(ativo, timeframe)
                    if df.empty:
                        continue

                    ultima = df.iloc[-1]["tempo"]
                    preco_atual = df.iloc[-1]["fechamento"]

                    print(f"📡 QRλBEL ONLINE | {ativo} M{timeframe} | {preco_atual:.2f}")

                    # ---------------------------------------------
                    # POSIÇÕES ABERTAS / FECHADAS
                    # ---------------------------------------------
                    posicoes = mt5.positions_get(symbol=ativo)
                    abertas_ids = {p.ticket for p in posicoes} if posicoes else set()
                    fechadas = e["historico_posicoes"] - abertas_ids

                    for ticket in fechadas:
                        try:
                            deals = mt5.history_deals_get(ticket=ticket)
                            if deals:
                                lucro = sum(d.profit for d in deals)
                                tipo  = "BUY" if deals[-1].type == mt5.ORDER_TYPE_BUY else "SELL"
                                preco = deals[-1].price

                                fechamento_trade(tipo, lucro, preco)
                                salvar_fechamento(ativo, tipo, lucro, preco)

                                e["lucro_hoje"] += lucro
                                if lucro > 0:
                                    e["ganhos"] += 1
                                else:
                                    e["perdas"] += 1
                        except Exception:
                            pass

                    e["historico_posicoes"] = abertas_ids

                    # ---------------------------------------------
                    # DRAWDOWN DIÁRIO
                    # ---------------------------------------------
                    if abs(e["lucro_hoje"]) > e["saldo_inicio_dia"] * drawdown_max:
                        alerta(f"🛑 DRAWDOWN DIÁRIO ATINGIDO — {ativo}")
                        continue

                    # ---------------------------------------------
                    # DETECTAR NOVA VELA
                    # ---------------------------------------------
                    if e["ultima_vela"] is None:
                        e["ultima_vela"] = ultima

                    if ultima <= e["ultima_vela"]:
                        continue

                    e["ultima_vela"] = ultima

                    # ---------------------------------------------
                    # LIMITADOR DE TRADES
                    # ---------------------------------------------
                    if e["trades_hoje"] >= max_trades_dia:
                        alerta(f"🚫 LIMITE DIÁRIO ATINGIDO — {ativo}")
                        continue

                    # ---------------------------------------------
                    # GERAR SINAIS
                    # ---------------------------------------------
                    df_sinais = estrategia.gerar_sinais(df)
                    if df_sinais.empty:
                        continue

                    sinal = df_sinais.iloc[-1]

                    try:
                        salvar_sinal(ativo, timeframe, sinal.to_dict())
                    except Exception:
                        pass

                    # ================= LONG =================
                    if sinal.get("signal_long", 0) == 1:
                        entry = float(sinal.get("fechamento", preco_atual))
                        sl = float(sinal.get("sl_valor", float("nan")))
                        if pd.isna(sl) or sl == 0:
                            continue

                        rr = estrategia_cfg.get("RR_TARGET", 2.0)
                        tp = entry + (abs(entry - sl) * rr)

                        saldo = mt5.account_info().balance
                        lote = calcular_lote_risco(
                            ativo, entry, sl, risk_pct, saldo, lot_min, lot_max
                        )

                        if lote > 0 and enviar_ordem_stop(
                            ativo, "buy", entry, sl, tp, lote, magic, cfg_mode=mode
                        ):
                            abertura_trade("BUY", lote, entry, sl, tp)
                            salvar_entrada(ativo, "BUY", lote, entry, sl, tp)
                            e["ultimo_trade"] = "BUY"
                            e["trades_hoje"] += 1

                    # ================= SHORT =================
                    elif sinal.get("signal_short", 0) == -1:
                        entry = float(sinal.get("fechamento", preco_atual))
                        sl = float(sinal.get("sl_valor", float("nan")))
                        if pd.isna(sl) or sl == 0:
                            continue

                        rr = estrategia_cfg.get("RR_TARGET", 2.0)
                        tp = entry - (abs(sl - entry) * rr)

                        saldo = mt5.account_info().balance
                        lote = calcular_lote_risco(
                            ativo, entry, sl, risk_pct, saldo, lot_min, lot_max
                        )

                        if lote > 0 and enviar_ordem_stop(
                            ativo, "sell", entry, sl, tp, lote, magic, cfg_mode=mode
                        ):
                            abertura_trade("SELL", lote, entry, sl, tp)
                            salvar_entrada(ativo, "SELL", lote, entry, sl, tp)
                            e["ultimo_trade"] = "SELL"
                            e["trades_hoje"] += 1

                except Exception as erro_ativo:
                    print(f"Erro no ativo {ativo}:", erro_ativo)

            time.sleep(1)

        except Exception:
            erro(traceback.format_exc())
            time.sleep(5)

# ============================================================
# MAIN
# ============================================================
if __name__ == "__main__":

    inicio_robo = datetime.now()

    # --------------------------------------------
    # Carregar config
    # --------------------------------------------
    cfg = carregar_config()

    # --------------------------------------------
    # Iniciar MT5
    # --------------------------------------------
    iniciar_mt5(cfg)

    # --------------------------------------------
    # Saldo inicial
    # --------------------------------------------
    conta = mt5.account_info()
    saldo_inicial = conta.balance if conta else 0

    # --------------------------------------------
    # Log inicial por ativo
    # --------------------------------------------
    for ativo_cfg in cfg["MULTIATIVOS"]:
        print(
            f"🔧 Inicializando ativo {ativo_cfg['ativo']} | "
            f"M{ativo_cfg['timeframe']} | "
            f"RISCO={ativo_cfg.get('RISK_PCT')}"
        )

    # ============================================
    # 🔔 TELEGRAM — ROBÔ ATIVADO (STARTUP)
    # ============================================
    try:
        for ativo_cfg in cfg["MULTIATIVOS"]:
            robo_ativado(
                ativo=ativo_cfg["ativo"],
                timeframe=ativo_cfg["timeframe"],
                saldo=saldo_inicial,
                risco_pct=ativo_cfg["RISK_PCT"]
            )
    except Exception as e:
        print("Erro ao enviar Telegram de inicialização:", e)

    # ============================================
    # LOOP PRINCIPAL DO ROBÔ
    # ============================================
    try:
        loop_principal(cfg)

    except KeyboardInterrupt:
        # ----------------------------------------
        # Finalização elegante
        # ----------------------------------------
        fim_robo = datetime.now()
        tempo_online = str(fim_robo - inicio_robo).split(".")[0]

        print("\n🛑 ROBÔ FINALIZADO MANUALMENTE")
        print(f"⏱ Tempo Online: {tempo_online}")

        try:
            alerta("🛑 Robô finalizado manualmente")
        except Exception:
            pass

        for ativo_cfg in cfg["MULTIATIVOS"]:
            print(f"❌ Robo desativado: {ativo_cfg['ativo']} M{ativo_cfg['timeframe']}")

        mt5.shutdown()
        sys.exit()

    except Exception as e:
        print("Erro crítico:", e)
        try:
            erro(traceback.format_exc())
        except Exception:
            pass

        mt5.shutdown()
        sys.exit()
