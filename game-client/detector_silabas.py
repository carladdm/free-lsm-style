from __future__ import annotations

import argparse
import sys
import time

import cv2

from reglas_lsm import (CONSONANTES, VOCALES, ArmadorSilabas, ConfirmadorLetra, LectorLSM,
                        abrir_camara, caja, dibujar_mano, escribir)

VENTANA = "Sílabas LSM - MediaPipe"


def dibujar_interfaz(frame, letra, progreso, razon, consonante, restante, texto, aviso=None):
    alto, ancho = frame.shape[:2]
    textos = []

    caja(frame, 10, 10, 250, 200)
    textos.append(("Letra", (24, 16), 22, (200, 200, 200)))
    textos.append((letra or "–", (24, 40), 110, (0, 255, 255) if letra else (120, 120, 120)))
    cv2.rectangle(frame, (24, 178), (24 + int(212 * progreso), 188), (0, 220, 0), -1)
    cv2.rectangle(frame, (24, 178), (236, 188), (200, 200, 200), 1)

    caja(frame, 260, 10, min(ancho - 10, 900), 50)
    textos.append((razon, (272, 20), 20, (230, 230, 230)))

    caja(frame, 260, 60, 520, 200)
    textos.append(("Sílaba", (274, 66), 22, (200, 200, 200)))
    if consonante:
        textos.append((consonante + "_", (274, 90), 80, (255, 200, 0)))
        textos.append(("ahora una", (404, 104), 16, (200, 200, 200)))
        textos.append(("vocal", (404, 124), 16, (200, 200, 200)))
        cv2.rectangle(frame, (404, 152), (404 + int(100 * restante), 160), (255, 200, 0), -1)
    else:
        textos.append(("consonante + vocal", (274, 110), 18, (150, 150, 150)))

    caja(frame, 0, alto - 110, ancho, alto)
    textos.append(("Sílabas: " + texto[-40:] + "_", (20, alto - 100), 40, (255, 255, 255)))
    textos.append(("Consonantes: " + " ".join(CONSONANTES) + "   |   Vocales: " + " ".join(VOCALES),
                   (20, alto - 50), 18, (180, 220, 255)))
    textos.append(("ESPACIO espacio · BACKSPACE borrar · C limpiar · Q salir",
                   (20, alto - 26), 16, (170, 170, 170)))

    if aviso:
        textos.append((f"+ {aviso}", (ancho - 260, 70), 60, (0, 255, 0)))
    escribir(frame, textos)


def leer_argumentos():
    parser = argparse.ArgumentParser(description="Detector de sílabas LSM (consonante + vocal)")
    parser.add_argument("--camara", type=int, default=0, help="índice de la cámara (0, 1, ...)")
    parser.add_argument("--frames", type=int, default=6, choices=range(5, 9),
                        help="frames seguidos para aceptar cada letra (5-8)")
    parser.add_argument("--tolerancia", type=int, default=2,
                        help="frames fallidos tolerados sin perder el avance")
    parser.add_argument("--espera", type=float, default=3.0,
                        help="segundos para hacer la vocal después de la consonante")
    parser.add_argument("--ancho", type=int, default=1280)
    parser.add_argument("--alto", type=int, default=720)
    return parser.parse_args()


def main():
    args = leer_argumentos()
    cap = abrir_camara(args.camara, args.ancho, args.alto)
    if not cap.isOpened():
        sys.exit(f"No pude abrir la cámara {args.camara}. Prueba con --camara 1")

    lector = LectorLSM()
    confirmador = ConfirmadorLetra(args.frames, args.tolerancia, permitidas=CONSONANTES + VOCALES)
    armador = ArmadorSilabas(args.espera)
    print(f"MediaPipe (modo {lector.modo}). Q o ESC para salir.")

    texto = ""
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

        armador.caducar(ahora)
        letra = confirmador.actualizar(lectura.letra)
        silaba = armador.agregar(letra, ahora) if letra else None
        if silaba:
            texto += silaba
            aviso, aviso_hasta = silaba, ahora + 1.0

        dibujar_interfaz(frame, lectura.letra, confirmador.progreso, lectura.razon,
                         armador.consonante, armador.tiempo_restante(ahora), texto,
                         aviso if ahora < aviso_hasta else None)
        cv2.imshow(VENTANA, frame)

        tecla = cv2.waitKey(1) & 0xFF
        if tecla in (ord("q"), ord("Q"), 27):
            break
        if tecla == 32:
            texto += " "
            armador.limpiar()
        elif tecla == 8:
            texto = texto[:-1]
        elif tecla in (ord("c"), ord("C")):
            texto = ""
            armador.limpiar()
        if cv2.getWindowProperty(VENTANA, cv2.WND_PROP_VISIBLE) < 1:
            break

    lector.cerrar()
    cap.release()
    cv2.destroyAllWindows()


if __name__ == "__main__":
    main()
