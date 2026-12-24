"""Entry point: the only place that reads the current time (ADR-002)."""

from datetime import UTC, datetime

from goldpredictorml.config import load_config
from goldpredictorml.data.update import update


def main() -> None:
    config = load_config()
    added = update(config, as_of=datetime.now(UTC))
    print(f"Appended {len(added)} rows to {config.dataset_raw}")


if __name__ == "__main__":
    main()
