"""Cash formatting shared by the lightweight estimate and full report."""


def money(x, signed=False, precision=1):
    unit, suffix = (
        (1e6, "M") if abs(x) >= 1e6 else (1000, "k") if abs(x) >= 1000 else (1, "")
    )
    if abs(x) < 0.005:
        return "$0"
    text = f"${abs(x) / unit:,.{precision}f}{suffix}"
    return "(" + text + ")" if x < 0 else ("+" if signed else "") + text
