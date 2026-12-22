from goldpredictorml.data.downloader import run
from goldpredictorml.config import load_config

def main() -> None:
    config = load_config()
    df = run(config)
    print(df)


if __name__ == "__main__":
    main()