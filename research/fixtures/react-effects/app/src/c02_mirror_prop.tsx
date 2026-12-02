import { useEffect, useState } from "react";
export function Mirror({ value }: { value: string }) {
  const [v, setV] = useState(value);
  useEffect(() => { setV(value); }, [value]);
  return <p>{v}</p>;
}
