
import React from "react";
import ReactDOM from "react-dom/client";
import App from "./App.jsx";
import "./styles/global.css";
import "./styles/ui-polish.css";
import "./styles/mobile.css";
import "./styles/staging.css";

try {
  window.localStorage.removeItem("loechat-openstax-review-v1:shared-device");
} catch {
  // Local storage may be disabled; the review UI has been removed regardless.
}

ReactDOM.createRoot(document.getElementById("root")).render(
  <React.StrictMode>
    <App />
  </React.StrictMode>
);
