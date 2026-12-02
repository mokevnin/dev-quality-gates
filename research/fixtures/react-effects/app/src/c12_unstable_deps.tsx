import { useEffect, useState } from "react";
export function Search({ q }: { q: string }) {
  const [n, setN] = useState(0);
  const opts = { q, limit: 10 };
  useEffect(() => { setN(opts.limit); }, [opts]);
  return <p>{n}</p>;
}
