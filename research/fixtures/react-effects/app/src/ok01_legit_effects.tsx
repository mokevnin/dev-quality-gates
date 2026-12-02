import { useEffect, useRef, useState } from "react";
export function Chat({ roomId }: { roomId: string }) {
  const ref = useRef<HTMLDivElement>(null);
  const [text, setText] = useState("");
  useEffect(() => {
    const ws = new WebSocket(`wss://x/${roomId}`);
    ws.onmessage = (e) => setText(String(e.data));
    return () => ws.close();
  }, [roomId]);
  useEffect(() => { ref.current?.scrollIntoView(); }, [text]);
  useEffect(() => {
    const controller = new AbortController();
    fetch(`/api/room/${roomId}`, { signal: controller.signal }).then((r) => r.text()).then(setText).catch(() => {});
    return () => controller.abort();
  }, [roomId]);
  return <div ref={ref}>{text}</div>;
}
