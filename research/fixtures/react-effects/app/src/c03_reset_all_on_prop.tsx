import { useEffect, useState } from "react";
export function Profile({ userId }: { userId: string }) {
  const [comment, setComment] = useState("");
  const [draft, setDraft] = useState("");
  useEffect(() => { setComment(""); setDraft(""); }, [userId]);
  return <p>{userId}{comment}{draft}</p>;
}
