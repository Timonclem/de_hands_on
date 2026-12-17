import yaml

def load_sources(config_path: str, catalog: str) -> list[dict]:
    """Read source definitions and expand them into full paths and table names for a catalog."""
    with open(config_path, encoding="utf-8") as f:
        cfg = yaml.safe_load(f)
    base = f"/Volumes/{catalog}/bronze/landing"
    return [
        s | {"path": f"{base}/{s['folder']}",
             "table": f"{catalog}.bronze.{s['table']}",
             "options": s.get("options", {})}
        for s in cfg["sources"]
    ]