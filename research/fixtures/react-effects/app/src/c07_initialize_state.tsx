import { useEffect, useState } from "react";
export function Init() {
  const [count, setCount] = useState(0);
  useEffect(() => { setCount(10); }, []);
  return <p>{count}</p>;
}
