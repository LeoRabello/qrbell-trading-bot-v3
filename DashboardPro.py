# DashboardPro.py — Versão Institucional Final
# COMPLETO — ROBUSTO — OTIMIZADO — COM REFRESH AUTOMÁTICO — LAYOUT PREMIUM

import streamlit as st
import pandas as pd
import numpy as np
import plotly.express as px
import plotly.graph_objects as go
import json
import os
import time
from datetime import datetime

# ================================================================
# CONFIGURAÇÃO GLOBAL
# ================================================================
LOG_PATH = r"C:/Users/oi/Documents/Robo_Forex_v2/Robo_ForexMT5/Src/Logs"
ATIVOS = ["BTCUSD", "XAUUSD", "US100"]

st.set_page_config(
    page_title="Dashboard Institucional QRλBEL",
    layout="wide",
    initial_sidebar_state="expanded",
)

# ================================================================
# CSS INSTITUCIONAL (mantendo aparência original + melhorias discretas)
# ================================================================
st.markdown(
    """
    <style>
        body { background: #0d1117; color: white; }
        .card { padding:16px; border-radius:12px; background:#111827; border:1px solid #1f2a40; box-shadow:0 0 10px #0A84FF33; }
        .kpi-title { font-size:13px; color:#9aa4b2; }
        .kpi-value { font-size:22px; font-weight:700; }
        .logo-img { max-width:300px; }
        h1 { text-align:center; color:#0A84FF; text-shadow:0 0 12px #0A84FF; }
    </style>
    """,
    unsafe_allow_html=True,
)

# ================================================================
# FUNÇÕES DE LEITURA COM TRATAMENTO ROBUSTO
# ================================================================
def safe_read_json(path):
    try:
        with open(path, "r", encoding="utf-8") as f:
            return json.load(f)
    except Exception:
        return {}


def safe_read_csv(path):
    try:
        return pd.read_csv(path)
    except Exception:
        return pd.DataFrame()


def carregar_realtime(ativo):
    filename = f"realtime_{ativo}.json"
    return safe_read_json(os.path.join(LOG_PATH, filename))


def carregar_log_trades(ativo):
    return safe_read_csv(os.path.join(LOG_PATH, f"log_trades_{ativo}.csv"))


def carregar_log_sinais(ativo):
    return safe_read_csv(os.path.join(LOG_PATH, f"log_sinais_{ativo}.csv"))

# ================================================================
# KPIs PROFISSIONAIS
# ================================================================
def calcular_kpis(df):
    if df is None or df.empty:
        return dict(total=0, winrate=0.0, lucro=0.0, dd=0.0, pf=0.0, expectancy=0.0, media_win=0.0, media_loss=0.0)

    df = df.copy()
    if "PnL" not in df.columns:
        # normalizar possíveis nomes
        for col in df.columns:
            if col.lower() in ("lucro","profit","pnl","resultado"):
                df["PnL"] = pd.to_numeric(df[col], errors="coerce").fillna(0.0)
                break
    else:
        df["PnL"] = pd.to_numeric(df["PnL"], errors="coerce").fillna(0.0)

    total = len(df)
    wins = df[df["PnL"] > 0]
    losses = df[df["PnL"] < 0]

    lucro = float(df["PnL"].sum())
    winrate = float((len(wins) / total) * 100) if total > 0 else 0.0

    curve = df["PnL"].cumsum()
    dd = float((curve.cummax() - curve).max()) if not curve.empty else 0.0

    pf = float(wins["PnL"].sum() / abs(losses["PnL"].sum())) if not losses.empty else 0.0
    media_win = float(wins["PnL"].mean()) if not wins.empty else 0.0
    media_loss = float(losses["PnL"].mean()) if not losses.empty else 0.0

    gain_avg = media_win
    loss_avg = abs(media_loss)
    expectancy = float(gain_avg * (winrate / 100.0) - loss_avg * (1 - winrate / 100.0))

    return dict(total=total, winrate=winrate, lucro=lucro, dd=dd, pf=pf, expectancy=expectancy, media_win=media_win, media_loss=media_loss)

# ================================================================
# HEADER — LOGO (mantido exatamente o visual original) + TÍTULO
# ================================================================
col_logo, col_title, col_spacer = st.columns([1,5,1])
with col_logo:
    # tentar carregar logo local / fallback para URL
    logo_local = os.path.join(os.path.dirname(__file__), "logo.png") if '__file__' in globals() else "logo.png"
    if os.path.exists(logo_local):
        st.image(logo_local, use_container_width=False, width=300)
    else:
        # imagem externa preservada do layout original
        st.image("https://i.imgur.com/7QFZMNp.png", use_container_width=False, width=300)

with col_title:
    st.markdown("""
    <h1>QRλBEL — Painel Institucional de Trading</h1>
    <p style='text-align:center; color:#9aa4b2; margin-top:-12px;'>Sistema Proprietário • Monitoramento Profissional em Tempo Real</p>
    """, unsafe_allow_html=True)

# ============================
# SELEÇÃO DE ATIVO
# ============================
st.sidebar.subheader("📌 Selecionar Ativo")

ativos_disponiveis = ["BTCUSD", "XAUUSD", "US100"]
ativo_escolhido = st.sidebar.selectbox("Ativo", ativos_disponiveis)

# ============================
# CARREGAMENTO MULTIATIVO
# ============================
dados = carregar_realtime(ativo_escolhido)
log_trades = carregar_log_trades(ativo_escolhido)
log_sinais = carregar_log_sinais(ativo_escolhido)

# ================================================================
# CARDS SUPERIORES (mantidos no layout original)
# ================================================================
colA, colB, colC, colD = st.columns(4)

# STATUS DO ROBÔ (ONLINE / OFFLINE baseado em atualização real)

status = "OFFLINE"

if dados and "timestamp" in dados:
    try:
        ultimo_update = datetime.strptime(
            dados["timestamp"],
            "%Y-%m-%d %H:%M:%S"
        )

        # considera ONLINE se atualizou nos últimos 30 segundos
        if (datetime.now() - ultimo_update).total_seconds() < 30:
            status = "ONLINE"

    except Exception:
        status = "OFFLINE"

cor_status = "#2ecc71" if status == "ONLINE" else "#e74c3c"

with colA:
    st.markdown(f"""
    <div class='card'>
        <div class='kpi-title'>STATUS DO ROBÔ</div>
        <div class='kpi-value' style='color:{cor_status};'>{status}</div>
    </div>
    """, unsafe_allow_html=True)

# PERFIL
perfil = dados.get("perfil") or dados.get("perfil_mercado") or dados.get("market_profile") or "—"
with colB:
    st.markdown(f"""
    <div class='card'>
        <div class='kpi-title'>PERFIL</div>
        <div class='kpi-value' style='color:#1e90ff;'>{perfil}</div>
    </div>
    """, unsafe_allow_html=True)

# MODO
modo = dados.get("modo") or dados.get("MODE") or "LIVE"
with colC:
    st.markdown(f"""
    <div class='card'>
        <div class='kpi-title'>MODO</div>
        <div class='kpi-value' style='color:#9b59b6;'>{modo}</div>
    </div>
    """, unsafe_allow_html=True)

# SALDO
saldo = dados.get("saldo") or dados.get("account_balance") or "—"
with colD:
    st.markdown(f"""
    <div class='card'>
        <div class='kpi-title'>SALDO</div>
        <div class='kpi-value' style='color:#f1c40f;'>{saldo}</div>
    </div>
    """, unsafe_allow_html=True)

# ================================================================
# ÚLTIMO SINAL — PRESERVANDO LAYOUT E CAMPOS ORIGINAIS
# ================================================================
st.markdown("---")
st.subheader("📡 Último Sinal")

if log_sinais is None or log_sinais.empty:
    st.info("Nenhum sinal registrado ainda.")
else:
    last = log_sinais.tail(1).iloc[0]
    direcao = last.get("tipo") or last.get("signal") or "—"
    entry = last.get("preco_entrada") or last.get("entry") or last.get("fechamento") or "—"
    sl = last.get("sl") or last.get("sl_valor") or "—"
    tp = last.get("tp") or last.get("tp_valor") or "—"
    horario = last.get("time") or last.get("tempo") or "—"
    # campos adicionais (se existirem)
    atr = last.get("atr")
    atr_z = last.get("atr_z")
    trend_up = last.get("trend_up")
    trend_down = last.get("trend_down")

    st.markdown(f"""
    <div class='card' style='border:2px solid #0A84FF;'>
        <div style='display:flex; justify-content:space-between; align-items:center;'>
            <div>
                <h3 style='margin:0;'>Direção: <b>{direcao}</b></h3>
                <div class='kpi-title'>Entry: <b>{entry}</b> &nbsp; SL: <b>{sl}</b> &nbsp; TP: <b>{tp}</b></div>
                <div class='kpi-title' style='margin-top:6px;'>Horário: <b>{horario}</b> &nbsp; ATR: <b>{atr}</b> &nbsp; ATRz: <b>{atr_z}</b></div>
            </div>
            <div style='text-align:right;'>
                <div class='kpi-title'>Trend</div>
                <div class='kpi-value' style='color:#00ff88;'>{'UP' if trend_up else 'DOWN' if trend_down else '-'}</div>
            </div>
        </div>
    </div>
    """, unsafe_allow_html=True)

# ================================================================
# ABAS — mantendo a estrutura original e REINSERINDO a aba Inteligência
# ================================================================
aba1, aba2, aba3, aba4, aba5 = st.tabs(["Visão Geral", "Performance", "Sinais", "Trades", "Inteligência"]) 

# -------------------------------------------------------------
# ABA 1 — VISÃO GERAL (KPIs em cards)
# -------------------------------------------------------------
with aba1:
    st.subheader("📈 KPIs do Ativo")
    k = calcular_kpis(log_trades)

    r1, r2, r3, r4 = st.columns(4)
    r1.markdown(f"""
        <div class='card'>
            <div class='kpi-title'>TOTAL TRADES</div>
            <div class='kpi-value'>{k['total']}</div>
        </div>
    """, unsafe_allow_html=True)

    r2.markdown(f"""
        <div class='card'>
            <div class='kpi-title'>WIN RATE</div>
            <div class='kpi-value'>{k['winrate']:.2f}%</div>
        </div>
    """, unsafe_allow_html=True)

    r3.markdown(f"""
        <div class='card'>
            <div class='kpi-title'>LUCRO TOTAL</div>
            <div class='kpi-value'>${k['lucro']:.2f}</div>
        </div>
    """, unsafe_allow_html=True)

    r4.markdown(f"""
        <div class='card'>
            <div class='kpi-title'>MAX DRAWDOWN</div>
            <div class='kpi-value'>${k['dd']:.2f}</div>
        </div>
    """, unsafe_allow_html=True)

    st.markdown("---")
    # segunda fileira de KPIs
    s1, s2, s3, s4 = st.columns(4)
    s1.markdown(f"""
        <div class='card'>
            <div class='kpi-title'>EXPECTANCY</div>
            <div class='kpi-value'>${k['expectancy']:.2f}</div>
        </div>
    """, unsafe_allow_html=True)
    s2.markdown(f"""
        <div class='card'>
            <div class='kpi-title'>PROFIT FACTOR</div>
            <div class='kpi-value'>{k['pf']:.2f}</div>
        </div>
    """, unsafe_allow_html=True)
    s3.markdown(f"""
        <div class='card'>
            <div class='kpi-title'>MÉDIA WIN</div>
            <div class='kpi-value'>${k['media_win']:.2f}</div>
        </div>
    """, unsafe_allow_html=True)
    s4.markdown(f"""
        <div class='card'>
            <div class='kpi-title'>MÉDIA LOSS</div>
            <div class='kpi-value'>${k['media_loss']:.2f}</div>
        </div>
    """, unsafe_allow_html=True)

    # equity chart
    st.markdown("---")
    st.subheader("📉 Curva de Equity")
    if log_trades is None or log_trades.empty:
        st.info("Sem trades para plotar curva de equity.")
    else:
        df_eq = log_trades.copy()
        if 'PnL' not in df_eq.columns:
            for col in df_eq.columns:
                if col.lower() in ('lucro','profit','pnl','resultado'):
                    df_eq['PnL'] = pd.to_numeric(df_eq[col], errors='coerce').fillna(0)
                    break
        else:
            df_eq['PnL'] = pd.to_numeric(df_eq['PnL'], errors='coerce').fillna(0)
        df_eq['equity'] = df_eq['PnL'].cumsum()
        st.plotly_chart(px.line(df_eq, y='equity', title=f"Equity — {ativo}"), use_container_width=True)

# -------------------------------------------------------------
# ABA 2 — PERFORMANCE
# -------------------------------------------------------------
with aba2:
    st.subheader("📊 Performance Detalhada")
    if log_trades is None or log_trades.empty:
        st.info("Sem dados de trades.")
    else:
        ca, cb = st.columns(2)
        with ca:
            st.markdown("### Distribuição de PnL")
            st.plotly_chart(px.histogram(log_trades, x='PnL', nbins=30), use_container_width=True)
        with cb:
            st.markdown("### PnL por Trade")
            st.plotly_chart(px.line(log_trades, y='PnL', markers=True), use_container_width=True)
        st.markdown('---')
        st.markdown('### Estatísticas')
        st.dataframe(log_trades.describe())

# -------------------------------------------------------------
# ABA 3 — SINAIS
# -------------------------------------------------------------
with aba3:
    st.subheader("📡 Histórico de Sinais")
    if log_sinais is None or log_sinais.empty:
        st.info('Nenhum sinal registrado.')
    else:
        st.dataframe(log_sinais, use_container_width=True)
        st.markdown('---')
        if 'tipo' in log_sinais.columns:
            st.plotly_chart(px.bar(log_sinais, x='time', color='tipo', title='Direção dos Sinais'), use_container_width=True)
        else:
            st.warning("Arquivo de sinais não contém a coluna 'tipo'.")

# -------------------------------------------------------------
# ABA 4 — TRADES
# -------------------------------------------------------------
with aba4:
    st.subheader('💰 Histórico de Trades')
    if log_trades is None or log_trades.empty:
        st.info('Nenhum trade registrado ainda.')
    else:
        st.dataframe(log_trades, use_container_width=True)
        st.markdown('---')
        st.plotly_chart(px.bar(log_trades, y='PnL', title='PnL por Trade'), use_container_width=True)
        if 'time' in log_trades.columns:
            st.plotly_chart(px.scatter(log_trades, x='time', y='PnL', color='PnL', title='PnL ao longo do tempo', color_continuous_scale='RdYlGn'), use_container_width=True)
        else:
            st.warning("Arquivo de trades não contém a coluna 'time'.")

# -------------------------------------------------------------
# ABA 5 — INTELIGÊNCIA (REINSERIDA E COMPLETA)
# -------------------------------------------------------------
with aba5:
    st.subheader('🧠 Inteligência do Robô — Status Operacional')

    # TEMPO ONLINE (só conta se o robô estiver ONLINE)
    tempo_online = '—'

    if dados and "start_time" in dados and status == "ONLINE":
        try:
            t0 = datetime.strptime(
                dados["start_time"],
                "%Y-%m-%d %H:%M:%S"
            )
            tempo_online = str(datetime.now() - t0).split('.')[0]
        except Exception:
            tempo_online = '—'


    ia_col1, ia_col2, ia_col3 = st.columns(3)
    ia_col1.markdown(f"""
        <div class='card'>
            <div class='kpi-title'>STATUS DO ROBÔ</div>
            <div class='kpi-value'>{'✅ ONLINE' if status and str(status).upper()=='ONLINE' else '⚠️ OFFLINE'}</div>
        </div>
    """, unsafe_allow_html=True)

    ia_col2.markdown(f"""
        <div class='card'>
            <div class='kpi-title'>TEMPO ONLINE</div>
            <div class='kpi-value'>{tempo_online}</div>
        </div>
    """, unsafe_allow_html=True)

    ia_col3.markdown(f"""
        <div class='card'>
            <div class='kpi-title'>ATIVO MONITORADO</div>
            <div class='kpi-value'>{ativo_escolhido}</div>
        </div>
    """, unsafe_allow_html=True)

    st.markdown('---')
    st.subheader('🔍 Debug da Estratégia — Visão')

    # sinais: contagem últimos 100
    if not log_sinais is None and not log_sinais.empty:
        last100 = log_sinais.tail(100).copy()
        long_col = 'signal_long' if 'signal_long' in last100.columns else None
        short_col = 'signal_short' if 'signal_short' in last100.columns else None
        n_long = int(last100[long_col].sum()) if long_col else int((last100['tipo']=='LONG').sum()) if 'tipo' in last100.columns else 0
        n_short = int((last100[short_col]==-1).sum()) if short_col else int((last100['tipo']=='SHORT').sum()) if 'tipo' in last100.columns else 0
        total = len(last100)

        c1, c2, c3 = st.columns([1,2,2])
        c1.metric('Sinais (últ.100)', f'{total}')
        c2.metric('Longs', f'{n_long}')
        c3.metric('Shorts', f'{n_short}')

        fig_debug = go.Figure()
        fig_debug.add_trace(go.Bar(x=['Long','Short'], y=[n_long,n_short], marker_color=['#00ff88','#ff7b7b']))
        fig_debug.update_layout(template='plotly_dark', height=300)
        st.plotly_chart(fig_debug, use_container_width=True)
    else:
        st.info('Sem sinais para debug.')

    # curva de pnl de debug
    if not log_trades is None and not log_trades.empty:
        try:
            df_dbg = log_trades.copy()
            if 'PnL' not in df_dbg.columns:
                for col in df_dbg.columns:
                    if col.lower() in ('lucro','profit','pnl','resultado'):
                        df_dbg['PnL'] = pd.to_numeric(df_dbg[col], errors='coerce').fillna(0)
                        break
            else:
                df_dbg['PnL'] = pd.to_numeric(df_dbg['PnL'], errors='coerce').fillna(0)
            df_dbg['equity'] = df_dbg['PnL'].cumsum()
            fig_eq = px.line(df_dbg, y='equity', title='Curva de PNL (debug)')
            st.plotly_chart(fig_eq, use_container_width=True)
        except Exception as e:
            st.warning(f'Erro ao gerar curva de debug: {e}')
    else:
        st.info('Sem trades para debug.')

# =============================================================
# SIDEBAR — STATUS EM TEMPO REAL (JSON)
# =============================================================
with st.sidebar:
    st.markdown('### 📡 Status em Tempo Real')
    if ativo_escolhido:
        st.write(f"**Ativo:** {dados.get('ativo','-')}")
        st.write(f"**Perfil:** {dados.get('perfil_mercado', dados.get('perfil','-'))}")
        st.write(f"**Modo:** {dados.get('modo', dados.get('MODE','-'))}")
        operacao = dados.get("operacao", {})
        pos_status = operacao.get("status", "-") if isinstance(operacao, dict) else "-"
        st.write(f"**Position:** {pos_status}")
        if st.checkbox('Mostrar JSON completo', value=False):
            st.json(dados)
    else:
        st.info('Aguardando realtime_status.json (robô)')

# =============================================================
# RODAPÉ
# =============================================================
st.markdown('---')
st.markdown("""
<p style='text-align:center; color:#9aa4b2;'>QRλBEL — Sistema Proprietário de Trading Algorítmico • Desenvolvido por Leonardo Rabelo</p>
""", unsafe_allow_html=True)

# =============================================================
# AUTO REFRESH (simples) — força rerun a cada 8s apenas quando a página tiver sido aberta
# =============================================================
try:
    if 'last_refresh' not in st.session_state:
        st.session_state['last_refresh'] = time.time()
    if time.time() - st.session_state['last_refresh'] > 8:
        st.session_state['last_refresh'] = time.time()
        st.experimental_rerun()
except Exception:
    pass

# FIM DO ARQUIVO
