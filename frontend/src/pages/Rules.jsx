import React, { useEffect, useState } from "react";
import { api } from "../api";
import { CELLS, missingCells, readPaper, resetPaper, writePaper } from "../paper";

const AUDIENCES = ["立刻听新规", "钉住停写"];

export default function Rules() {
  const [rules, setRules] = useState(null);
  const [readout, setReadout] = useState(null);
  const [paper, setPaper] = useState(readPaper());
  const [err, setErr] = useState("");
  const [msg, setMsg] = useState("");
  const [audience, setAudience] = useState("立刻听新规");
  const [failInject, setFailInject] = useState(false);

  const load = async () => {
    setErr("");
    try {
      const [r, ro] = await Promise.all([api("/温规"), api("/温规/读数")]);
      setRules(r.温规);
      setReadout(ro);
      setAudience(ro.听法);
    } catch (e) {
      setErr(String(e.message || e));
    }
  };
  useEffect(() => { load(); }, []);

  const save = async () => {
    setErr("");
    setMsg("");
    try {
      const body = {
        up_celsius: Number(rules.up_celsius),
        down_celsius: Number(rules.down_celsius),
        cool_seconds: Number(rules.cool_seconds),
        write_cost: Number(rules.write_cost),
        frozen: rules.frozen,
        stop_celsius: Number(rules.stop_celsius),
        audience,
        simulate_fail_after_numbers: failInject,
      };
      const d = await api("/温规", { method: "POST", body: JSON.stringify(body) });
      setRules(d.温规);
      const next = writePaper({
        beforeStop: d.改前停写阈,
        afterStop: d.改后停写阈,
        beforeTier: d.改前档名,
        afterTier: d.改后档名,
        audience: d.听法,
        admitBefore: paper?.admitBefore,
        admitAfter: null,
      });
      setPaper(next);
      setMsg(`改规完成：${d.听法}${d.松档 ? `，档位 ${d.改前档名} → ${d.改后档名}` : "，档位保持"}`);
      await load();
    } catch (e) {
      // 半截失败：纸面不写，读数回改前；同回。
      setErr(String(e.message || e));
      await load();
    }
  };

  if (!rules) return <div><h1>温规</h1>{err && <div className="err">{err}</div>}</div>;

  const missing = missingCells(paper);
  const paperReady = missing.length === 0;
  const listenNow = (readout?.听法 || audience) === "立刻听新规";

  return (
    <div>
      <h1>温规</h1>
      <p className="lead">
        停写阈单独成格：调高停写阈只动停写，不冒充升档阈。改规后档位只听一种：立刻按新规或钉住停写。
      </p>
      {err && <div className="err">{err}</div>}
      {msg && <div className="ok">{msg}</div>}

      <div className="paper">
        <h2>停写改规联调 · 四格并排</h2>
        <div className="cells">
          {CELLS.map(([label, key]) => (
            <div className={`cell ${paper?.[key] == null ? "alert" : ""}`} key={key}>
              <div className="k">{label}</div>
              <div className="v">{paper?.[key] ?? "缺"}</div>
            </div>
          ))}
        </div>
        <div className="row" style={{ marginBottom: 0 }}>
          <span className={`tag ${paper?.audience === "钉住停写" ? "" : "on"}`}>听法：{readout?.听法 || "未定"}</span>
          <span className="tag">只支持立刻松 / 钉住 之一</span>
          {missing.length > 0 && <span className="tag bad">缺读数：{missing.join("、")}（对拍先红）</span>}
          <button onClick={() => { setPaper(resetPaper()); setMsg(""); }}>清纸面</button>
        </div>
      </div>

      <div className="grid">
        {[
          ["up_celsius", "升档阈℃"],
          ["down_celsius", "降档阈℃"],
          ["stop_celsius", "停写阈℃"],
          ["cool_seconds", "冷却秒"],
          ["write_cost", "写扣点"],
        ].map(([k, label]) => (
          <div className="card" key={k}>
            <h2>{label}</h2>
            <input value={rules[k] ?? ""} onChange={(e) => setRules({ ...rules, [k]: e.target.value })} />
          </div>
        ))}
        <div className="card">
          <h2>冻结</h2>
          <select value={rules.frozen} onChange={(e) => setRules({ ...rules, frozen: e.target.value })}>
            <option value="否">否</option>
            <option value="是">是</option>
          </select>
        </div>
        <div className="card">
          <h2>改规后档位听谁</h2>
          <select value={audience} onChange={(e) => setAudience(e.target.value)}>
            {AUDIENCES.map((a) => <option key={a} value={a}>{a}</option>)}
          </select>
          <div className="muted" style={{ marginTop: 8 }}>
            {listenNow ? "改规即按新阈重算，档位离开停写。" : "数字可变，档位保持停写直到另一次明确改档。"}
          </div>
        </div>
      </div>

      <div className="row">
        <button className="primary" onClick={save}>保存温规</button>
        <button onClick={load}>刷新</button>
        <label className="muted">
          <input type="checkbox" checked={failInject} onChange={(e) => setFailInject(e.target.checked)} /> 半截失败夹具
        </label>
      </div>

      {readout && (
        <div className="paper">
          <h2>温规数字贴档位旁读</h2>
          <div className="kv">
            <div className="cell"><div className="k">档名</div><div className="v">{readout.档名}</div></div>
            <div className="cell"><div className="k">停写阈</div><div className="v">{readout.停写阈?.toFixed?.(1)}</div></div>
            <div className="cell"><div className="k">升档阈</div><div className="v">{readout.温规?.升档}</div></div>
            <div className="cell"><div className="k">副芯档名</div><div className="v">{readout.副芯档名}</div></div>
            <div className="cell"><div className="k">副芯旁读温差</div><div className="v">{readout.副芯温差}</div></div>
            <div className="cell"><div className="k">只读阈与升档阈差</div><div className="v">{readout.旁证?.只读阈与升档阈差}</div></div>
          </div>
          <div className="muted" style={{ marginTop: 8 }}>
            改前改后停写阈与档名同屏；听法只跟所听一侧，副芯温差单列旁证，不并进听法格。
          </div>
        </div>
      )}

      <div className="paper">
        <h2>烫迹松档核对（随后页看）</h2>
        <ul className="flow">
          <li className={paperReady ? "" : "on"}>改前停写阈 → 改后停写阈</li>
          <li>改前档名 → 改后档名（立刻听新规时须离开停写）</li>
          <li>许写回执按新档；钉住停写时仍报停写档失败</li>
        </ul>
        {paperReady ? <span className="tag on">纸面四格已齐，可对拍</span> : <span className="tag bad">缺格未齐</span>}
      </div>
    </div>
  );
}
