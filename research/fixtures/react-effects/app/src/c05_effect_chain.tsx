import { useEffect, useState } from "react";
export function Game() {
  const [round, setRound] = useState(1);
  const [gold, setGold] = useState(0);
  const [over, setOver] = useState(false);
  useEffect(() => { if (gold > 3) setRound((r) => r + 1); }, [gold]);
  useEffect(() => { if (round > 5) setOver(true); }, [round]);
  return <button type="button" onClick={() => setGold(gold + 1)}>{over ? "over" : round}</button>;
}
