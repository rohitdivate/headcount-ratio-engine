NAVY = "#051C2C"
BODY = "#333333"
MUTED = "#666666"
LINE = "#CCCCCC"
PANEL = "#F2F2F2"
WHITE = "#FFFFFF"
TEAL = "#00A4A9"
CORAL = "#F76454"
SLATE = "#8F9595"
W, H = 1000, 540


def contrast(a, b):
    def luminance(color):
        rgb = [int(color[i : i + 2], 16) / 255 for i in (1, 3, 5)]
        return sum(
            k * (v / 12.92 if v <= 0.04045 else ((v + 0.055) / 1.055) ** 2.4)
            for v, k in zip(rgb, (0.2126, 0.7152, 0.0722))
        )

    x, y = sorted((luminance(a), luminance(b)))
    return (y + 0.05) / (x + 0.05)
