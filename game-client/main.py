"""
Loop principal del juego Free LSM Style (cliente local).

Ejecuta Pygame + OpenCV + MediaPipe para detectar señas de LSM en tiempo real.
Utiliza reglas_lsm.py (intacto) a través de lsm_adapter.py.
"""

from __future__ import annotations

import sys
import time

import cv2
import numpy as np
import mediapipe as mp

from lsm_adapter import LSMAdepter


def abrir_camara(indice: int, ancho: int, alto: int):
    cap = cv2.VideoCapture(indice, cv2.CAP_DSHOW) if sys.platform.startswith("win") else None
    if cap is None or not cap.isOpened():
        cap = cv2.VideoCapture(indice)
    cap.set(cv2.CAP_PROP_FRAME_WIDTH, ancho)
    cap.set(cv2.CAP_PROP_FRAME_HEIGHT, alto)
    return cap


def main():
    cap = abrir_camara(0, 1280, 720)
    if not cap.isOpened():
        print("No se pudo abrir la cámara.")
        return

    # Inicializar MediaPipe Hands
    mp_hands = mp.solutions.hands
    hands = mp_hands.Hands(
        static_image_mode=False,
        max_num_hands=1,
        model_complexity=1,
        min_detection_confidence=0.6,
        min_tracking_confidence=0.5
    )

    adaptador = LSMAdepter(fijar_seg=0.4)
    print("Free LSM Style! - Cliente de juego. Presiona Q para salir.")

    while True:
        ok, frame = cap.read()
        if not ok:
            break

        frame = cv2.flip(frame, 1)
        alto, ancho = frame.shape[:2]
        rgb = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)

        # Procesar con MediaPipe
        rgb.flags.writeable = False
        results = hands.process(rgb)
        rgb.flags.writeable = True

        mundo = None
        imagen_px = None

        if results.multi_hand_world_landmarks and results.multi_hand_landmarks:
            mano_mundo = results.multi_hand_world_landmarks[0]
            mano_img = results.multi_hand_landmarks[0]
            mundo = np.array([[lm.x, lm.y, lm.z] for lm in mano_mundo.landmark], dtype=float)
            imagen_px = np.array([[lm.x * ancho, lm.y * alto] for lm in mano_img.landmark], dtype=float)

        if mundo is not None and imagen_px is not None:
            letra_confirmada = adaptador.procesar_frame(mundo, imagen_px)
            if letra_confirmada:
                print(f"Letra confirmada: {letra_confirmada}")

        cv2.imshow("Free LSM Style!", frame)
        if cv2.waitKey(1) & 0xFF in (ord("q"), ord("Q"), 27):
            break

    hands.close()
    cap.release()
    cv2.destroyAllWindows()


if __name__ == "__main__":
    main()