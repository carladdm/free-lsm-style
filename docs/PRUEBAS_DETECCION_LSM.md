# Pruebas de detección de letras LSM — Free LSM Style

**Fecha:** 13 y 14 de diciembre de 2026  
**Repositorio:** `free-lsm-style`  
**Archivo de detección usado:** `game-client/reglas_lsm.py` (intacto, sin modificaciones)  
**Cliente de juego:** `game-client/main.py` (con MediaPipe Hands integrado)  

---

## 1. Qué se probó

Se ejecutó el cliente local con cámara web y MediaPipe Hands para detectar en tiempo real las letras del abecedario de Lengua de Señas Mexicana (LSM) implementadas en `reglas_lsm.py`. El objetivo era verificar qué letras se detectan de forma estable y cuáles requieren calibración de umbrales.

**Configuración usada:**
- Umbrales por defecto de `reglas_lsm.py` (sin tocar).
- `TIEMPO_FIJAR_SEG = 0.4` en `lsm_adapter.py`.
- Cámara web predeterminada (índice 0), resolución 1280×720.

---

## 2. Resultados de detección

### ✅ Letras que detectan bien (estables)

> A, B, C, D, F, G, H, I, L, O, S, T, U, V, W, Y

---

### ⚠️ Letras que detectan mal o no detectan

> E, J, K, M, N, Ñ, P, Q, R, X, Z

---

## 3. Observaciones y factores externos

- **Iluminación:** La detección es sensible a la luz ambiental. Se recomienda luz frontal uniforme.
- **Distancia a la cámara:** Las manos muy cerca o muy lejos pueden cambiar las distancias relativas entre landmarks y afectar la clasificación.
- **Manos completas:** Se requiere que la mano completa esté dentro del frame para obtener los 21 landmarks de MediaPipe.
- **Versión de MediaPipe:** Se usó `mediapipe==0.10.18` (la versión más reciente no expone `mp.solutions.hands`).

---

## 4. Próximos pasos sugeridos (sin tocar `reglas_lsm.py` todavía)

Si se desea mejorar la detección de las letras problemáticas, se puede:

1. Crear un archivo de configuración externa (por ejemplo `game-client/config_umbrales.py`) con los valores de `UMBRALES` ajustados.
2. Probar cambios incrementales en:
   - `dedo_recto_max` (para dedos extendidos)
   - `toque` (para letras con puntas juntas, como O o F)
   - `puntas_altas` (para diferenciar mano curva de puño)
   - `pulgar_lado_a` y `pulgar_t` (para letras A y T)
   - `separacion_v` (para diferenciar U y V)
3. Volver a ejecutar `main.py` y validar cada cambio.

> **Regla de arquitectura:** `game-client/reglas_lsm.py` se mantiene sin modificaciones directas. Cualquier ajuste de jugabilidad o umbrales se encapsula en archivos nuevos o adaptadores (como `lsm_adapter.py`), respetando la estructura del repositorio.

---

## 5. Conclusión

El módulo de detección base (`reglas_lsm.py`) funciona para un subconjunto de letras del abecedario LSM con los umbrales por defecto. Para un MVP completo se requiere calibración específica por entorno de iluminación y cámara, o bien ampliar el diccionario de umbrales con valores ajustados por el usuario.

---