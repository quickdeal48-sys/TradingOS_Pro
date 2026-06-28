def load_dhan_config(path):
    config = {}

    with open(path) as f:
        for line in f:
            line = line.strip()

            if not line or line.startswith("#"):
                continue

            if "=" in line:
                k, v = line.split("=", 1)
                config[k.strip()] = v.strip().replace('"', "")

    return config