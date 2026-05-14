from __future__ import annotations

import logging
import sys
from pathlib import Path

from src.gui.app import AggregatorApp
from src.main import build_aggregator, load_config


def main() -> None:
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(name)s: %(message)s")
    config_path = Path(__file__).resolve().parents[2] / "config.yaml"
    config = load_config(config_path)
    aggregator = build_aggregator(config)
    app = AggregatorApp(
        aggregator=aggregator,
        default_query=config.get("query", "Trump"),
        default_limit=int(config.get("limit_per_source", 10)),
    )
    app.run()


if __name__ == "__main__":
    sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
    main()
