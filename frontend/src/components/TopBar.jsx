export default function TopBar({ user, onOpenMenu, onSignIn, onLogout, pageTitle = "LoeChat AI", stagingMode = false }) {
  return (
    <header className="topbar">
      <button className="icon-button menu-button" onClick={onOpenMenu} aria-label="Open menu">☰</button>
      <div className="topbar-heading">
        <div className="model-selector">
          <strong>{pageTitle}</strong>
          <span className="model-badge">{stagingMode ? "Staging" : pageTitle === "LoeChat AI" ? "Preview" : "Research"}</span>
        </div>
      </div>
      {user ? (
        <button className="account-control" onClick={onLogout} title="Sign out">
          <span className="profile-button">{user.name.charAt(0).toUpperCase()}</span>
          <span className="account-control-name">{user.name}</span>
        </button>
      ) : stagingMode ? <span className="staging-session-label">Test session</span> : <button className="auth-open-button" onClick={onSignIn}>Sign in</button>}
    </header>
  );
}
