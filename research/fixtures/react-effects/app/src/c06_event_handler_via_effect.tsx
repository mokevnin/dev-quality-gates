import { useEffect, useState } from "react";
export function Form() {
  const [submitted, setSubmitted] = useState(false);
  useEffect(() => { if (submitted) { fetch("/api/save", { method: "POST" }); } }, [submitted]);
  return <button type="button" onClick={() => setSubmitted(true)}>Save</button>;
}
