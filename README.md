# Free LSM Style! — Juego Interactivo de Lengua de Señas Mexicana (LSM) en AWS

> **Aprende y practica Lengua de Señas Mexicana (LSM) frente a tu cámara web** con retroalimentación visual en tiempo real, niveles progresivos y un ranking global impulsado por servicios cloud de AWS.
>
> 🌐 **Demo en línea y video de presentación (AWS `us-east-2`):** [Ver Demo en Vivo (`demo.html`)](https://ftq9xrlvxf.execute-api.us-east-2.amazonaws.com/demo.html)

**Free LSM Style! (Bars & Signs en su versión local)** es una aplicación gamificada para aprender y practicar **Lengua de Señas Mexicana (LSM)** mediante visión por computadora en tiempo real y servicios cloud escalables en **AWS**.

El jugador practica señas frente a su cámara web en dos niveles progresivos (letras/vocales y sílabas cortas), acumula puntos y compite en un tablero web global con perfil y avatar personalizado.

---

## Tabla de Contenidos

 1. [Problema y Propuesta de Valor](#1-problema-y-propuesta-de-valor)
 2. [Funcionalidades del MVP](#2-funcionalidades-del-mvp)
 3. [Arquitectura del Sistema y Servicios AWS](#3-arquitectura-del-sistema-y-servicios-aws)
 4. [Estructura del Repositorio](#4-estructura-del-repositorio)
 5. [Ejecución Local con Docker Compose](#5-ejecución-local-con-docker-compose)
 6. [Ejecución del Cliente de Juego y Pruebas](#6-ejecución-del-cliente-de-juego-y-pruebas)
 7. [Despliegue en AWS (ECR + ECS Fargate)](#7-despliegue-en-aws-ecr--ecs-fargate)
 8. [Reglas de Arquitectura y Colaboración](#8-reglas-de-arquitectura-y-colaboración)
 9. [Próximos Pasos (Roadmap)](#9-próximos-pasos-roadmap)
10. [Equipo, Aviso y Créditos](#10-equipo-aviso-y-créditos)

## 1. Problema y Propuesta de Valor

Quienes comienzan a aprender Lengua de Señas Mexicana suelen depender de imágenes estáticas o videos sin retroalimentación inmediata sobre si la postura de su mano es correcta.

**Free LSM Style!** cierra esa brecha combinando:

* **Visión por computadora en tiempo real:** Detecta puntos clave (*landmarks*) de la mano mediante cámara web y valida la seña al instante.
* **Aprendizaje gamificado:** Progresión por niveles, guía visual de diccionario, personajes seleccionables y puntaje por desempeño.
* **Backend cloud escalable en AWS:** Persistencia de perfiles, avatares y ranking global con arquitectura desacoplada y reproducible en local.

## 2. Funcionalidades del MVP

### Cliente de Juego Interactivo (`Python + Pygame + OpenCV + MediaPipe`)

* **Detección en tiempo real:** Captura video desde la webcam y extrae coordenadas de la mano en cada cuadro.
* **Motor de reglas protegido:** Utiliza el módulo base **`reglas_lsm.py` sin modificarlo**, encapsulando niveles y estabilización de detección en `lsm_adapter.py`.
* **Nivel 1 — Letras y Vocales:** Práctica guiada de letras base (`A, E, I, O, U`) con pista visual y validación inmediata.
* **Nivel 2 — Sílabas Cortas LSM:** Encadenamiento de señas para formar sílabas cortas (`MA, PA, LA, SA, TA`) del diccionario LSM.
* **Interfaz integrada (`game-client/ui/`):** Menú principal, selección de personaje, vista de diccionario, pantalla de partida con cámara y resumen de resultados conectado al backend.

### Gestión de Usuarios, Avatares y Ranking Cloud

* **Autenticación:** Registro e inicio de sesión con contraseñas cifradas (`bcrypt`) y tokens `JWT`.
* **Avatares en Amazon S3:** Carga segura de foto de perfil mediante **Pre-signed URLs** de S3 sin transferir binarios pesados a través del servidor API.
* **Ranking Global en DynamoDB:** Registro automático de puntuaciones al finalizar cada partida y consulta del *leaderboard* actualizado.

## 3. Arquitectura del Sistema y Servicios AWS

### Flujo de Datos End-to-End

1. **Captura y detección local:** El cliente en Pygame captura la cámara con OpenCV + MediaPipe y evalúa la seña mediante `lsm_adapter.py` + `reglas_lsm.py`.
2. **Autenticación y perfil:** El cliente se comunica vía HTTPS (Amazon CloudFront + ALB) con la API FastAPI en **ECS Fargate**.
3. **Gestión de avatar:** La API genera una **Pre-signed URL** para subir y consultar imágenes directamente en **Amazon S3**.
4. **Persistencia y ranking:** Al concluir la partida, el cliente envía el puntaje (`POST /scores`), se almacena en **Amazon DynamoDB** y actualiza el tablero global (`GET /leaderboard`).

### Servicios y Tecnologías Utilizadas

| Componente / Servicio | Tecnología | Rol y Justificación en la Arquitectura | 
| :--- | :--- | :--- | 
| **Cliente e Interfaz del Juego** | Python, Pygame, OpenCV, MediaPipe | Ejecución nativa con acceso directo a la webcam, baja latencia en detección de manos y UI completa en `game-client/ui/`. | 
| **Backend API** | Python (FastAPI) | Endpoints REST para autenticación, *pre-signed URLs*, diccionario LSM, registro de puntajes, ranking y predicción (`/lsm/predict`). | 
| **Amazon ECR** | Elastic Container Registry | Almacena y versiona las imágenes Docker del backend listas para despliegue continuo. | 
| **Amazon ECS Fargate** | Elastic Container Service | Ejecuta el contenedor de la API de forma *serverless* sin administrar instancias EC2. | 
| **Amazon DynamoDB** | Base de datos NoSQL | Almacena usuarios (`Users`) y puntuaciones (`Scores`) con respuesta en milisegundos. | 
| **Amazon S3** | Simple Storage Service | Almacena la web estática y los avatares (subidos con *pre-signed URLs*). Buckets privados: solo CloudFront los lee. | 
| **Amazon CloudFront + ALB** | CDN, enrutamiento y balanceo | Único dominio HTTPS: sirve la web y los avatares desde S3 privado (OAC) y envía la API al ALB, que solo acepta tráfico de CloudFront. | 
| **Entorno Local** | Docker Compose + LocalStack | Emula S3 y DynamoDB localmente para desarrollar y probar sin depender de credenciales en la nube. | 

## 4. Estructura del Repositorio

```text
free-lsm-style/
├── .github/                  # Plantillas de Issues y Pull Requests
├── docs/
│   ├── PRUEBAS_DETECCION_LSM.md
│   └── contrato-api.md       # Contrato de API: endpoints, esquemas y reglas comunes
├── infra/
│   └── init_localstack.py    # Inicialización de tablas DynamoDB y bucket S3 en LocalStack
├── backend/
│   ├── Dockerfile
│   ├── requirements.txt
│   ├── pytest.ini
│   ├── app/
│   │   ├── main.py           # Entrypoint de FastAPI
│   │   ├── config.py         # Configuración por variables de entorno
│   │   ├── security.py       # Autenticación JWT y bcrypt
│   │   ├── aws.py            # Integración con S3 (pre-signed URLs) y DynamoDB
│   │   ├── routers/          # auth, avatar, dictionary, health, leaderboard, scores
│   │   ├── services/         # Lógica de negocio (users, scores)
│   │   ├── models/           # Esquemas Pydantic
│   │   ├── data/             # dictionary.json (niveles 1 y 2)
│   │   └── lsm/              # Lógica de evaluación LSM en backend
│   └── tests/                # Suite de pruebas unitarias e integración (pytest)
├── game-client/
│   ├── Dockerfile
│   ├── requirements.txt
│   ├── requirements-dev.txt
│   ├── main.py               # Bucle principal del juego (Pygame + OpenCV + MediaPipe)
│   ├── reglas_lsm.py         # ⚠️ Módulo core de reglas LSM (INTACTO, no modificar)
│   ├── lsm_adapter.py        # Adaptador de niveles 1 y 2 + estabilización de frames
│   ├── detector_vocales.py   # Detector especializado para Nivel 1
│   ├── detector_silabas.py   # Detector especializado para Nivel 2
│   ├── api_client.py         # Cliente HTTP hacia el backend AWS
│   ├── ui/                   # Pantallas Pygame (menú, cámara, diccionario, partida, resultados)
│   ├── assets/               # Sprites de personajes, manos LSM, fondos y tipografías
│   └── tests/                # Pruebas del adaptador, integración y cliente API
├── docker-compose.yml        # Orquestación local (Backend + LocalStack)
└── README.md
```

## 5. Ejecución Local con Docker Compose

Levanta la API en FastAPI y los servicios simulados de AWS (**S3** y **DynamoDB** mediante LocalStack) sin necesidad de cuenta ni credenciales cloud.

### Requisitos Previos

* **Docker** y **Docker Compose** instalados.
* **Python 3.10+** y cámara web funcional para el cliente del juego.

### Pasos de Inicio Rápido

1. **Clonar el repositorio:**
   ```bash
   git clone https://github.com/carladdm/free-lsm-style.git
   cd free-lsm-style
   ```

2. **Configurar variables de entorno del backend:**
   ```bash
   cp backend/.env.example backend/.env
   ```
   *(Ajusta los valores locales si es necesario; por defecto apunta a LocalStack).*

3. **Levantar Backend y LocalStack:**
   ```bash
   docker compose up --build
   ```

4. **Verificar servicios activos:**
   * **Documentación interactiva (Swagger UI):** `http://localhost:8000/docs`
   * **Healthcheck API:** `http://localhost:8000/health`
   * **LocalStack (S3 / DynamoDB):** `http://localhost:4566`

## 6. Ejecución del Cliente de Juego y Pruebas

### Iniciar el Cliente Pygame

El cliente se ejecuta de forma nativa en el equipo del usuario para acceder directamente a la cámara web y a la ventana gráfica:

```bash
cd game-client
python -m venv .venv

# Windows (PowerShell):
.venv\Scripts\Activate.ps1
# Linux / macOS:
source .venv/bin/activate

pip install -r requirements.txt
python main.py
```

> **Nota:** Configura la URL del backend (`http://localhost:8000` en local o la URL pública de AWS en producción) en las variables de entorno del cliente antes de iniciar sesión.

### Ejecutar Pruebas Automatizadas (`pytest`)

El proyecto cuenta con pruebas unitarias y de integración tanto en `backend/` como en `game-client/`:

```bash
# Pruebas del backend
cd backend && pytest

# Pruebas del cliente de juego
cd game-client && pytest
```

## 7. Despliegue en AWS (ECR + ECS Fargate)

* **Entorno desplegado (Demo & Video):** [https://ftq9xrlvxf.execute-api.us-east-2.amazonaws.com/demo.html](https://ftq9xrlvxf.execute-api.us-east-2.amazonaws.com/demo.html)

Toda la infraestructura está en [`infra/aws.yml`](infra/aws.yml) (CloudFormation): DynamoDB, S3, ECR, ECS Fargate, ALB, Secrets Manager, roles de IAM y CloudFront. Se crea y se borra con un comando.

### 1. Crear el stack (sin tareas todavía)

```bash
aws cloudformation deploy --stack-name free-lsm-style --template-file infra/aws.yml \
  --capabilities CAPABILITY_NAMED_IAM \
  --parameter-overrides VpcId=<VPC_ID> SubnetIds=<SUBNET_1>,<SUBNET_2> \
    CloudFrontPrefixListId=<PREFIX_LIST_ID> DesiredCount=0
```

`CloudFrontPrefixListId` es la prefix list administrada `com.amazonaws.global.cloudfront.origin-facing` de la región.

### 2. Construir y subir la imagen del backend a Amazon ECR

```bash
aws ecr get-login-password --region <REGION> | docker login --username AWS --password-stdin <ACCOUNT_ID>.dkr.ecr.<REGION>.amazonaws.com
docker build --platform linux/amd64 -t free-lsm-style-api ./backend
docker tag free-lsm-style-api:latest <ACCOUNT_ID>.dkr.ecr.<REGION>.amazonaws.com/free-lsm-style-api:latest
docker push <ACCOUNT_ID>.dkr.ecr.<REGION>.amazonaws.com/free-lsm-style-api:latest
```

### 3. Levantar la API y subir la web

* Repetir el `deploy` del paso 1 con `DesiredCount=1`.
* `aws s3 sync web/ s3://<WebBucketName>/` e invalidar la caché de CloudFront (`aws cloudfront create-invalidation --distribution-id <DistributionId> --paths "/*"`).
* `WebBucketName`, `DistributionId` y la URL pública salen de los *Outputs* del stack.

### 4. Variables de entorno en producción

Las define la plantilla en la tarea de ECS:

* `AWS_REGION` — Región de despliegue (`us-east-2`).
* `USERS_TABLE` / `SCORES_TABLE` — Nombres de las tablas en DynamoDB.
* `AVATARS_BUCKET` — Bucket S3 para fotos de perfil.
* `AVATARS_CDN_URL` — Dominio de CloudFront desde el que se ven los avatares. **Obligatoria en AWS:** sin ella la API no arranca.
* `CORS_ORIGINS` — Dominio de CloudFront.
* `JWT_SECRET` — Gestionado mediante **AWS Secrets Manager**.
* `JWT_EXPIRES_MINUTES`.

### 5. Borrar todo

Vaciar los buckets de la web y de avatares, y después `aws cloudformation delete-stack --stack-name free-lsm-style`.

## 8. Reglas de Arquitectura y Colaboración

1. **`reglas_lsm.py` es intocable:** El módulo base de reglas LSM se mantiene intacto. Toda lógica de niveles, tolerancia de cuadros o adaptaciones vive en `game-client/lsm_adapter.py` o `backend/app/lsm/`.
2. **Cero secretos en el repositorio:** Solo se versionan plantillas `.env.example`. Las credenciales y secretos viven en variables locales o en AWS Secrets Manager.
3. **Binarios pesados fuera de Git:** `hand_landmarker.task` se excluye en `.gitignore` y se descarga aparte. `modelo_lsm.joblib` (≈ 770 KB) sí se versiona en `backend/app/data/` y `game-client/`, porque la imagen de Docker y el cliente lo necesitan.
4. **Flujo de trabajo en equipo:** Trabajo basado en ramas (`develop` y ramas `feat/*`) con integración hacia `main` mediante *Pull Requests* y pruebas automatizadas.

## 9. Próximos Pasos (Roadmap)

* Ampliar el diccionario LSM con palabras completas y expresiones cotidianas (Nivel 3).
* Incorporar retroalimentación dinámica de postura por articulación para guiar al usuario cuando una seña esté cerca de completarse.
* Añadir modo desafío contrarreloj y logros desbloqueables vinculados al perfil en DynamoDB.

## 10. Equipo, Aviso y Créditos

### Equipo de Desarrollo

Proyecto construido de forma colaborativa durante el sprint de hackathon por:

* **Fernando Exequiel Garcia Nievas**
* **Joshua Alexander**
* **Carla Di Monno**

Áreas cubiertas en el proyecto:
* **Visión por Computadora y Motor de Juego:** Integración MediaPipe/OpenCV, `lsm_adapter.py` y detectores de niveles.
* **Interfaz de Usuario y Arte:** Pantallas interactivas, diccionario visual, sprites y experiencia de usuario.
* **Backend API y Seguridad:** FastAPI, autenticación JWT/bcrypt, contratos de API y suite de pruebas.
* **Arquitectura Cloud e Infraestructura:** Docker Compose, LocalStack, ECR, ECS Fargate, DynamoDB, S3, CloudFront y CloudFormation.

### ⚠️ Aviso de Propósito Educativo

Este proyecto fue desarrollado como parte del **Hackathon AWS desde cero + Código Facilito** con fines estrictamente educativos y de aprendizaje práctico en arquitectura cloud, visión por computadora y desarrollo ágil. No está destinado a uso comercial ni constituye una herramienta médica o educativa certificada de enseñanza de Lengua de Señas Mexicana.