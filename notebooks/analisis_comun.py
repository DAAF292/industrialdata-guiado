"""Estilo común de las figuras del notebook y del informe."""
import matplotlib.pyplot as plt

AZUL = "#2a78d6"
ROJO = "#d03b3b"  # reservado para resaltar la incidencia; siempre acompañado de texto
GRIS = "#8a8984"


def estilo():
    plt.rcParams.update({
        "figure.dpi": 110, "savefig.dpi": 200, "savefig.bbox": "tight", "font.size": 9,
        "axes.spines.top": False, "axes.spines.right": False,
        "axes.grid": True, "axes.grid.axis": "y", "grid.color": "#e5e4e0", "axes.axisbelow": True,
    })
