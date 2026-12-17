"""Umrechnung zwischen ETRS89-LAEA (EPSG:3035) und WGS84 (lon, lat in Grad).

Ellipsoidische Lambert-Azimutal-Flächentreue-Projektion nach EPSG Guidance Note 7-2
(Abschnitt „Lambert Azimuthal Equal Area“), Ellipsoid GRS80. ETRS89 und WGS84 weichen
um weniger als einen Meter ab, das ist für 100-m-Zellen ohne Bedeutung.
Nur Standardbibliothek.
"""
from __future__ import annotations

import math

A = 6378137.0                 # große Halbachse GRS80 in m
INV_F = 298.257222101         # Kehrwert der Abplattung GRS80
E2 = 2 / INV_F - 1 / INV_F ** 2
E = math.sqrt(E2)

# EPSG:3035: Projektionszentrum 52° N, 10° O, Falschwerte 4.321.000 / 3.210.000 m
LAT0 = math.radians(52.0)
LON0 = math.radians(10.0)
FE = 4321000.0
FN = 3210000.0


def _q(phi: float) -> float:
    s = math.sin(phi)
    return (1 - E2) * (s / (1 - E2 * s * s) - (1 / (2 * E)) * math.log((1 - E * s) / (1 + E * s)))


_QP = _q(math.pi / 2)
_Q0 = _q(LAT0)
_BETA0 = math.asin(_Q0 / _QP)
_RQ = A * math.sqrt(_QP / 2)
_D = A * (math.cos(LAT0) / math.sqrt(1 - E2 * math.sin(LAT0) ** 2)) / (_RQ * math.cos(_BETA0))


def laea_zu_wgs84(x: float, y: float) -> tuple[float, float]:
    """EPSG:3035 (Rechtswert x, Hochwert y in m) -> (lon, lat) in Grad."""
    dx, dy = x - FE, y - FN
    rho = math.sqrt((dx / _D) ** 2 + (_D * dy) ** 2)
    if rho == 0:
        return math.degrees(LON0), math.degrees(LAT0)
    c = 2 * math.asin(rho / (2 * _RQ))
    beta = math.asin(math.cos(c) * math.sin(_BETA0) + _D * dy * math.sin(c) * math.cos(_BETA0) / rho)
    lon = LON0 + math.atan2(dx * math.sin(c), _D * rho * math.cos(_BETA0) * math.cos(c)
                            - _D * _D * dy * math.sin(_BETA0) * math.sin(c))
    e4, e6 = E2 ** 2, E2 ** 3
    phi = (beta
           + (E2 / 3 + 31 * e4 / 180 + 517 * e6 / 5040) * math.sin(2 * beta)
           + (23 * e4 / 360 + 251 * e6 / 3780) * math.sin(4 * beta)
           + (761 * e6 / 45360) * math.sin(6 * beta))
    return math.degrees(lon), math.degrees(phi)


def wgs84_zu_laea(lon: float, lat: float) -> tuple[float, float]:
    """(lon, lat) in Grad -> EPSG:3035 (x, y in m). Umkehrung von laea_zu_wgs84."""
    phi, lam = math.radians(lat), math.radians(lon)
    beta = math.asin(_q(phi) / _QP)
    dl = lam - LON0
    b = _RQ * math.sqrt(2 / (1 + math.sin(_BETA0) * math.sin(beta)
                             + math.cos(_BETA0) * math.cos(beta) * math.cos(dl)))
    x = FE + b * _D * math.cos(beta) * math.sin(dl)
    y = FN + (b / _D) * (math.cos(_BETA0) * math.sin(beta) - math.sin(_BETA0) * math.cos(beta) * math.cos(dl))
    return x, y
