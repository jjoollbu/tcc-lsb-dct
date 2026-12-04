"""Leitura do config.toml e caminhos do projeto."""
import pathlib
import tomllib

RAIZ = pathlib.Path(__file__).resolve().parents[1]


def carregar() -> dict:
    with open(RAIZ / "config.toml", "rb") as f:
        cfg = tomllib.load(f)
    cfg["caminhos"] = {k: RAIZ / v for k, v in cfg["caminhos"].items()}
    return cfg
