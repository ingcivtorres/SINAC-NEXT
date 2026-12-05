import React, {useState} from 'react';
import civLogo from '../assets/logociv.png';
import campusImage from '../assets/54088665669_251d9c0f8a_z.jpg';
import {errorDesdeRespuesta, interpretarError} from '../api';
import {normalizedRole} from '../roles';
import {useLanguage} from '../translations';

function enlaceRestablecer() {
  if (window.location.pathname.replace(/\/+$/, '') !== '/restablecer') return null;
  const params = new URLSearchParams(window.location.search);
  return params.get('uid') && params.get('token') ? {uid: params.get('uid'), token: params.get('token')} : null;
}

function RecuperacionContrasena({enlace, onVolver}) {
  const [identificador, setIdentificador] = useState('');
  const [password, setPassword] = useState('');
  const [confirmacion, setConfirmacion] = useState('');
  const [enviando, setEnviando] = useState(false);
  const [mensaje, setMensaje] = useState('');
  const [error, setError] = useState('');
  const [terminado, setTerminado] = useState(false);

  async function enviar(e) {
    e.preventDefault();
    setError('');
    if (enlace && password !== confirmacion) { setError('Las contraseñas no coinciden.'); return; }
    if (!enlace && !identificador.trim()) { setError('Escribe tu usuario o correo electrónico.'); return; }
    setEnviando(true);
    try {
      const res = await fetch(enlace ? '/api/auth/restablecer/' : '/api/auth/recuperar/', {
        method: 'POST',
        headers: {'Content-Type': 'application/json'},
        body: JSON.stringify(enlace ? {...enlace, password} : {usuario: identificador.trim()}),
      });
      if (!res.ok) {
        const info = await errorDesdeRespuesta(res);
        setError(info.mensaje || 'No fue posible completar la solicitud.');
      } else {
        const data = await res.json().catch(() => ({}));
        setMensaje(data.detail || data.mensaje || 'Listo.');
        setTerminado(true);
        if (enlace) window.history.replaceState(null, '', '/');
      }
    } catch {
      setError(interpretarError().mensaje);
    }
    setEnviando(false);
  }

  return (
    <form className="login-form" onSubmit={enviar} noValidate>
      <div className="login-header">
        <h2>{enlace ? 'Nueva contraseña' : 'Recuperar contraseña'}</h2>
        {!terminado && (
          <p>{enlace
            ? 'Escribe tu nueva contraseña. Al guardarla se cerrarán las sesiones abiertas en otros dispositivos.'
            : 'Te enviaremos un enlace de un solo uso al correo registrado en tu cuenta.'}</p>
        )}
      </div>
      {!terminado && (enlace ? (
        <>
          <label>
            Nueva contraseña
            <input type="password" autoComplete="new-password" value={password} onChange={(e) => setPassword(e.target.value)} />
          </label>
          <label>
            Confirmar contraseña
            <input type="password" autoComplete="new-password" value={confirmacion} onChange={(e) => setConfirmacion(e.target.value)} />
          </label>
        </>
      ) : (
        <label>
          Usuario o correo electrónico
          <input type="text" autoComplete="username" value={identificador} onChange={(e) => setIdentificador(e.target.value)} />
        </label>
      ))}
      {mensaje ? <div className="login-role-readonly" role="status"><span>{mensaje}</span></div> : null}
      {error ? <div className="login-error" role="alert">{error}</div> : null}
      {!terminado && (
        <button type="submit" className="login-submit" disabled={enviando}>
          {enviando ? 'Enviando...' : enlace ? 'Guardar contraseña' : 'Enviar enlace'}
        </button>
      )}
      <button type="button" className="login-back login-back-inline" onClick={onVolver}>
        Volver al inicio de sesión
      </button>
    </form>
  );
}

export default function LoginView({onBackHome, onLoginSuccess}){
  const {t} = useLanguage();
  const [enlace, setEnlace] = useState(enlaceRestablecer);
  const [recuperando, setRecuperando] = useState(Boolean(enlace));
  const [role, setRole] = useState('aspirante');
  const [usuario, setUsuario] = useState('');
  const [password, setPassword] = useState('');
  const [remember, setRemember] = useState(true);
  const [showPassword, setShowPassword] = useState(false);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState('');

  const getRoleLabel = (roleId) => {
    const key = `role.${roleId}`;
    return t(key);
  };
  const detectedRoleLabel = getRoleLabel(role);

  function validate(){
    if (!usuario.trim() || !password.trim()) {
      setError(t('login.errorValidation'));
      return false;
    }
    setError('');
    return true;
  }

  async function handleSubmit(e){
    e.preventDefault();
    if (!validate()) return;
    setLoading(true);

    const normalizedUsuario = usuario.trim();

    try {
      const res = await fetch('/api/auth/login/', {
        method: 'POST',
        headers: {'Content-Type': 'application/json'},
        body: JSON.stringify({usuario: normalizedUsuario, password}),
      });
      if (!res.ok) {
        const info = await errorDesdeRespuesta(res);
        setError(
          info.categoria === 'LIMITE'
            ? t('login.errorThrottled')
            : info.mensaje || t('login.errorCredentials'),
        );
        setLoading(false);
        return;
      }
      const data = await res.json().catch(() => ({}));

      const authenticatedRole = normalizedRole(data.role ?? data.rol ?? role);
      setRole(authenticatedRole);

      const storage = remember ? localStorage : sessionStorage;
      (remember ? sessionStorage : localStorage).removeItem('sinac_access');
      (remember ? sessionStorage : localStorage).removeItem('sinac_refresh');
      (remember ? sessionStorage : localStorage).removeItem('sinac_role');
      storage.setItem('sinac_access', data.access);
      storage.setItem('sinac_refresh', data.refresh);
      storage.setItem('sinac_role', authenticatedRole);

      if (typeof onLoginSuccess === 'function') {
        onLoginSuccess({role: authenticatedRole, access: data.access, refresh: data.refresh});
      }
    } catch {
      setError(interpretarError().mensaje || t('login.errorConnection'));
    }
    setLoading(false);
  }

  return (
    <section id="login" className="login-section single-panel-login">
      <div className="login-layout-modern">
        <div className="login-visual" aria-label="Campus Cinvestav Zacatenco">
          <img src={campusImage} alt="Campus Cinvestav Zacatenco" />
          <div className="login-visual-caption"><span>CINVESTAV</span><strong>Unidad Zacatenco</strong><small>Investigación · Ciencia · Tecnología</small></div>
        </div>
      <div className="login-card modern-login-card single-panel-card">
        <div className="login-branding">
          <div className="login-logo-wrap">
            <img src={civLogo} alt="CINVESTAV" className="login-civ-logo" />
          </div>
          <div className="login-badge">{t('login.institutionalAccess')}</div>
        </div>

        <div className="login-brand-copy">
          <h1>{t('login.systemName')}</h1>
          <p>{t('login.description')}</p>
        </div>

        {recuperando ? (
          <RecuperacionContrasena enlace={enlace} onVolver={() => { setEnlace(null); setRecuperando(false); }} />
        ) : (<>
        <div className="login-header">
          <p className="login-kicker">{t('login.welcome')}</p>
          <h2>{t('login.signIn')}</h2>
        </div>

        <form className="login-form" onSubmit={handleSubmit} noValidate>
          <label>
            {t('login.userOrEmail')}
            <input
              type="text"
              autoComplete="username"
              placeholder={t('login.userPlaceholder')}
              value={usuario}
              onChange={(e) => setUsuario(e.target.value)}
              aria-invalid={error && !usuario.trim() ? true : undefined}
              aria-describedby={error ? 'login-error' : undefined}
            />
          </label>

          <label>
            {t('login.password')}
            <div className="password-row">
              <input
                type={showPassword ? 'text' : 'password'}
                autoComplete="current-password"
                placeholder={t('login.passwordPlaceholder')}
                value={password}
                onChange={(e) => setPassword(e.target.value)}
                aria-invalid={error && !password.trim() ? true : undefined}
                aria-describedby={error ? 'login-error' : undefined}
              />
              <button
                type="button"
                className="toggle-password"
                onClick={() => setShowPassword(v => !v)}
                aria-pressed={showPassword}
                aria-label={`${showPassword ? 'Ocultar' : 'Mostrar'} ${t('login.password').toLowerCase()}`}
              >
                {showPassword ? 'Ocultar' : 'Mostrar'}
              </button>
            </div>
          </label>

          <div className="login-role-readonly">
            <span>Perfil detectado</span>
            <strong>{detectedRoleLabel}</strong>
          </div>

          <div className="login-row">
            <label className="remember-check">
              <input
                type="checkbox"
                checked={remember}
                onChange={(e) => setRemember(e.target.checked)}
              />
              {t('login.rememberMe')}
            </label>
            <button type="button" className="link-btn" onClick={() => { setError(''); setRecuperando(true); }}>{t('login.forgotPassword')}</button>
          </div>

          {error ? <div className="login-error" id="login-error" role="alert">{error}</div> : null}

          <button type="submit" className="login-submit" disabled={loading}>
            {loading ? t('login.signIn') + '...' : t('login.signInButton')}
          </button>

          <button type="button" className="login-back login-back-inline" onClick={onBackHome}>
            {t('navbar.home')}
          </button>
        </form>
        </>)}
      </div>
      </div>
    </section>
  );
}
