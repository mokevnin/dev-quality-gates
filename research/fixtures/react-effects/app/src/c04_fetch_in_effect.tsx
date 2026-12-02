import { useEffect, useState } from "react";
export function Users() {
  const [users, setUsers] = useState<string[]>([]);
  useEffect(() => { fetch("/api/users").then((r) => r.json()).then(setUsers); }, []);
  return <ul>{users.map((u) => <li key={u}>{u}</li>)}</ul>;
}
