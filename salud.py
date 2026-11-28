#!/usr/bin/env python3
"""Lee la exportación de Apple Salud (export.zip o export.xml) sin servicios de pago.

Uso:
    python3 salud.py export.zip            # resumen de los últimos 30 días
    python3 salud.py export.zip --dias 90  # otro periodo
    python3 salud.py export.zip --csv out  # además, un CSV por tipo de dato en ./out

Solo usa la biblioteca estándar de Python.
"""
import argparse
import csv
import os
import re
import statistics
import sys
import zipfile
from collections import defaultdict
from datetime import datetime, timedelta
from xml.etree.ElementTree import iterparse

# Tipo de Apple Salud -> (nombre, cómo agregar por día)
METRICAS = {
    "HKQuantityTypeIdentifierStepCount": ("Pasos", "suma"),
    "HKQuantityTypeIdentifierDistanceWalkingRunning": ("Distancia a pie/corriendo (km)", "suma"),
    "HKQuantityTypeIdentifierActiveEnergyBurned": ("Energía activa (kcal)", "suma"),
    "HKQuantityTypeIdentifierFlightsClimbed": ("Pisos subidos", "suma"),
    "HKQuantityTypeIdentifierAppleExerciseTime": ("Minutos de ejercicio", "suma"),
    "HKQuantityTypeIdentifierRestingHeartRate": ("FC en reposo (lpm)", "media"),
    "HKQuantityTypeIdentifierHeartRate": ("FC media (lpm)", "media"),
    "HKQuantityTypeIdentifierHeartRateVariabilitySDNN": ("VFC SDNN (ms)", "media"),
    "HKQuantityTypeIdentifierVO2Max": ("VO2máx", "ultimo"),
    "HKQuantityTypeIdentifierBodyMass": ("Peso (kg)", "ultimo"),
    "HKQuantityTypeIdentifierOxygenSaturation": ("SpO2 (%)", "media"),
    "HKQuantityTypeIdentifierRespiratoryRate": ("Frec. respiratoria", "media"),
}
SUENO = "HKCategoryTypeIdentifierSleepAnalysis"
DORMIDO = {
    "HKCategoryValueSleepAnalysisAsleep",
    "HKCategoryValueSleepAnalysisAsleepUnspecified",
    "HKCategoryValueSleepAnalysisAsleepCore",
    "HKCategoryValueSleepAnalysisAsleepDeep",
    "HKCategoryValueSleepAnalysisAsleepREM",
}


def fecha(s):
    # Formato Apple: "2024-05-01 07:30:00 +0200"
    return datetime.strptime(s, "%Y-%m-%d %H:%M:%S %z")


def abrir(ruta):
    if ruta.endswith(".zip"):
        z = zipfile.ZipFile(ruta)
        nombre = next(n for n in z.namelist() if n.endswith("export.xml") and "cda" not in n)
        return z.open(nombre)
    return open(ruta, "rb")


def convertir(tipo, valor, unidad):
    if tipo == "HKQuantityTypeIdentifierDistanceWalkingRunning" and unidad == "mi":
        return valor * 1.609344
    if tipo == "HKQuantityTypeIdentifierBodyMass" and unidad == "lb":
        return valor * 0.45359237
    if tipo == "HKQuantityTypeIdentifierOxygenSaturation" and valor <= 1:
        return valor * 100
    return valor


COLUMNAS_ATAJO = ["Fecha", "Pasos", "Energía activa (kcal)", "Minutos de ejercicio",
                  "FC en reposo (lpm)", "VFC SDNN (ms)", "Sueño (h)"]


def num(s):
    s = s.strip().replace(" ", "").replace(" ", "")
    if "," in s or re.fullmatch(r"\d{1,3}(\.\d{3})+", s):  # iPhone en español: "1.234,5" / "7.912"
        s = s.replace(".", "").replace(",", ".")
    try:
        return float(s)
    except ValueError:
        return None


def leer_atajo(ruta, dias):
    """Lee salud_diaria.csv, el que va escribiendo el Atajo (ver ATAJO.md)."""
    filas = {}
    with open(ruta, encoding="utf-8-sig") as f:
        for linea in f:
            partes = linea.strip().split(";")
            if len(partes) < 2 or not partes[0][:1].isdigit():
                continue  # cabecera o línea vacía
            vals = [num(p) for p in partes[1:len(COLUMNAS_ATAJO)]]
            if len(vals) >= 6 and vals[5] is not None:
                # La duración del sueño puede llegar en segundos o minutos.
                vals[5] = vals[5] / 3600 if vals[5] > 1440 else vals[5] / 60 if vals[5] > 24 else vals[5]
            filas[partes[0]] = vals  # si un día se repite, vale la última
    dias_ord = sorted(filas)[-dias:]
    if not dias_ord:
        sys.exit("El archivo no tiene filas todavía.")
    print(f"Resumen de {len(dias_ord)} días registrados por el Atajo ({dias_ord[0]} → {dias_ord[-1]})\n")
    for i, nombre in enumerate(COLUMNAS_ATAJO[1:]):
        serie = [filas[d][i] for d in dias_ord if i < len(filas[d]) and filas[d][i]]
        if serie:
            print(f"  {nombre:24} {statistics.mean(serie):8.1f}  media  (mín {min(serie):.1f}, máx {max(serie):.1f}, {len(serie)} días)")
    print("\nÚltimos 7 días:")
    print("  " + " | ".join(c[:12] for c in COLUMNAS_ATAJO))
    for d in dias_ord[-7:]:
        print("  " + d + " | " + " | ".join("-" if v is None else f"{v:.0f}" if v >= 100 else f"{v:.1f}" for v in filas[d]))


def main():
    if len(sys.argv) > 1 and sys.argv[1].lower().endswith((".csv", ".txt")):
        ap = argparse.ArgumentParser()
        ap.add_argument("archivo")
        ap.add_argument("--dias", type=int, default=30)
        a = ap.parse_args()
        return leer_atajo(a.archivo, a.dias)
    ap = argparse.ArgumentParser()
    ap.add_argument("export")
    ap.add_argument("--dias", type=int, default=30)
    ap.add_argument("--csv", help="carpeta donde escribir un CSV por tipo de dato")
    a = ap.parse_args()

    # Pasos/distancia llegan duplicados de iPhone y Watch: nos quedamos con la
    # fuente que más aporte cada día, como hace la app Salud aproximadamente.
    por_dia = defaultdict(lambda: defaultdict(lambda: defaultdict(list)))  # tipo->dia->fuente->[v]
    sueno = defaultdict(lambda: defaultdict(float))  # dia->fuente->horas
    entrenos = []
    escritores, ficheros = {}, []
    limite = None

    for _, el in iterparse(abrir(a.export), events=("end",)):
        tag = el.tag
        if tag == "ExportDate" and limite is None:
            limite = (fecha(el.get("value")) - timedelta(days=a.dias)).date()
        elif tag == "Record":
            tipo = el.get("type")
            if a.csv:
                if tipo not in escritores:
                    os.makedirs(a.csv, exist_ok=True)
                    f = open(os.path.join(a.csv, tipo.replace("HKQuantityTypeIdentifier", "").replace("HKCategoryTypeIdentifier", "") + ".csv"), "w", newline="")
                    ficheros.append(f)
                    w = csv.writer(f)
                    w.writerow(["inicio", "fin", "valor", "unidad", "fuente"])
                    escritores[tipo] = w
                escritores[tipo].writerow([el.get("startDate"), el.get("endDate"), el.get("value"), el.get("unit"), el.get("sourceName")])
            if tipo in METRICAS:
                try:
                    v = convertir(tipo, float(el.get("value")), el.get("unit"))
                except (TypeError, ValueError):
                    el.clear(); continue
                ini = fecha(el.get("startDate"))
                por_dia[tipo][ini.date()][el.get("sourceName")].append((ini, v))
            elif tipo == SUENO and el.get("value") in DORMIDO:
                ini, fin = fecha(el.get("startDate")), fecha(el.get("endDate"))
                noche = (ini + timedelta(hours=12)).date()  # asigna la noche al día en que te despiertas
                sueno[noche][el.get("sourceName")] += (fin - ini).total_seconds() / 3600
            el.clear()
        elif tag == "Workout":
            dur = float(el.get("duration") or 0)
            if el.get("durationUnit") == "s":
                dur /= 60
            dist = el.get("totalDistance")
            for st in el.iter("WorkoutStatistics"):  # formato nuevo (iOS 16+)
                if st.get("type") in ("HKQuantityTypeIdentifierDistanceWalkingRunning", "HKQuantityTypeIdentifierDistanceCycling", "HKQuantityTypeIdentifierDistanceSwimming") and not dist:
                    dist = st.get("sum")
            entrenos.append((fecha(el.get("startDate")), el.get("workoutActivityType", "").replace("HKWorkoutActivityType", ""), dur, dist))
            el.clear()

    for f in ficheros:
        f.close()
    if limite is None:
        sys.exit("No parece una exportación de Apple Salud (falta ExportDate).")

    print(f"Resumen desde {limite} ({a.dias} días)\n")
    for tipo, (nombre, modo) in METRICAS.items():
        diario = []
        ultimo = None
        for dia in sorted(por_dia[tipo]):
            fuentes = por_dia[tipo][dia]
            if modo == "suma":
                val = max(sum(v for _, v in vs) for vs in fuentes.values())
            elif modo == "media":
                val = statistics.mean(v for vs in fuentes.values() for _, v in vs)
            else:
                val = max((p for vs in fuentes.values() for p in vs))[1]
            ultimo = (dia, val)
            if dia >= limite:
                diario.append(val)
        if not diario:
            if ultimo and modo == "ultimo":
                print(f"  {nombre:32} {ultimo[1]:8.1f}  (último: {ultimo[0]})")
            continue
        if modo == "ultimo":
            print(f"  {nombre:32} {diario[-1]:8.1f}  (último)")
        else:
            print(f"  {nombre:32} {statistics.mean(diario):8.1f}  media/día  (mín {min(diario):.0f}, máx {max(diario):.0f}, {len(diario)} días)")

    noches = [max(f.values()) for d, f in sueno.items() if d >= limite]
    if noches:
        print(f"  {'Sueño (h)':32} {statistics.mean(noches):8.1f}  media/noche ({len(noches)} noches)")

    recientes = sorted(e for e in entrenos if e[0].date() >= limite)
    print(f"\nEntrenamientos: {len(recientes)}")
    for ini, tipo, dur, dist in recientes[-15:]:
        extra = f", {float(dist):.2f} km" if dist else ""
        print(f"  {ini:%Y-%m-%d %H:%M}  {tipo:20} {dur:5.0f} min{extra}")
    if a.csv:
        print(f"\nCSV escritos en {a.csv}/ ({len(escritores)} tipos)")


if __name__ == "__main__":
    main()
