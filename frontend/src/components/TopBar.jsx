export default function TopBar({ user, onOpenMenu, onSignIn, onLogout }) {
  return (
    <header className="topbar">
      <button className="icon-button menu-button" onClick={onOpenMenu} aria-label="Open menu">☰</button>
      <div className="model-selector">
        <strong>LoeChat AI</strong>
        <span className="model-badge">Preview</span>
      </div>
      {user ? (
        <button className="account-control" onClick={onLogout} title="Sign out">
          <span className="profile-button">{user.name.charAt(0).toUpperCase()}</span>
          <span className="account-control-name">{user.name}</span>
        </button>
      ) : <button className="auth-open-button" onClick={onSignIn}>Sign in</button>}
    </header>
  );
}
