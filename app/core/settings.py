def get_bool_setting(settings, key, default=False):

    value = settings.value(key, default)

    if isinstance(value, bool):
        return value

    if isinstance(value, str):
        normalized = value.strip().casefold()
        if normalized in ("true", "1", "yes", "on"):
            return True
        if normalized in ("false", "0", "no", "off", ""):
            return False
        return default

    if isinstance(value, int):
        return value != 0

    return default
