import yaml


def load_config(config_path="configs/config.yaml"):
    with open(config_path, "r") as f:
        config = yaml.safe_load(f)
    return config


def load_routes(routes_path="configs/routes.yaml"):
    with open(routes_path, "r") as f:
        routes_data = yaml.safe_load(f)
    # 兼容 routes: [...] 或直接列表
    if isinstance(routes_data, dict) and "routes" in routes_data:
        return routes_data["routes"]
    return routes_data
