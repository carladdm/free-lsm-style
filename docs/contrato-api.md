# Contrato de API – IAM-Ready

Fuente de verdad para backend, juego y web. Cualquier cambio se avisa al equipo antes de mergear.

## Endpoints

| Método y ruta | Auth | Envía | Responde |
| --- | --- | --- | --- |
| `GET /health` | No | — | `200 {"status":"ok"}` |
| `POST /auth/register` | No | `{name, email, password}` | `201 {user_id}` |
| `POST /auth/login` | No | `{email, password}` | `200 {token, user:{user_id, name, avatar_url}}` |
| `POST /avatar/presign` | JWT | `{content_type}` | `200 {upload_url, avatar_url}` |
| `POST /avatar/confirm` | JWT | — | `200 {avatar_url}` |
| `GET /dictionary` | No | — | `200 [{id, nivel, tipo, pista}]` |
| `POST /scores` | JWT | `{level, score, max_streak, duration_s}` | `201 {score_id}` |
| `GET /leaderboard?limit=10` | No | — | `200 [{name, avatar_url, best_score}]` |
| `POST /lsm/predict` | JWT | `{mundo, puntos}` | `200 {letra, confianza}` |

## Reglas comunes

- JWT en el header `Authorization: Bearer <token>`.
- Errores: `{"detail": "mensaje"}` con 400, 401, 404 o 409 (email ya registrado).
- Avatar en 4 pasos: la web pide `/avatar/presign` (`content_type`: `image/png`, `image/jpeg` o
  `image/webp`), hace `PUT` del archivo a `upload_url` con ese mismo `Content-Type`, llama a
  `/avatar/confirm` y muestra el `avatar_url` que devuelve. Hasta confirmar, el usuario conserva su
  avatar anterior. `/avatar/confirm` responde 400 si no hubo presign, si el archivo no llegó a S3 o
  si pesa más de 2 MB (en ese caso lo borra).
- `POST /lsm/predict` reconoce la seña con el modelo entrenado del juego (`modelo_lsm.joblib`):
  - `mundo`: los 21 `hand_world_landmarks` de MediaPipe como `[x, y, z]`.
  - `puntos`: los 21 `hand_landmarks` en píxeles, `[x * ancho, y * alto]`, de la imagen **espejada**
    (como la ve el jugador, igual que el juego Pygame).
  - Responde la letra más probable y su `confianza` (0 a 1); `letra` es `null` si la confianza es
    menor a 0.6.
- El juego Pygame hace login propio (`/auth/login`) y usa ese JWT para `POST /scores`.
- CORS en la API para el origen de la web, y en el bucket de avatares para `PUT` y `GET`.

## Tablas DynamoDB (on-demand)

| Tabla | Clave | Campos |
| --- | --- | --- |
| Users | PK `email` | user_id, name, password_hash, avatar_url, pending_avatar_key, created_at |
| Scores | PK `user_id`, SK `created_at` | level, score, max_streak, duration_s, name |

`GET /leaderboard` lee Scores, toma el mejor puntaje por usuario y ordena en la API.
