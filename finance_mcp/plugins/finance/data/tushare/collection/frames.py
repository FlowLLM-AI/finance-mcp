"""Tabular operations shared by historical and provider downloads."""


def concat_frames(frames):
    import pandas as pd

    return pd.concat(frames, ignore_index=True) if frames else pd.DataFrame()
