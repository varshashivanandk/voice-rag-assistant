import { useState } from "react";
import { setToken } from "../api";

export default function TokenPrompt({ onSubmit, message = "This area needs the admin token." }) {
  const [value, setValue] = useState("");

  function submit(e) {
    e.preventDefault();
    if (!value.trim()) return;
    setToken(value.trim());
    onSubmit();
  }

  return (
    <form className="token-prompt" onSubmit={submit}>
      <p>{message}</p>
      <div>
        <input type="password" aria-label="Admin token" placeholder="Admin token" value={value}
               onChange={(e) => setValue(e.target.value)} autoComplete="off" />
        <button className="button" type="submit" disabled={!value.trim()}>Unlock</button>
      </div>
    </form>
  );
}
