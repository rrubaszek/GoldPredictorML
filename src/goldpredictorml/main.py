from goldpredictorml.config import load_config
from goldpredictorml.data.downloader import run


def main() -> None:
    config = load_config()
    df = run(config)
    print(df)


if __name__ == "__main__":
    main()
