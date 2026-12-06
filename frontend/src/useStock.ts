import { useEffect, useRef, useState } from "react";
import type { Snapshot } from "./types";

// Live updates the EDCA way: AJAX long-poll that returns as soon as the version changes.
export function useStock() {
  const [snap, setSnap] = useState<Snapshot | null>(null);
  const [online, setOnline] = useState(true);
  const version = useRef(0);

  useEffect(() => {
    let alive = true;
    (async () => {
      try {
        const s: Snapshot = await (await fetch("/api/stock")).json();
        version.current = s.version ?? 0;
        if (alive) setSnap(s);
      } catch { /* long-poll loop below retries */ }
      while (alive) {
        try {
          const r = await fetch(`/api/changes/longpoll?since=${version.current}&timeout=25`);
          const body = await r.json();
          setOnline(true);
          if (body.changed) { version.current = body.version; if (alive) setSnap(body); }
        } catch {
          setOnline(false);
          await new Promise((res) => setTimeout(res, 2000));
        }
      }
    })();
    return () => { alive = false; };
  }, []);

  return { snap, online };
}
