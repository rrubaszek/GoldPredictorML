import pandas as pd

from pathlib import Path

def create_tabular(dataset: Path) -> None:
    df = pd.read_csv(dataset)
    
    # Split rows by date - now each date gets one column
    # Fetures are transformed to columns
    # At this point there will be some rows with empty records
    # Return and let other methods handle cleanup, log-transforms and technical indicators
    