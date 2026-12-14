from __future__ import annotations

import argparse
import sys
import time

import cv2

import reglas_lsm
from reglas_lsm import (VOCALES, ConfirmadorLetra, LectorLSM, abrir_camara, caja, dibujar_mano,
                        escribir)

CAMARA = 0
VENTANA = "Vocales LSM - MediaPipe"


def dibujar_interfaz(frame, letra, progreso, razon, texto, aviso=None, curvatura=None):
    alto, ancho = frame.shape[:2]
    es_vocal = letra in VOCALES
    textos = []

    caja(frame, 10, 10, 250, 200)
    textos.append(("Vocal", (24, 16), 22, (200, 200, 200)))
    textos.append((letra if es_vocal else "–", (24, 40), 110,
                   (0, 255, 255) if es_vocal else (120, 120, 120)))
    cv2.rectangle(frame, (24, 178), (24 + int(212 * progreso), 188), (0, 220, 0), -1)
    cv2.rectangle(frame, (24, 178), (236, 188), (200, 200, 200), 1)

    caja(frame, 260, 10, min(ancho - 10, 900), 50)
    if letra and not es_vocal:
        razon = f"{letra}: no es vocal"
    textos.append((razon, (272, 20), 20, (230, 230, 230)))

    caja(frame, 0, alto - 110, ancho, alto)
    textos.append(("Vocales: " + texto[-40:] + "_", (20, alto - 100), 40, (255, 255, 255)))
    textos.append(("Detecta: " + " ".join(VOCALES), (20, alto - 50), 18, (180, 220, 255)))
    textos.append(("ESPACIO espacio · BACKSPACE borrar · C limpiar · D depurar · Q salir",
                   (20, alto - 26), 16, (170, 170, 170)))

    if curvatura is not None:
        umbral = reglas_lsm.UMBRAL_CURVATURA_E
        caja(frame, 260, 60, 640, 130)
        textos.append((f"curvatura: {curvatura:.0f}   (E si > {umbral})", (272, 66), 20,
                       (0, 255, 200)))
        textos.append(("+ / -  ajustar umbral", (272, 96), 16, (170, 170, 170)))

    if aviso:
        textos.append((f"+ {aviso}", (ancho - 200, 70), 60, (0, 255, 0)))
    escribir(frame, textos)


def leer_argumentos():
    parser = argparse.ArgumentParser(description="Detector de vocales LSM (A, E, I, O, U)")
    parser.add_argument("--camara", type=int, default=CAMARA, help="índice de la cámara (0, 1, ...)")
    parser.add_argument("--frames", type=int, default=6, choices=range(5, 9),
                        help="frames seguidos para aceptar una vocal (5-8)")
    parser.add_argument("--tolerancia", type=int, default=1,
                        help="frames fallidos tolerados sin perder el avance")
    parser.add_argument("--ancho", type=int, default=1280)
    parser.add_argument("--alto", type=int, default=720)
    return parser.parse_args()


def main():
    args = leer_argumentos()
    cap = abrir_camara(args.camara, args.ancho, args.alto)
    if not cap.isOpened():
        sys.exit(f"No pude abrir la cámara {args.camara}. Prueba con --camara 1")

    lector = LectorLSM()
    confirmador = ConfirmadorLetra(args.frames, args.tolerancia, permitidas=VOCALES)
    print(f"MediaPipe (modo {lector.modo}). Q o ESC para salir.")

    texto = ""
    depurar = False
    aviso, aviso_hasta = None, 0.0
    cv2.namedWindow(VENTANA, cv2.WINDOW_NORMAL)

    while True:
        ok, frame = cap.read()
        if not ok:
            print("No llegan imágenes de la cámara.")
            break
        frame = cv2.flip(frame, 1)
        ahora = time.monotonic()

        lectura = lector.leer(frame)
        if lectura.puntos is not None:
            dibujar_mano(frame, lectura.puntos)

        vocal = confirmador.actualizar(lectura.letra)
        if vocal:
            texto += vocal
            aviso, aviso_hasta = vocal, ahora + 0.8

        dibujar_interfaz(frame, lectura.letra, confirmador.progreso, lectura.razon, texto,
                         aviso if ahora < aviso_hasta else None,
                         lectura.curvatura if depurar else None)
        cv2.imshow(VENTANA, frame)

        tecla = cv2.waitKey(1) & 0xFF
        if tecla in (ord("q"), ord("Q"), 27):
            break
        if tecla == 32:
            texto += " "
        elif tecla == 8:
            texto = texto[:-1]
        elif tecla in (ord("c"), ord("C")):
            texto = ""
        elif tecla in (ord("d"), ord("D")):
            depurar = not depurar
        elif tecla in (ord("+"), ord("=")):
            reglas_lsm.UMBRAL_CURVATURA_E += 5
            print(f"UMBRAL_CURVATURA_E = {reglas_lsm.UMBRAL_CURVATURA_E}")
        elif tecla == ord("-"):
            reglas_lsm.UMBRAL_CURVATURA_E -= 5
            print(f"UMBRAL_CURVATURA_E = {reglas_lsm.UMBRAL_CURVATURA_E}")
        if cv2.getWindowProperty(VENTANA, cv2.WND_PROP_VISIBLE) < 1:
            break

    lector.cerrar()
    cap.release()
    cv2.destroyAllWindows()


if __name__ == "__main__":
    main()
