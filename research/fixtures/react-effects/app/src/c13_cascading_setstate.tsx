import { useEffect, useState } from "react";
export function Loader({ id }: { id: string }) {
  const [a, setA] = useState(0); const [b, setB] = useState(0); const [c, setC] = useState(0);
  useEffect(() => { setA(1); setB(2); setC(3); }, [id]);
  return <p>{a}{b}{c}</p>;
}
