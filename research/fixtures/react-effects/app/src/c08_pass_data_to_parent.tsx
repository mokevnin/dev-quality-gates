import { useEffect, useState } from "react";
export function Child({ onChange }: { onChange: (v: string) => void }) {
  const [value, setValue] = useState("");
  useEffect(() => { onChange(value); }, [value, onChange]);
  return <input value={value} onChange={(e) => setValue(e.target.value)} />;
}
