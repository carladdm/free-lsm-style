/*
 * Cliente de la API de Free LSM Style (docs/contrato-api.md).
 *
 * En AWS la web y la API se sirven desde el mismo dominio (CloudFront), así que las rutas
 * son relativas. En local la web corre en otro puerto (3000, 5500, 8080) y la API en 8000.
 */
(function () {
  const LOCAL = ['localhost', '127.0.0.1'].includes(location.hostname) && location.port !== '8000';
  const API = window.LSM_API_URL ?? (LOCAL ? 'http://localhost:8000' : '');

  const CLAVE_TOKEN = 'lsm_token';
  const CLAVE_USUARIO = 'lsm_usuario';
  const AVATAR_MAX_BYTES = 2 * 1024 * 1024;
  const TIPOS_AVATAR = ['image/png', 'image/jpeg', 'image/webp'];

  class ErrorApi extends Error {
    constructor(mensaje, estado) {
      super(mensaje);
      this.estado = estado;
    }
  }

  // ---- sesión ---------------------------------------------------------------
  function sesion() {
    const token = localStorage.getItem(CLAVE_TOKEN);
    const usuario = JSON.parse(localStorage.getItem(CLAVE_USUARIO) || 'null');
    return token && usuario ? { token, usuario } : null;
  }

  function guardarUsuario(usuario) {
    localStorage.setItem(CLAVE_USUARIO, JSON.stringify(usuario));
  }

  function cerrarSesion() {
    localStorage.removeItem(CLAVE_TOKEN);
    localStorage.removeItem(CLAVE_USUARIO);
  }

  /** Para páginas que necesitan login: si no hay sesión, va a login.html. */
  function exigirSesion() {
    const s = sesion();
    if (!s) location.replace('login.html');
    return s;
  }

  // ---- HTTP -----------------------------------------------------------------
  async function pedir(metodo, ruta, { cuerpo, auth = false, params } = {}) {
    const headers = {};
    if (cuerpo !== undefined) headers['Content-Type'] = 'application/json';
    if (auth) headers.Authorization = `Bearer ${localStorage.getItem(CLAVE_TOKEN)}`;
    const qs = params ? `?${new URLSearchParams(params)}` : '';

    let r;
    try {
      r = await fetch(`${API}${ruta}${qs}`, {
        method: metodo,
        headers,
        body: cuerpo !== undefined ? JSON.stringify(cuerpo) : undefined,
      });
    } catch {
      throw new ErrorApi('No hay conexión con el servidor', 0);
    }

    const datos = await r.json().catch(() => ({}));
    if (r.ok) return datos;
    if (r.status === 401 && auth) {
      // token vencido o inválido: volver a iniciar sesión
      cerrarSesion();
      location.replace('login.html');
    }
    throw new ErrorApi(datos.detail || `Error ${r.status}`, r.status);
  }

  // ---- endpoints --------------------------------------------------------------
  async function registrar(name, email, password) {
    return pedir('POST', '/auth/register', { cuerpo: { name, email, password } });
  }

  async function iniciarSesion(email, password) {
    const datos = await pedir('POST', '/auth/login', { cuerpo: { email, password } });
    localStorage.setItem(CLAVE_TOKEN, datos.token);
    guardarUsuario(datos.user);
    return datos.user;
  }

  /** Avatar en 4 pasos: presign → PUT a S3 → confirm → guardar avatar_url. */
  async function subirAvatar(archivo) {
    if (!TIPOS_AVATAR.includes(archivo.type)) {
      throw new ErrorApi('La imagen tiene que ser PNG, JPG o WEBP', 400);
    }
    if (archivo.size > AVATAR_MAX_BYTES) {
      throw new ErrorApi('La imagen supera el máximo de 2 MB', 400);
    }
    const pre = await pedir('POST', '/avatar/presign', {
      cuerpo: { content_type: archivo.type },
      auth: true,
    });
    // El Content-Type tiene que ser el mismo que se firmó en presign.
    const put = await fetch(pre.upload_url, {
      method: 'PUT',
      headers: { 'Content-Type': archivo.type },
      body: archivo,
    }).catch(() => null);
    if (!put || !put.ok) throw new ErrorApi('No se pudo subir la imagen', put ? put.status : 0);

    const { avatar_url } = await pedir('POST', '/avatar/confirm', { auth: true });
    const s = sesion();
    if (s) guardarUsuario({ ...s.usuario, avatar_url });
    return avatar_url;
  }

  const diccionario = () => pedir('GET', '/dictionary');
  const ranking = (limit = 10) => pedir('GET', '/leaderboard', { params: { limit } });
  const predecir = (mundo, puntos) =>
    pedir('POST', '/lsm/predict', { cuerpo: { mundo, puntos }, auth: true });
  const enviarPuntaje = (level, score, max_streak, duration_s) =>
    pedir('POST', '/scores', { cuerpo: { level, score, max_streak, duration_s }, auth: true });

  // ---- utilidades de UI --------------------------------------------------------
  /** Solo URLs http(s): avatar_url viene de la API, pero no se confía en nada. */
  function urlSegura(url) {
    return /^https?:\/\//.test(url || '') ? url : '';
  }

  function mostrarAvatar(img, url) {
    const segura = urlSegura(url);
    img.src = segura || 'assets/personajes/Chico.png';
  }

  window.LsmApi = {
    ErrorApi,
    sesion,
    cerrarSesion,
    exigirSesion,
    registrar,
    iniciarSesion,
    subirAvatar,
    diccionario,
    ranking,
    predecir,
    enviarPuntaje,
    mostrarAvatar,
  };
})();
