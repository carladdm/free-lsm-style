# Contrato de API – IAM-Ready

Fuente de verdad para backend, juego y web. Cualquier cambio se avisa al equipo antes de mergear.

## Endpoints

| Método y ruta | Auth | Envía | Responde |
| --- | --- | --- | --- |
| `GET /health` | No | — | `200 {"status":"ok"}` |
| `POST /auth/register` | No | `{name, email, password}` | `201 {user_id}` |
| `POST /auth/login` | No | `{email, password}` | `200 {token, user:{user_id, name, avatar_url}}` |
| `POST /avatar/presign` | JWT | `{content_type}` | `200 {upload_url, avatar_url}` |
| `GET /dictionary` | No | — | `200 [{id, nivel, tipo, pista}]` |
| `POST /scores` | JWT | `{level, score, max_streak, duration_s}` | `201 {score_id}` |
| `GET /leaderboard?limit=10` | No | — | `200 [{name, avatar_url, best_score}]` |

## Reglas comunes

- JWT en el header `Authorization: Bearer <token>`.
- Errores: `{"detail": "mensaje"}` con 400, 401, 404 o 409 (email ya registrado).
- Avatar en 3 pasos: la web pide `/avatar/presign`, hace `PUT` del archivo a `upload_url` y muestra `avatar_url`.
- El juego Pygame hace login propio (`/auth/login`) y usa ese JWT para `POST /scores`.
- CORS en la API para el origen de la web, y en el bucket de avatares para `PUT` y `GET`.

## Tablas DynamoDB (on-demand)

| Tabla | Clave | Campos |
| --- | --- | --- |
| Users | PK `email` | user_id, name, password_hash, avatar_url, created_at |
| Scores | PK `user_id`, SK `created_at` | level, score, max_streak, duration_s, name |

`GET /leaderboard` lee Scores, toma el mejor puntaje por usuario y ordena en la API.
