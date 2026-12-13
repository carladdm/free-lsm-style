# Guía de Contribución — Free LSM Style!

Este documento explica cómo colaborar en el repositorio `free-lsm-style`. Si eres nuevo en el equipo, léelo antes de crear tu primera rama o Pull Request.

---

## 1. Ramas del repositorio

| Rama | Propósito | Reglas |
|------|-----------|--------|
| `main` | Código estable y listo para demostración. | **No se permite push directo.** Todo cambio entra mediante Pull Request aprobado. |
| `develop` | Rama de integración. Aquí se acumulan las features antes de pasar a `main`. | Se crea desde `main` al iniciar el sprint. Se protege igual que `main`. |
| `feat/` | Nueva funcionalidad (una por issue). | Se crea desde `develop`. Ejemplo: `feat/game-client-detector`. |
| `bugfix/` | Corrección de error en `develop` o `main`. | Se crea desde la rama afectada. |
| `hotfix/` | Corrección crítica en producción (`main`). | Se fusiona a `main` y a `develop`. |
| `release/` | Preparación de versión para desplegar. | Se crea desde `develop` antes del demo final. |

---

## 2. Flujo de trabajo por tarea

1. **Crear o tomar un issue** en el repositorio. Cada rama de trabajo debe tener un issue asociado.
2. **Crear una rama** desde `develop` con nombre descriptivo:  
   `git checkout -b feat/game-client-detector develop`
3. **Desarrollar en tu rama.** Haz commits pequeños y descriptivos.
4. **Abrir un Pull Request** hacia `develop` (no directamente a `main`).
5. **Esperar revisión.** Otro integrante del equipo debe aprobar el PR antes del merge.
6. **Mergear a `develop`** una vez aprobado y pasando las pruebas.
7. **Al finalizar el sprint**, crear una rama `release/mvp-v1.0` desde `develop` para ajustes finales, y luego mergear a `main`.

---

## 3. Reglas de Pull Request

Cada PR debe incluir:

- **Título claro** que resuma el cambio.
- **Descripción** de qué se hizo y por qué.
- **Issue vinculado** (ej. `Closes #12`).
- **Lista de cambios** (qué archivos se crearon, modificaron o eliminaron).
- **Pruebas realizadas** (ej. "Se probó detección de letras A, B, M con cámara local").
- **Capturas de pantalla** si hay cambios visuales (sprites, pantallas web, dashboard).
- **Nota sobre variables de entorno** si se agregó o modificó alguna.

**Regla de aprobación:** mínimo **1 aprobación** de otro integrante antes de hacer merge.

**No hacer merge** si hay conflictos sin resolver o si las pruebas locales fallan.

---

## 4. Convenciones de commits

Usa el formato [Conventional Commits](https://www.conventionalcommits.org/):

```
<tipo>(<ámbito>): <descripción>

Tipos:
- feat: nueva funcionalidad
- fix: corrección de error
- docs: cambios en documentación
- style: formato, sangría, puntos y coma (sin cambios de lógica)
- refactor: cambio de código que no corrige error ni agrega功能
- test: agregar o corregir pruebas
- chore: tareas de mantenimiento (dependencias, CI, etc.)

Ejemplos:
- feat(game-client): agregar adaptador de niveles LSM
- fix(backend): corregir CORS en endpoint de avatar
- docs(readme): agregar instrucciones de despliegue en ECS
```

---

## 5. Regla de arquitectura (importante)

El archivo **`game-client/reglas_lsm.py` se mantiene sin modificaciones**.  
Es el módulo core de reglas LSM existente y no debe tocarse.

Cualquier ajuste de jugabilidad, niveles, estabilización de cuadros o lógica de juego se implementa en **`game-client/lsm_adapter.py`** o en archivos nuevos dentro de `game-client/`, pero nunca editando `reglas_lsm.py` directamente.

---

## 6. Entorno local y variables de entorno

- Nunca subas archivos `.env` al repositorio.
- Copia los ejemplos: `cp game-client/.env.example game-client/.env`, etc.
- Las variables reales se inyectan en Docker Compose (local) o en ECS Fargate (producción).
- Nunca compartas credenciales raíz de AWS ni claves secretas en chats ni en el repo.

---

## 7. Reuniones y sincronía

- **Stand-up diario:** 09:00, 15 minutos, Google Meet o Discord (pantalla compartida).
- **Sincronía de medio día:** 14:00, 10 minutos, solo si hay bloqueos críticos.
- **Demo del MVP:** último día del sprint, 16:00, todo el equipo.

---

## 8. Cómo reportar un bug o solicitar una feature

- Usa las plantillas de Issue en `.github/ISSUE_TEMPLATE/`.
- Para bugs: describe pasos para reproducir, comportamiento esperado y comportamiento actual.
- Para features: describe el valor para el usuario y criterios de aceptación sugeridos.

---

## 9. Código de conducta breve

- Sé respetuoso en comentarios de Pull Requests y Issues.
- Critica el código, no a la persona.
- Si tienes dudas, pregunta en el stand-up o en el grupo de mensajería del equipo.
