export default function TopBar({ user, onOpenMenu, onSignIn, onLogout, pageTitle = "LoeChat AI" }) {
  return (
    <header className="topbar">
      <button className="icon-button menu-button" onClick={onOpenMenu} aria-label="Open menu">☰</button>
      <div className="model-selector">
        <strong>{pageTitle}</strong>
        <span className="model-badge">{pageTitle === "LoeChat AI" ? "Preview" : "Research"}</span>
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
