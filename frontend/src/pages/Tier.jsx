import React, { useEffect, useState } from "react";
import { api } from "../api";

const TIERS = ["全速", "降频", "只读", "停写"];

export default function Tier() {
  const [data, setData] = useState(null);
  const [err, setErr] = useState("");
  const [msg, setMsg] = useState("");
  const load = () => api("/档位").then(setData).catch((e) => setErr(String(e.message || e)));
  useEffect(() => { load(); }, []);
  const setManual = async (t) => {
    setErr("");
    setMsg("");
    try {
      const d = await api("/档位/手动", { method: "POST", body: JSON.stringify({ tier: t, reason: "人工离停写" }) });
      setMsg(`已人工改档：${d.档名}（另一次明确改档，解除钉住）`);
      await load();
    } catch (e) {
      setErr(String(e.message || e));
    }
  };
  const tier = data?.档名 || "";
  const hold = data?.听法 === "钉住停写";
  return (
    <div>
      <h1>档位</h1>
      <p className="lead">
        停写阈贴档读。钉住停写下改温规不自动离停写；人工改档属另一次明确触发。
      </p>
      {err && <div className="err">{err}</div>}
      {msg && <div className="ok">{msg}</div>}
      <div className="grid">
        <div className="card">
          <h2>当前档位</h2>
          <div className="metric">{tier || "-"}</div>
          <div className="muted" style={{ marginTop: 8 }}>停写阈 {data?.停写阈 != null ? Number(data.停写阈).toFixed(1) : "-"}</div>
        </div>
        <div className="card">
          <h2>改规后听谁</h2>
          <div className={`tag ${hold ? "" : "on"}`}>{data?.听法 ?? "-"}</div>
          <div className="muted" style={{ marginTop: 8 }}>
            {hold ? "档位停在停写，直到探温下降 / 冷却急冷 / 人工离停写。" : "改规即按新阈重算档位。"}
          </div>
        </div>
      </div>
      <div className="row">
        {TIERS.map((t) => (
          <button key={t} className={t === tier ? "primary" : ""} onClick={() => setManual(t)}>{t}</button>
        ))}
        <button onClick={load}>刷新</button>
      </div>
      {tier === "停写" && (
        <div className="err">
          现档停写：许写按停写失败。若温规停写阈已调高而档名仍停写，只允许“钉住停写”听法。
        </div>
      )}
    </div>
  );
}
