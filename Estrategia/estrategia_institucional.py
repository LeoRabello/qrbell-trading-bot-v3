import pandas as pd
import numpy as np


class EstrategiaInstitucionalPro:
    """
    Versão revisada da EstrategiaInstitucionalPro mantendo a lógica original,
    com validações, docstrings, proteção contra SettingWithCopy e pequenas otimizações.
    """

    def __init__(self, cfg_estrategia: dict):
        # parâmetros essenciais vindos do config
        self.LOOKBACK_BOS = int(cfg_estrategia["LOOKBACK_BOS"])
        self.LOOKBACK_FVG = int(cfg_estrategia["LOOKBACK_FVG"])
        self.LOOKBACK_SWING = int(cfg_estrategia["LOOKBACK_SWING"])

        self.ATR_Z_THRESHOLD = float(cfg_estrategia["ATR_Z_THRESHOLD"])
        self.DISPLACEMENT_THR = float(cfg_estrategia["DISPLACEMENT_THR"])

        self.TRAIL_MULT = float(cfg_estrategia["TRAIL_MULT"])

        # validações básicas
        if self.LOOKBACK_SWING <= 0 or self.LOOKBACK_BOS <= 0 or self.LOOKBACK_FVG <= 0:
            raise ValueError("Lookbacks devem ser inteiros positivos.")

    # -------------------------
    # Helpers
    # -------------------------
    def _validate_and_prepare(self, df: pd.DataFrame) -> pd.DataFrame:
        """
        Garante que as colunas necessárias existam e sejam numéricas.
        Retorna uma cópia do DataFrame sanitizada.
        """
        required = ["abertura", "maxima", "minima", "fechamento", "time"]
        for col in required:
            if col not in df.columns:
                raise KeyError(f"Coluna obrigatória ausente: {col}")

        # trabalhar com cópia para evitar SettingWithCopyWarning
        df = df.copy()

        # garantir tipos numéricos nas colunas de preços
        for col in ["abertura", "maxima", "minima", "fechamento"]:
            df[col] = pd.to_numeric(df[col], errors="coerce")

        # remover candles completamente inválidos (todos NaN preços)
        df = df.dropna(subset=["abertura", "maxima", "minima", "fechamento"], how="all")
        df.reset_index(drop=True, inplace=True)

        return df

    # -----------------------------------------
    # 1. SWING HIGH / SWING LOW
    # -----------------------------------------
    def detectar_swings(self, df: pd.DataFrame) -> pd.DataFrame:
        """
        Calcula swing_high / swing_low usando rolling max/min com shift(1).
        Retorna df com colunas 'swing_high' e 'swing_low' sem mutar o input original.
        """
        df = df.copy()
        # usar min_periods=1 para reduzir NaNs iniciais; shift(1) evita leakage
        df.loc[:, "swing_high"] = df["maxima"].rolling(self.LOOKBACK_SWING, min_periods=1).max().shift(1)
        df.loc[:, "swing_low"] = df["minima"].rolling(self.LOOKBACK_SWING, min_periods=1).min().shift(1)

        # preencher apenas os primeiros NaNs (backfill), e depois forward-fill pequeno
        df.loc[:, "swing_high"] = df["swing_high"].bfill().ffill()
        df.loc[:, "swing_low"] = df["swing_low"].bfill().ffill()

        return df

    # -----------------------------------------
    # 2. BOS — Break of Structure
    # -----------------------------------------
    def detectar_bos(self, df: pd.DataFrame) -> pd.DataFrame:
        """
        Sinaliza bos_alta e bos_baixa sem considerar a vela atual.
        """
        df = df.copy()
        highs = df["maxima"]
        lows = df["minima"]

        # shift antes do rolling para não incluir a vela atual
        prev_high_max = highs.shift(1).rolling(self.LOOKBACK_BOS, min_periods=1).max()
        prev_low_min = lows.shift(1).rolling(self.LOOKBACK_BOS, min_periods=1).min()

        df.loc[:, "bos_alta"] = (highs > prev_high_max).fillna(False)
        df.loc[:, "bos_baixa"] = (lows < prev_low_min).fillna(False)

        return df

    # -----------------------------------------
    # 3. FVG — Fair Value Gap
    # -----------------------------------------
    def detectar_fvg(self, df: pd.DataFrame) -> pd.DataFrame:
        """
        Detecta FVG simples considerando gap de 3 candles.
        """
        df = df.copy()
        df.loc[:, "fvg_alta"] = (df["minima"] > df["maxima"].shift(2)).fillna(False)
        df.loc[:, "fvg_baixa"] = (df["maxima"] < df["minima"].shift(2)).fillna(False)
        return df

    # -----------------------------------------
    # 4. Tendência
    # -----------------------------------------
    def filtros_tendencia(self, df: pd.DataFrame) -> pd.DataFrame:
        df = df.copy()
        df.loc[:, "ema_9"] = df["fechamento"].ewm(span=9, adjust=False).mean()
        df.loc[:, "ema_21"] = df["fechamento"].ewm(span=21, adjust=False).mean()
        df.loc[:, "ema_50"] = df["fechamento"].ewm(span=50, adjust=False).mean()

        df.loc[:, "trend_up"] = ((df["ema_9"] > df["ema_21"]) & (df["ema_21"] > df["ema_50"])).fillna(False)
        df.loc[:, "trend_down"] = ((df["ema_9"] < df["ema_21"]) & (df["ema_21"] < df["ema_50"])).fillna(False)

        return df

    # -----------------------------------------
    # 5. Volatilidade — ATR Z-Score
    # -----------------------------------------
    def filtro_volatilidade(self, df: pd.DataFrame) -> pd.DataFrame:
        df = df.copy()
        # usa high-low como proxy se atr não existir
        if "atr" not in df.columns:
            df.loc[:, "atr"] = (df["maxima"] - df["minima"]).abs()

        rolling_mean = df["atr"].rolling(50, min_periods=5).mean()
        rolling_std = df["atr"].rolling(50, min_periods=5).std().replace(0, np.nan)

        # proteger contra divisão por zero/NaN
        atr_z = (df["atr"] - rolling_mean) / rolling_std
        df.loc[:, "atr_z"] = atr_z.fillna(0)

        df.loc[:, "vol_ok"] = (df["atr_z"] > self.ATR_Z_THRESHOLD).fillna(False)

        return df

    # -----------------------------------------
    # 6. Displacement
    # -----------------------------------------
    def detectar_displacement(self, df: pd.DataFrame) -> pd.DataFrame:
        df = df.copy()
        body = (df["fechamento"] - df["abertura"]).abs()
        full = (df["maxima"] - df["minima"]).replace(0, np.nan).abs()

        df.loc[:, "displacement_ratio"] = (body / full).fillna(0)
        df.loc[:, "displacement"] = (df["displacement_ratio"] > self.DISPLACEMENT_THR).fillna(False)

        return df

    # -----------------------------------------
    # GERAR SINAIS
    # -----------------------------------------
    def gerar_sinais(self, df: pd.DataFrame) -> pd.DataFrame:
        """
        Interface principal: recebe df (com colunas 'abertura','maxima','minima','fechamento') e
        retorna df com colunas: signal_long, signal_short, sl_valor, trailing_valor.
        Mantém a lógica original da estratégia.
        """
        # validações iniciais e preparação
        try:
            df = self._validate_and_prepare(df)
        except Exception:
            # se faltar algo, devolve estrutura vazia compatível
            df = pd.DataFrame(columns=[
                "abertura", "maxima", "minima", "fechamento",
                "signal_long", "signal_short", "sl_valor", "trailing_valor"
            ])
            return df

        df = df.copy()  # trabalhar sempre com cópia

        min_required = max(self.LOOKBACK_BOS, self.LOOKBACK_FVG, self.LOOKBACK_SWING, 50)
        if len(df) < min_required:
            # retorna df com colunas esperadas mas sem sinais
            df.loc[:, "signal_long"] = 0
            df.loc[:, "signal_short"] = 0
            df.loc[:, "sl_valor"] = np.nan
            df.loc[:, "trailing_valor"] = np.nan
            return df

        # calcular indicadores (em sequência)
        df = self.detectar_swings(df)
        df = self.detectar_bos(df)
        df = self.detectar_fvg(df)
        df = self.filtros_tendencia(df)
        df = self.filtro_volatilidade(df)
        df = self.detectar_displacement(df)

        # inicializar colunas de sinal
        df.loc[:, "signal_long"] = 0
        df.loc[:, "signal_short"] = 0
        df.loc[:, "sl_valor"] = np.nan
        df.loc[:, "trailing_valor"] = np.nan

        # -------- LONG --------
        cond_long = (
            (df["trend_up"]) &
            (df["bos_alta"].rolling(self.LOOKBACK_BOS, min_periods=1).sum() > 0) &
            (df["fvg_baixa"].rolling(self.LOOKBACK_FVG, min_periods=1).sum() > 0) &
            (df["vol_ok"]) &
            (df["displacement"])
        )

        df.loc[cond_long, "signal_long"] = 1
        df.loc[cond_long, "sl_valor"] = df.loc[cond_long, "swing_low"]
        df.loc[cond_long, "trailing_valor"] = df.loc[cond_long, "atr"] * self.TRAIL_MULT

        # -------- SHORT --------
        cond_short = (
            (df["trend_down"]) &
            (df["bos_baixa"].rolling(self.LOOKBACK_BOS, min_periods=1).sum() > 0) &
            (df["fvg_alta"].rolling(self.LOOKBACK_FVG, min_periods=1).sum() > 0) &
            (df["vol_ok"]) &
            (df["displacement"])
        )

        df.loc[cond_short, "signal_short"] = -1
        df.loc[cond_short, "sl_valor"] = df.loc[cond_short, "swing_high"]
        df.loc[cond_short, "trailing_valor"] = df.loc[cond_short, "atr"] * self.TRAIL_MULT

        return df
