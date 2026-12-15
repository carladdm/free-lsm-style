# Free LSM Style! — Juego Interactivo de Lengua de Señas Mexicana (LSM) en AWS

> ⚠️ **Aviso:** Este proyecto fue desarrollado como parte del **Hackathon AWS desde cero + Código Facilito** con fines educativos. Su objetivo principal es aprender sobre diversas áreas de desarrollo de software, visión por computadora (MediaPipe/OpenCV), pero principalmente de arquitecturas cloud AWS (ECR, ECS Fargate, DynamoDB, S3, API Gateway) y trabajo en equipo ágil. No está destinado a uso comercial ni como producto médico o educativo certificado.

**Free LSM Style! (Bars & Signs en su versión local)** es una aplicación gamificada para aprender y practicar **Lengua de Señas Mexicana (LSM)** mediante visión por computadora en tiempo real y servicios cloud escalables en **AWS**.

El jugador practica señas frente a su cámara web en dos niveles progresivos (letras/vocales y sílabas cortas), acumula puntos y compite en un tablero web global con perfil y avatar personalizado.

---

## Tabla de Contenidos

1. [Problema y Objetivo](#-problema-y-objetivo)
2. [Funcionalidades del MVP](#-funcionalidades-del-mvp)
3. [Arquitectura del Sistema y Servicios AWS](#-arquitectura-del-sistema-y-servicios-aws)
4. [Estructura del Repositorio](#-estructura-del-repositorio)
5. [Ejecución Local con Docker Compose](#-ejecución-local-con-docker-compose)
6. [Ejecución del Cliente de Juego (Pygame + MediaPipe)](#-ejecución-del-cliente-de-juego-pygame--mediapipe)
7. [Despliegue en AWS (ECR + ECS Fargate)](#-despliegue-en-aws-ecr--ecs-fargate)
8. [Equipo y Flujo de Colaboración](#-equipo-y-flujo-de-colaboración)
9. [Reglas de Arquitectura](#-reglas-de-arquitectura)
10. [Aviso y Créditos](#-aviso-y-créditos)
11. [Aviso y Créditos](#-aviso-y-créditos)

---

## 1. Problema y Objetivo

El aprendizaje inicial de la Lengua de Señas Mexicana suele depender de materiales estáticos que no ofrecen retroalimentación inmediata sobre la postura de la mano. **Free LSM Style! (Bars & Signs en su versión local)** resuelve esta brecha combinando reconocimiento visual de señas en tiempo real con mecánicas de juego, niveles progresivos y un sistema web de perfiles y puntuaciones en la nube.

---

## 2. Funcionalidades del MVP

### Cliente de Juego Interactivo (`Python + Pygame + OpenCV + MediaPipe`)
- Captura video en tiempo real y detecta puntos clave (*landmarks*) de la mano.
- Utiliza el módulo base **`reglas_lsm.py` sin modificarlo**, encapsulando la lógica de niveles y estabilización de cuadros en un adaptador independiente (`lsm_adapter.py`).
- **Nivel 1 (Letras y Vocales):** Práctica guiada de letras base con pista visual y validación inmediata.
- **Nivel 2 (Sílabas Cortas LSM):** Encadenamiento dinámico de señas para formar sílabas cortas del diccionario LSM.
- **Pantalla de Resultados:** Resumen de puntuación obtenida y envío automático al backend en AWS.

### Gestión de Usuarios y Avatares
- Registro e inicio de sesión desde la web.
- Carga de foto de perfil mediante **Pre-signed URLs de Amazon S3** (subida directa y segura desde el navegador).

### Dashboard y Ranking Global
- Visualización de perfiles, avatares y tabla de posiciones actualizada en tiempo real desde **Amazon DynamoDB**.

---

## 3. Arquitectura del Sistema y Servicios AWS

| Componente / Servicio | Tecnología | Rol y Justificación en la Arquitectura |
| :--- | :--- | :--- |
| **Cliente del Juego** | Python, Pygame, OpenCV, MediaPipe | Ejecución local con acceso directo a webcam y baja latencia para detección de manos usando `reglas_lsm.py`. |
| **Backend API** | Python (FastAPI) | Expone endpoints REST para autenticación, generación de *pre-signed URLs*, diccionario LSM, registro de puntajes y ranking. Incluye endpoint `/lsm/predict` para detección de señas mediante el modelo entrenado. |
| **Amazon ECR** | Elastic Container Registry | Almacena y versiona las imágenes Docker del backend listas para despliegue. |
| **Amazon ECS Fargate** | Elastic Container Service | Ejecuta el contenedor del backend de forma *serverless* sin administrar servidores EC2, garantizando disponibilidad durante la demo. |
| **Amazon DynamoDB** | Base de datos NoSQL | Almacena perfiles de usuario (`Users`: nombre, email, fecha, `avatar_url`) y el historial de puntuaciones (`Scores`) con latencia de milisegundos. |
| **Amazon S3** | Simple Storage Service | Almacena las fotos de avatar de los usuarios mediante *pre-signed URLs*, evitando sobrecargar el backend con transferencia de archivos binarios. |
| **API Gateway** | Amazon API Gateway | Punto de entrada HTTPS que enruta tráfico al backend (ALB), a S3 para avatars (`/avatars/*`) y a buckets estáticos para la web. |
| **Entorno Local** | Docker Compose + LocalStack | Simula S3 y DynamoDB en local para desarrollar y probar todo el ecosistema sin consumir recursos ni depender de red. |

---

## 4. Estructura del Repositorio

```
free-lsm-style/
├── .github/                  # Plantillas de Issues y Pull Requests
├── docs/
│   ├── PRUEBAS_DETECCION_LSM.md
│   └── contrato-api.md       # Contrato de API: endpoints, esquemas, reglas comunes
├── infra/
│   └── init_localstack.py    # Script de inicialización de tablas DynamoDB y bucket S3 en LocalStack
├── backend/
│   ├── Dockerfile
│   ├── requirements.txt
│   ├── pytest.ini
│   ├── app/
│   │   ├── __init__.py
│   │   ├── main.py           # Entrypoint de la API FastAPI
│   │   ├── config.py         # Configuración por variables de entorno
│   │   ├── security.py       # Autenticación JWT y bcrypt
│   │   ├── aws.py            # Utilidades de AWS (S3 pre-signed URLs, etc.)
│   │   ├── errors.py         # Manejo de errores
│   │   ├── routers/
│   │   │   ├── __init__.py
│   │   │   ├── auth.py       # Registro y login
│   │   │   ├── avatar.py     # Pre-signed URLs y confirmación de avatar
│   │   │   ├── dictionary.py # Catálogo LSM
│   │   │   ├── health.py     # Endpoint de salud
│   │   │   ├── leaderboard.py# Ranking de puntuaciones
│   │   │   └── scores.py     # Registro de puntuaciones
│   │   ├── services/
│   │   │   ├── __init__.py
│   │   │   ├── users.py      # Lógica de usuarios
│   │   │   ├── scores.py     # Lógica de puntuaciones
│   │   │   └── _scan.py      # Utilidad de escaneo DynamoDB
│   │   ├── models/
│   │   │   ├── __init__.py
│   │   │   ├── auth.py       # Esquemas de autenticación
│   │   │   ├── user.py       # Esquema de usuario
│   │   │   ├── avatar.py     # Esquema de avatar
│   │   │   ├── scores.py     # Esquema de puntuación
│   │   │   ├── leaderboard.py# Esquema de ranking
│   │   │   └── common.py     # Esquemas comunes
│   │   ├── data/
│   │   │   └── dictionary.json # Diccionario LSM (niveles 1 y 2)
│   │   └── lsm/              # Lógica de detección LSM (reglas copiadas de reglas_lsm.py + clasificador)
│   │       └── modelo_lsm.joblib  # Modelo entrenado (no subir a ECR sin revisar .dockerignore)
│   └── tests/
│       ├── __init__.py
│       ├── conftest.py
│       ├── test_auth.py
│       ├── test_avatar.py
│       ├── test_dictionary.py
│       ├── test_health.py
│       ├── test_leaderboard.py
│       ├── test_scores.py
│       └── test_aws.py
├── game-client/
│   ├── Dockerfile
│   ├── requirements.txt
│   ├── requirements-dev.txt
│   ├── pytest.ini
│   ├── main.py               # Bucle principal del juego (Pygame + OpenCV + MediaPipe)
│   ├── lsm_adapter.py        # Adaptador de reglas_lsm.py (niveles, estabilización)
│   ├── api_client.py         # Cliente HTTP al backend AWS
│   ├── detector_vocales.py   # Detector aislado de vocales
│   ├── detector_silabas.py   # Detector aislado de sílabas
│   ├── reglas_lsm.py         # Módulo core de reglas LSM (INTTACTO, no modificar)
│   ├── hand_landmarker.task  # Modelo MediaPipe (NO subir a repo, ver .gitignore)
│   ├── modelo_lsm.joblib     # Modelo entrenado (no subir a ECR sin revisar .dockerignore)
│   ├── ui/                   # Interfaz de usuario en Pygame
│   │   ├── __init__.py
│   │   ├── base.py
│   │   ├── camara.py
│   │   ├── diccionario.py
│   │   ├── grafico.py
│   │   ├── menu.py
│   │   ├── partida.py
│   │   ├── resultados.py
│   │   ├── sesion.py
│   │   └── audio.py
│   ├── assets/
│   │   ├── sprites/
│   │   │   └── personajes/   (Nino.png, Nina.png, Chico.png, Chica.png)
│   │   ├── arte/
│   │   │   ├── manos/        (A.png ... Z.png, posiciones.json)
│   │   │   ├── fondo_calle.png
│   │   │   ├── fondo_diccionario.png
│   │   │   └── logo.png
│   │   └── fuentes/          (PressStart2P, LuckiestGuy, LilitaOne + LICENCIAS)
│   └── tests/
│       ├── __init__.py
│       ├── conftest.py
│       ├── test_lsm_adapter.py
│       ├── test_integracion.py
│       └── test_api_client.py
└── README.md
```

> **Nota:** La carpeta `web/` (HTML estático anterior) fue reemplazada por `game-client/ui/` (interfaz en Pygame). No existe carpeta `frontend/` en el repositorio actual.

---

## 5. Ejecución Local con Docker Compose

Permite levantar la API y los servicios simulados de AWS (**S3** y **DynamoDB** mediante LocalStack) sin necesidad de credenciales en la nube.

### Requisitos previos
- Docker y Docker Compose instalados.
- Python 3.10+ para el cliente de juego local.

### Pasos

1. **Clonar el repositorio:**
   ```bash
   git clone https://github.com/<tu-usuario-o-org>/free-lsm-style.git
   cd free-lsm-style
   ```

2. **Configurar variables de entorno del backend:**
   ```bash
   cd backend
   cp .env.example .env   # crear si no existe
   # Editar backend/.env con los valores necesarios
   cd ..
   ```

3. **Levantar servicios con Docker Compose:**
   ```bash
   docker compose up --build
   ```

4. **Accesos locales:**
   - **Backend API (Swagger Docs):** `http://localhost:8000/docs`
   - **LocalStack (S3/DynamoDB simulado):** `http://localhost:4566`

### Ejecutar el cliente de juego localmente

```bash
cd game-client
python -m venv .venv
.venv\Scripts\Activate.ps1   # En Windows
# o: source .venv/bin/activate   # En Linux/Mac
pip install -r requirements.txt
python main.py
```

> Nota: El cliente de juego ejecuta localmente con acceso directo a la webcam. No forma parte de `docker compose`; se ejecuta por separado en el equipo del usuario.

---

## 6. Despliegue en AWS (ECR + ECS Fargate)

### 1. Construir y subir la imagen del backend a Amazon ECR
```bash
aws ecr get-login-password --region <REGION> | docker login --username AWS --password-stdin <ACCOUNT_ID>.dkr.ecr.<REGION>.amazonaws.com
docker build -t free-lsm-backend ./backend
docker tag free-lsm-backend:latest <ACCOUNT_ID>.dkr.ecr.<REGION>.amazonaws.com/free-lsm-backend:latest
docker push <ACCOUNT_ID>.dkr.ecr.<REGION>.amazonaws.com/free-lsm-backend:latest
```

### 2. Desplegar en ECS Fargate
- Crear clúster ECS Fargate.
- Crear task definition apuntando a la imagen subida a ECR.
- Configurar IAM Task Role con permisos sobre DynamoDB (`Users`, `Scores`) y S3 (`s3:PutObject`, `s3:GetObject` en el bucket de avatares).
- Configurar security groups y load balancer (ALB) para exponer el endpoint público.
- Configurar API Gateway (HTTP API) para enrutar: API → ALB, `/avatars/*` → bucket de S3, resto → bucket de web (opcional).

### 3. Variables de entorno en ECS
Configurar en la tarea de ECS:
- `AWS_REGION`
- `USERS_TABLE`, `SCORES_TABLE`
- `AVATARS_BUCKET`
- `AVATARS_CDN_URL` (opcional, si se usa CloudFront)
- `JWT_SECRET` (usar AWS Secrets Manager)
- `JWT_EXPIRES_MINUTES`
- `CORS_ORIGINS`

---

## 8. Equipo y Flujo de Colaboración

- **Rama `main`:** Código estable y listo para demostración. Todo cambio entra mediante *Pull Request*.
- **Ramas de trabajo:** `feat/game-client`, `feat/backend-aws`, `feat/game-client-ui`.
- **Regla de arquitectura:** El archivo `game-client/reglas_lsm.py` se mantiene **sin modificaciones**; cualquier ajuste de jugabilidad o niveles se implementa en `game-client/lsm_adapter.py` o en `backend/app/lsm/` para el backend.

---

## 9. Reglas de Arquitectura

1. **`reglas_lsm.py` es intocable:** Es el módulo core de reglas LSM existente. No se modifica directamente. Cualquier ajuste se hace en `lsm_adapter.py` (cliente) o `backend/app/lsm/` (backend).
2. **Variables de entorno nunca se suben:** Solo se suben `.env.example`. Los archivos `.env` locales y secrets de AWS (JWT_SECRET, claves de acceso) se gestionan por separado.
3. **Modelos binarios no se suben al repo:** `hand_landmarker.task` y `modelo_lsm.joblib` no deben versionarse en Git. Se empaquetan en el Dockerfile o se descargan en runtime.
4. **Separación de capas:** Detección (CV), motor de juego, API y frontend son módulos independientes con interfaces claras.

---

## 11. Aviso y Créditos

### ⚠️ Aviso de Propósito Educativo

Este proyecto fue desarrollado como parte de un **hackathon** y tiene un propósito **estrictamente educativo y de aprendizaje**. No está destinado a uso comercial, diagnóstico médico, ni como herramienta certificada de enseñanza de Lengua de Señas Mexicana.

Los objetivos principales de este proyecto fueron:

- Aprender desarrollo de software full-stack con Python (FastAPI, Pygame, OpenCV, MediaPipe).
- Practicar servicios cloud de AWS: ECR, ECS Fargate, DynamoDB, S3, API Gateway, Secrets Manager.
- Aplicar buenas prácticas de desarrollo: GitFlow, Pull Requests, pruebas unitarias, Docker, variables de entorno, separación de capas.
- Trabajar en equipo de 4 personas con metodologías ágiles durante un sprint corto.

### Tecnologías utilizadas

- **Lenguajes:** Python (backend, cliente de juego).
- **Visión por computadora:** OpenCV, MediaPipe.
- **Juego:** Pygame.
- **Backend:** FastAPI, boto3, PyJWT, bcrypt.
- **Base de datos:** Amazon DynamoDB.
- **Almacenamiento:** Amazon S3.
- **Despliegue:** Docker, Amazon ECR, Amazon ECS Fargate, Amazon API Gateway.
- **Entorno local:** Docker Compose, LocalStack.

### Agradecimientos

Gracias a los miembros del equipo por su colaboración durante el desarrollo de este hackathon.