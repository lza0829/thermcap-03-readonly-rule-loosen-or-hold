import React, { useEffect, useState } from "react";
import { api } from "../api";
import { readPaper } from "../paper";

export default function Trail() {
  const [data, setData] = useState(null);
  const [err, setErr] = useState("");
  const load = () => api("/烫迹").then(setData).catch((e) => setErr(String(e.message || e)));
  useEffect(() => { load(); }, []);
  const paper = readPaper();
  const events = data?.事件 || [];
  const hasRelax = events.some((e) => e.kind === "改规松档" || String(e.detail).includes("改规松档"));
  const hold = paper?.audience === "钉住停写";
  return (
    <div>
      <h1>烫迹</h1>
      <p className="lead">升档、降档、许写、加压、急冷事件流水。改规松档只跟所听一侧，禁止两套成功数字并存。</p>
      {err && <div className="err">{err}</div>}
      {paper?.beforeTier && (
        <div className="paper">
          <h2>改规旁证核对</h2>
          <div className="kv">
            <div className="cell"><div className="k">改前档名</div><div className="v" style={{ fontSize: 18 }}>{paper.beforeTier}</div></div>
            <div className="cell"><div className="k">改后档名</div><div className="v" style={{ fontSize: 18 }}>{paper.afterTier ?? "缺"}</div></div>
            <div className="cell"><div className="k">松档旁证</div><div className="v" style={{ fontSize: 18 }}>{hasRelax ? "有" : "无"}</div></div>
            <div className={`cell ${hold && hasRelax ? "alert" : ""}`}>
              <div className="k">与听法一致</div>
              <div className="v" style={{ fontSize: 18 }}>{hold ? (hasRelax ? "假账" : "一致") : hasRelax ? "一致" : "缺松档"}</div>
            </div>
          </div>
        </div>
      )}
      <div className="card">
        <table>
          <thead><tr><th>种类</th><th>详情</th><th>时间</th></tr></thead>
          <tbody>
            {events.map((r) => (
              <tr key={r.id} className={String(r.kind).includes("改规松档") ? "ok" : ""}><td>{r.kind}</td><td>{r.detail}</td><td>{r.at}</td></tr>
            ))}
          </tbody>
        </table>
      </div>
      <div className="row"><button onClick={load}>刷新</button></div>
    </div>
  );
}
