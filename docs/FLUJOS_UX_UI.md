# Flujos de UX/UI — Free LSM Style

**Versión:** 1.0  
**Fecha:** 14 de diciembre de 2026  
**Estado:** MVP inicial (flujo web sin detección de cámara en tiempo real)  
**Rol:** Product Owner / UX/UI / Front-end ligero  

---

## 1. Pantallas del MVP

| Pantalla | Propósito | Elementos clave |
|----------|-----------|-----------------|
| Entrada (`index.html`) | Puerta de acceso al sistema | Botón "Iniciar sesión" y botón "Crear cuenta" |
| Iniciar sesión (`login.html`) | Acceso de usuario existente | Email, contraseña, botón ingresar |
| Registro (`register.html`) | Creación de nuevo usuario | Nombre completo, email, contraseña, foto de perfil opcional |
| Selección de avatar (`avatar-selection.html`) | Elegir representación visual | 4 personajes pixel art (Nino, Nina, Chico, Chica) o cargar foto propia |
| Partida (`game.html`) | Jugar y practicar LSM | Letra objetivo en pantalla, botones acierto/error, puntuación, avatar del usuario |
| Resultados (`dashboard.html`) | Ver puntuación final | Avatar, nombre de usuario, puntuación obtenida, tablero ficticio |

---

## 2. Flujo de usuario

```
Entrada → Login o Registro → Selección de avatar → Partida → Dashboard
```

### Detalle del flujo

1. **Entrada:** El usuario elige entre "Iniciar sesión" o "Crear cuenta".
2. **Login:** Si ya tiene cuenta, ingresa email y contraseña. Se guarda email y nombre en `localStorage`.
3. **Registro:** Si es nuevo, completa nombre, email y contraseña. Puede subir foto opcional. Se guarda en `localStorage`.
4. **Selección de avatar:** Elige uno de los 4 personajes pixel art o carga su propia foto. La imagen se guarda como Data URL en `localStorage`.
5. **Partida:** Se muestra una letra objetivo aleatoria. El usuario indica acierto o error mediante botones. Se acumulan puntos.
6. **Dashboard:** Al finalizar, se muestra el avatar, nombre y puntuación final.

---

## 3. Guía de estilo rápida

- **Colores:** fondo oscuro `#090914`, rosa `#FF2D95`, cian `#00F5FF`, violeta `#8B5CF6`
- **Tipografía:** monospace para HUD y puntuaciones
- **Estados:** acierto (verde/partículas verdes), error (rojo/partículas rojas), neutro (cian/blanco)

---

## 4. Personajes disponibles

- Niño (`Nino.png`)
- Niña (`Nina.png`)
- Adolescente 1 (`Chico.png`)
- Adolescente 2 (`Chica.png`)
- Avatar del usuario: imagen cargada por el usuario o personaje seleccionado

---

## 5. Almacenamiento local (`localStorage`)

| Clave | Contenido | Origen |
|-------|-----------|--------|
| `lsm_avatar` | Data URL de la imagen del avatar | `avatar-selection.html` |
| `lsm_nombre` | Nombre de usuario | `login.html` o `register.html` |
| `lsm_email` | Correo electrónico | `login.html` o `register.html` |
| `lsm_puntos` | Puntuación de la partida | `game.html` |

---

## 6. Historial de versiones

| Versión | Fecha | Cambios |
|---------|-------|---------|
| 1.0 | 14 dic 2026 | MVP inicial: flujo web completo (entrada, login/registro, avatar, partida, dashboard) sin detección de cámara en tiempo real. |
| 2.0 | (pendiente) | Integración de detección LSM con MediaPipe en tiempo real y niveles de juego. |

---

> **Nota:** Este documento refleja el flujo implementado en el repositorio `free-lsm-style`. La detección real de manos con cámara se ejecuta en el cliente de Python (`game-client/main.py`), no en la web. Cuando se integre la detección en la partida web, se incrementará la versión a 2.0.