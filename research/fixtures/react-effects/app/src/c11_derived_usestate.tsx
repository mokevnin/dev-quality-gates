import { useState } from "react";
export function Price({ cents }: { cents: number }) {
  const [label] = useState((cents / 100).toFixed(2));
  return <p>{label}</p>;
}
