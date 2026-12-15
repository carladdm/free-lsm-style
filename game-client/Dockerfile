# syntax=docker/dockerfile:1
# Cliente del juego Bars & Sings (Linux).
#
# El modelo de manos de MediaPipe se descarga y se verifica (SHA-256) al CONSTRUIR la imagen:
# el contenedor nunca lo descarga al ejecutarse.
#
# Construir:
#   docker build -t bars-and-sings ./game-client
#
# Jugar en Linux (cámara y ventana del escritorio):
#   xhost +local:docker
#   docker run --rm -it --device /dev/video0 --group-add video \
#     -e DISPLAY=$DISPLAY -v /tmp/.X11-unix:/tmp/.X11-unix \
#     -e API_BASE_URL=http://host.docker.internal:8000 --add-host=host.docker.internal:host-gateway \
#     bars-and-sings
#
# En Windows y macOS Docker no puede usar la cámara: ahí se juega con  python main.py
FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=1 \
    API_BASE_URL=http://localhost:8000 \
    TIEMPO_FIJAR_SEG=0.25

# OpenCV necesita libGL y glib; pygame (SDL) abre la ventana con X11 y el sonido con ALSA/PulseAudio.
RUN apt-get update \
    && apt-get install -y --no-install-recommends \
        libgl1 libglib2.0-0 libx11-6 libxext6 libxrender1 libxcursor1 libxi6 libxrandr2 \
        libxinerama1 libxss1 libasound2 libpulse0 \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /app

COPY requirements.txt .
RUN pip install -r requirements.txt

# Modelo de manos: se baja aquí, una sola vez, y Docker verifica su SHA-256 (versión fija float16/1).
# Queda junto a reglas_lsm.py, donde lo busca, así que nunca se descarga al ejecutar.
ADD --chmod=644 \
    --checksum=sha256:fbc2a30080c3c557093b5ddfc334698132eb341044ccee322ccf8bcf3607cde1 \
    https://storage.googleapis.com/mediapipe-models/hand_landmarker/hand_landmarker/float16/1/hand_landmarker.task \
    /app/hand_landmarker.task

COPY . .

RUN useradd --create-home --uid 10001 jugador
USER jugador

# Sin credenciales en la imagen: el jugador inicia sesión dentro del juego.
CMD ["python", "main.py"]
