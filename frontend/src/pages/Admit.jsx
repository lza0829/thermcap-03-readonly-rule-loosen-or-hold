import React, { useEffect, useState } from "react";
import { api } from "../api";
import { readPaper, writePaper } from "../paper";

export default function Admit() {
  const [data, setData] = useState(null);
  const [payload, setPayload] = useState("烫写甲");
  const [last, setLast] = useState(null);
  const [err, setErr] = useState("");
  const [paper, setPaper] = useState(readPaper());
  const load = () => api("/许写").then(setData).catch((e) => setErr(String(e.message || e)));
  useEffect(() => { load(); }, []);
  const submit = async () => {
    setErr("");
    try {
      const r = await api("/许写", { method: "POST", body: JSON.stringify({ payload }) });
      setLast(r);
      // 许写旁证：改前文案与改后回执分开记，两文案须能支所听松或钉。
      const next =
        paper?.afterStop != null
          ? writePaper({ admitAfter: `${r.结果}｜档${r.档位}` })
          : writePaper({ admitBefore: `${r.结果}｜档${r.档位}` });
      setPaper(next);
      await load();
    } catch (e) {
      setErr(String(e.message || e));
    }
  };
  const listenNow = paper?.audience === "立刻听新规";
  const looseOk = listenNow
    ? last && last.档位 !== "停写" && last.结果 !== "失败:停写档"
    : last && last.档位 === "停写" && last.结果.startsWith("失败");

  return (
    <div>
      <h1>许写</h1>
      <p className="lead">按当前档位与预算申请业务写。回执和落点要能对上；改规后回执口径跟随所听一侧。</p>
      {err && <div className="err">{err}</div>}
      <div className="row">
        <input value={payload} onChange={(e) => setPayload(e.target.value)} />
        <button className="primary" onClick={submit}>申请许写</button>
        <button onClick={load}>刷新</button>
      </div>
      {last && (
        <div className="card">
          <h2>最近回执</h2>
          <div className={String(last.结果).startsWith("成功") ? "ok" : "bad"}>{last.结果}</div>
          <div className="muted">档位 {last.档位} · 预算余 {last.预算余}</div>
          {paper?.afterStop != null && (
            <div className={looseOk ? "ok" : "bad"} style={{ marginTop: 8 }}>
              {listenNow
                ? "立刻听新规：回执须按新档（不得仍报停写）"
                : "钉住停写：回执须仍报停写档失败（不得假装已松档）"}
            </div>
          )}
        </div>
      )}
      {(paper?.beforeTier || paper?.afterTier) && (
        <div className="paper">
          <h2>改规前后许写旁证</h2>
          <div className="kv">
            <div className="cell"><div className="k">改前许写文案</div><div className="v" style={{ fontSize: 14 }}>{paper?.admitBefore ?? "缺"}</div></div>
            <div className="cell"><div className="k">改后许写回执</div><div className="v" style={{ fontSize: 14 }}>{paper?.admitAfter ?? "缺"}</div></div>
            <div className="cell"><div className="k">所听档</div><div className="v" style={{ fontSize: 14 }}>{paper?.afterTier ?? "缺"}</div></div>
          </div>
        </div>
      )}
      <div className="card" style={{ marginTop: 12 }}>
        <h2>落点</h2>
        <table>
          <thead><tr><th>键</th><th>值</th></tr></thead>
          <tbody>
            {(data?.落点 || []).map((r) => <tr key={r.key}><td>{r.key}</td><td>{r.value}</td></tr>)}
          </tbody>
        </table>
      </div>
      <div className="card" style={{ marginTop: 12 }}>
        <h2>回执列表</h2>
        <table>
          <thead><tr><th>结果</th><th>载荷</th><th>所见档</th><th>预算后</th><th>时间</th></tr></thead>
          <tbody>
            {(data?.回执 || []).map((r) => (
              <tr key={r.id}><td>{r.结果 ?? r.result}</td><td>{r.payload}</td><td>{r.tier_seen}</td><td>{r.budget_after}</td><td>{r.at}</td></tr>
            ))}
          </tbody>
        </table>
      </div>
    </div>
  );
}
