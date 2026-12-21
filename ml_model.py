import os
import threading

import numpy as np
import pandas as pd
from sklearn.ensemble import RandomForestRegressor

_model = None
_load_error = None
_lock = threading.Lock()

# UCI Concrete Compressive Strength dataset (Yeh, 1998), CC BY 4.0.
# The copy in data/ is used first so startup does not depend on an outside server.
_LOCAL_PATH = os.path.join(os.path.dirname(os.path.abspath(__file__)),
                           "data", "Concrete_Data.xls")
_DATA_URL = (
    "https://archive.ics.uci.edu/ml/machine-learning-databases"
    "/concrete/compressive/Concrete_Data.xls"
)
_COLS = ["cement", "slag", "flyash", "water", "superplasticizer",
         "coarseagg", "fineagg", "age", "strength"]


def initialize():
    global _model, _load_error
    with _lock:
        if _model is not None:
            return
        try:
            source = _LOCAL_PATH if os.path.exists(_LOCAL_PATH) else _DATA_URL
            df = pd.read_excel(source)
            df.columns = _COLS
            X = df.drop("strength", axis=1)
            y = df["strength"]
            model = RandomForestRegressor(n_estimators=100, random_state=42)
            model.fit(X.values, y)
            _model = model
            _load_error = None
            print(f"[ML] Model training complete ({len(df):,} samples, Random Forest)")
        except Exception as e:
            _load_error = str(e)
            print(f"[ML] Model load failed: {e}")


def predict(cement, slag, flyash, water, superplasticizer, coarseagg, fineagg, age=28):
    if _model is None:
        initialize()
    if _model is None:
        return None
    x = np.array([[cement, slag, flyash, water, superplasticizer, coarseagg, fineagg, age]])
    return round(float(_model.predict(x)[0]), 1)


def is_ready():
    return _model is not None


def get_error():
    return _load_error
