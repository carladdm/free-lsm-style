# Free LSM Style! — Juego Interactivo de Lengua de Señas Mexicana (LSM) en AWS

**Free LSM Style!** es una aplicación gamificada para aprender y practicar **Lengua de Señas Mexicana (LSM)** mediante visión por computadora en tiempo real y servicios cloud escalables en **AWS**.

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

---

## Problema y Objetivo

El aprendizaje inicial de la Lengua de Señas Mexicana suele depender de materiales estáticos que no ofrecen retroalimentación inmediata sobre la postura de la mano. **Free LSM Style!** resuelve esta brecha combinando reconocimiento visual de señas en tiempo real con mecánicas de juego, niveles progresivos y un sistema web de perfiles y puntuaciones en la nube.

---

## Funcionalidades del MVP

* **Cliente de Juego Interactivo (`Python + Pygame + OpenCV + MediaPipe`):**
  * Captura video en tiempo real y detecta puntos clave (*landmarks*) de la mano.
  * Utiliza el módulo base **`reglas_lsm.py` sin modificarlo**, encapsulando la lógica de niveles y estabilización de cuadros en un adaptador independiente (`lsm_adapter.py`).
  * **Nivel 1 (Letras y Vocales):** Práctica guiada de letras base con pista visual y validación inmediata.
  * **Nivel 2 (Sílabas Cortas LSM):** Encadenamiento dinámico de señas para formar sílabas cortas del diccionario LSM.
  * **Pantalla de Resultados:** Resumen de puntuación obtenida y envío automático al backend en AWS.
* **Gestión de Usuarios y Avatares:**
  * Registro e inicio de sesión desde la web.
  * Carga de foto de perfil mediante **Pre-signed URLs de Amazon S3** (subida directa y segura desde el navegador).
* **Dashboard y Ranking Global:**
  * Visualización de perfiles, avatares y tabla de posiciones actualizada en tiempo real desde **Amazon DynamoDB**.

---

## Arquitectura del Sistema y Servicios AWS

![Diagrama de Arquitectura AWS](docs/arquitectura-aws.png)

| Componente / Servicio | Tecnología | Rol y Justificación en la Arquitectura |
| :--- | :--- | :--- |
| **Cliente del Juego** | Python, Pygame, OpenCV, MediaPipe | Ejecución local con acceso directo a webcam y baja latencia para detección de manos usando `reglas_lsm.py`. |
| **Backend API** | Python (FastAPI) | Expone endpoints REST para autenticación, generación de *pre-signed URLs*, diccionario LSM, registro de puntajes y ranking. |
| **Amazon ECR** | Elastic Container Registry | Almacena y versiona las imágenes Docker del backend listas para despliegue. |
| **Amazon ECS Fargate** | Elastic Container Service | Ejecuta el contenedor del backend de forma *serverless* sin administrar servidores EC2, garantizando disponibilidad durante la demo. |
| **Amazon DynamoDB** | Base de datos NoSQL | Almacena perfiles de usuario (`Users`: nombre, email, fecha, `avatar_url`) y el historial de puntuaciones (`Scores`) con latencia de milisegundos. |
| **Amazon S3** | Simple Storage Service | Almacena las fotos de avatar de los usuarios mediante *pre-signed URLs*, evitando sobrecargar el backend con transferencia de archivos binarios. |
| **Frontend Web** | HTML/JS/React | Interfaz web para registro/login, subida de avatar y tablero de puntuaciones. |
| **Entorno Local** | Docker Compose + LocalStack | Simula S3 y DynamoDB en local para desarrollar y probar todo el ecosistema sin consumir recursos ni depender de red. |

---

## Estructura del Repositorio

```text
free-lsm-style/
├── .github/                  # Plantillas de Issues y Pull Requests
├── docs/                     # Diagrama de arquitectura y guion de demo
├── game-client/              # Cliente local (Pygame + OpenCV + MediaPipe)
│   ├── reglas_lsm.py         # Módulo core de reglas LSM (intacto)
│   ├── lsm_adapter.py        # Adaptador de niveles 1 y 2 + estabilización
│   ├── main.py               # Loop principal del juego y UI
│   └── api_client.py         # Conexión HTTP con el backend
├── backend/                  # API Python (FastAPI) contenedorizada para ECR/Fargate
│   ├── app/
│   │   ├── routers/          # Endpoints: auth, avatar, dictionary, scores
│   │   ├── services/         # Integración con DynamoDB y S3
│   │   └── models/           # Esquemas de datos
│   └── Dockerfile
├── frontend/                 # Aplicación web (Registro, Avatar, Ranking)
├── infra/                    # Scripts de inicialización local y políticas CORS S3
├── docker-compose.yml        # Orquestación local (LocalStack + Backend + Frontend)
└── README.md
```

---

## Ejecución Local con Docker Compose

Permite levantar toda la plataforma web, la API y los servicios simulados de AWS (**S3** y **DynamoDB** mediante LocalStack) sin necesidad de credenciales en la nube:

1. **Clonar el repositorio:**
   ```bash
   git clone https://github.com/<tu-usuario-o-org>/senaflow-lsm.git
   cd senaflow-lsm
   ```

2. **Configurar variables de entorno:**
   ```bash
   cp backend/.env.example backend/.env
   cp frontend/.env.example frontend/.env
   cp game-client/.env.example game-client/.env
   ```

3. **Levantar servicios con Docker Compose:**
   ```bash
   docker compose up --build
   ```

4. **Accesos locales:**
   * **Frontend Web:** `http://localhost:3000`
   * **Backend API (Swagger Docs):** `http://localhost:8000/docs`

---

## Ejecución del Cliente de Juego (Pygame + MediaPipe)

El cliente del juego se ejecuta de forma nativa en el equipo del usuario para acceder directamente a la cámara web y a la ventana gráfica:

1. **Crear entorno virtual e instalar dependencias:**
   ```bash
   cd game-client
   python -m venv .venv
   source .venv/bin/activate   # En Windows: .venv\Scripts\activate
   pip install -r requirements.txt
   ```

2. **Iniciar el juego:**
   ```bash
   python main.py
   ```
   *(Asegúrate de tener `API_BASE_URL` apuntando a `http://localhost:8000` para pruebas locales o a la URL de ECS Fargate para producción).*

---

## Despliegue en AWS (ECR + ECS Fargate)

1. **Construir y subir la imagen del backend a Amazon ECR:**
   ```bash
   aws ecr get-login-password --region <REGION> | docker login --username AWS --password-stdin <ACCOUNT_ID>.dkr.ecr.<REGION>.amazonaws.com
   docker build -t senaflow-backend ./backend
   docker tag senaflow-backend:latest <ACCOUNT_ID>.dkr.ecr.<REGION>.amazonaws.com/senaflow-backend:latest
   docker push <ACCOUNT_ID>.dkr.ecr.<REGION>.amazonaws.com/senaflow-backend:latest
   ```

2. **Actualizar el servicio en ECS Fargate:**
   * Desplegar una nueva revisión de la *Task Definition* apuntando a la imagen actualizada en ECR, con un *IAM Task Role* con permisos sobre las tablas de **DynamoDB** (`Users`, `Scores`) y el bucket de **S3** (`s3:PutObject`, `s3:GetObject`).

---

## Equipo y Flujo de Colaboración

* **Rama `main`:** Código estable y listo para demostración. Todo cambio entra mediante *Pull Request*.
* **Ramas de trabajo:** `feat/game-client`, `feat/backend-aws`, `feat/frontend-web`.
* **Regla de arquitectura:** El archivo `game-client/reglas_lsm.py` se mantiene sin modificaciones; cualquier ajuste de jugabilidad o niveles se implementa en `lsm_adapter.py`.