export default function AuthModal({
  mode,
  form,
  loading,
  error,
  onClose,
  onSubmit,
  onFormChange,
  onSwitchMode
}) {
  const isRegister = mode === "register";

  return (
    <div
      className="auth-modal-backdrop"
      role="presentation"
      onMouseDown={event => {
        if (event.target === event.currentTarget) onClose();
      }}
    >
      <section
        className="auth-modal"
        role="dialog"
        aria-modal="true"
        aria-labelledby="auth-title"
      >
        <button className="auth-close" onClick={onClose} aria-label="Close">×</button>
        <div className="auth-logo">L</div>
        <h2 id="auth-title">{isRegister ? "Create your account" : "Welcome back"}</h2>
        <p className="auth-subtitle">
          {isRegister
            ? "Create your LoeChat account to get started."
            : "Sign in to continue to LoeChat AI."}
        </p>

        <form className="auth-form" onSubmit={onSubmit}>
          {isRegister && (
            <label>
              Full name
              <input
                name="name"
                type="text"
                autoComplete="name"
                value={form.name}
                onChange={onFormChange}
                minLength={2}
                maxLength={120}
                required
              />
            </label>
          )}

          <label>
            Email address
            <input
              name="email"
              type="email"
              autoComplete="email"
              value={form.email}
              onChange={onFormChange}
              maxLength={320}
              required
            />
          </label>

          <label>
            Password
            <input
              name="password"
              type="password"
              autoComplete={isRegister ? "new-password" : "current-password"}
              value={form.password}
              onChange={onFormChange}
              minLength={isRegister ? 10 : undefined}
              maxLength={128}
              required
            />
            {isRegister && <small>Use at least 10 characters.</small>}
          </label>

          {error && <div className="auth-form-error" role="alert">{error}</div>}

          <button className="auth-submit" type="submit" disabled={loading}>
            {loading ? "Please wait..." : isRegister ? "Create account" : "Sign in"}
          </button>
        </form>

        <p className="auth-switch">
          {isRegister ? "Already have an account?" : "New to LoeChat?"}
          <button onClick={onSwitchMode}>
            {isRegister ? "Sign in" : "Create an account"}
          </button>
        </p>
      </section>
    </div>
  );
}
