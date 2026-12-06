import { useEffect, useState } from "react";

interface S { mode: "solo" | "host" | "client"; key: string; host_url: string; lan_url: string; config_path: string }

export default function Settings() {
  const [s, setS] = useState<S | null>(null);
  const [msg, setMsg] = useState("");
  useEffect(() => { fetch("/api/settings").then((r) => r.json()).then(setS); }, []);
  if (!s) return null;

  const save = async () => {
    const r = await fetch("/api/settings", {
      method: "PUT", headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ mode: s.mode, key: s.key, host_url: s.host_url }),
    });
    if (r.ok) { setS(await r.json()); setMsg("Saved"); } else setMsg(`Save failed: ${(await r.json()).detail}`);
    setTimeout(() => setMsg(""), 3000);
  };
  const set = (p: Partial<S>) => setS({ ...s, ...p });

  return (
    <section className="settings">
      <h2>Playing with a partner</h2>
      {(["solo", "host", "client"] as const).map((m) => (
        <label key={m} className="radio">
          <input type="radio" checked={s.mode === m} onChange={() => set({ mode: m })} />
          {m === "solo" && "Just me: read the world on this PC"}
          {m === "host" && "Host: the world is on this PC, share its chests"}
          {m === "client" && "Partner: get the chests from the host's PC"}
        </label>
      ))}
      {s.mode === "host" && (
        <div className="box">
          <div className="muted small">Give your partner these two values:</div>
          <div className="kv"><span>Address</span><code>{s.lan_url}</code></div>
          <div className="kv"><span>Share key</span>
            <input value={s.key} placeholder="created when you save" onChange={(e) => set({ key: e.target.value })} /></div>
        </div>
      )}
      {s.mode === "client" && (
        <div className="box">
          <div className="kv"><span>Host address</span>
            <input value={s.host_url} placeholder="http://192.168.1.20:47120" onChange={(e) => set({ host_url: e.target.value })} /></div>
          <div className="kv"><span>Share key</span>
            <input value={s.key} onChange={(e) => set({ key: e.target.value })} /></div>
          <div className="muted small">Your carried items still come from your own character save on this PC.</div>
        </div>
      )}
      <div className="actions"><button className="primary" onClick={save}>Save</button> <span className="muted">{msg}</span></div>
      <h2>Watch list</h2>
      <div className="muted small">Edit <code>{s.config_path}</code>. Changes show up a second or two after you save the file.</div>
    </section>
  );
}
