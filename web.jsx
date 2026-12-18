import React, { useEffect, useRef, useState } from "react";
import { createRoot } from "react-dom/client";
import {
  Sailboat,
  MessagesSquare,
  BookOpen,
  ChartNoAxesCombined,
  Plus,
  ArrowUp,
  ArrowUpRight,
  TrendingUp,
  Truck,
  RotateCcw,
  FileText,
  Globe2,
  ChevronRight,
  Search,
  PanelLeft,
  Clock3,
  Settings2,
  X,
  Eye,
  EyeOff,
  RefreshCw,
} from "lucide-react";
import "./web.css";

const pages = [
  ["智能问答", MessagesSquare],
  ["订单分析", ChartNoAxesCombined],
  ["规则知识库", BookOpen],
];
const examples = [
  [RotateCcw, "退款与售后", "2026 年 11 月退款多少，多久到账？"],
  [TrendingUp, "经营分析", "2026 年 10 月各站点成交额及环比如何？"],
  [Truck, "跨境物流", "包裹物流一直不更新，该怎么处理？"],
  [FileText, "关税政策", "预缴关税后又被收税怎么办？"],
];
const months = Array.from(
  { length: 12 },
  (_, i) => `2026-${String(12 - i).padStart(2, "0")}`,
);
const money = (value) => "¥" + value.toLocaleString("zh-CN");
async function api(path, options) {
  const response = await fetch("/api/" + path, options);
  if (!response.ok) {
    const failure = await response.json().catch(() => ({}));
    throw Error(
      typeof failure.detail === "string"
        ? failure.detail
        : "服务暂时不可用，请稍后重试。",
    );
  }
  return response.json();
}

function Metrics({ s }) {
  if (!s?.count) return <p>该范围没有订单记录</p>;
  const sorted = [...s.sites].sort((a, b) => b.gross - a.gross);
  return (
    <>
      <div className="metrics">
        {[
          ["成交总额", money(s.gross)],
          ["订单数", s.count + " 笔"],
          ["退款金额", money(s.amount)],
          ["退款率", s.rate + "%"],
        ].map(([k, v]) => (
          <div key={k}>
            <small>{k}</small>
            <strong>{v}</strong>
          </div>
        ))}
      </div>
      <div className="chart">
        <h3>站点成交额</h3>
        {sorted.map((r, i) => (
          <div className="bar" key={r.site}>
            <span>{r.site}站</span>
            <div>
              <i
                style={{
                  width: `${(100 * r.gross) / sorted[0].gross}%`,
                  background: ["#14796e", "#4d9e91", "#83bcb0", "#b0d5cb"][i],
                }}
              />
            </div>
            <b>{money(r.gross)}</b>
          </div>
        ))}
      </div>
    </>
  );
}

function ModelSettings({ config, onChange, onClose }) {
  const dialog = useRef(null);
  const [key, setKey] = useState("");
  const [visible, setVisible] = useState(false);
  const [models, setModels] = useState(config.model ? [config.model] : []);
  const [model, setModel] = useState(config.model);
  const [custom, setCustom] = useState(!config.model);
  const [pending, setPending] = useState("");
  const [notice, setNotice] = useState("");
  useEffect(() => {
    dialog.current.showModal();
  }, []);
  async function perform(action) {
    setNotice("");
    const secret = key.trim(),
      id = model.trim();
    if (action !== "clear") {
      if (!window.isSecureContext)
        return setNotice("请输入 HTTPS 地址或通过本机访问后再配置密钥。");
      if (!secret && (!config.token || !config.model))
        return setNotice("请先输入 API Key。");
      if (secret && !/^[!-~]{1,512}$/.test(secret))
        return setNotice("请检查密钥中的空格或特殊字符。");
      if (action !== "list" && !/^[a-zA-Z0-9][a-zA-Z0-9._:/-]{0,127}$/.test(id))
        return setNotice("请填写有效的模型 ID。");
    }
    setPending(action);
    try {
      const headers = { "X-Model-Session": config.token };
      if (action !== "clear" && secret) headers["X-Api-Key"] = secret;
      if (action === "test" || action === "save") headers["X-Model-Id"] = id;
      const result = await api("model/" + action, {
        method: "POST",
        headers,
        redirect: "error",
      });
      if (action === "list") {
        setModels(result.models);
        setCustom(false);
        setModel(result.models.includes(id) ? id : result.models[0]);
        setNotice("已获取 " + result.models.length + " 个可选模型。");
      } else if (action === "test") setNotice("连接成功，模型已响应工具调用。");
      else {
        sessionStorage.setItem("yuanfan-model", JSON.stringify(result));
        onChange(result);
        onClose();
      }
    } catch (err) {
      setNotice(err.message);
    } finally {
      setPending("");
    }
  }
  return (
    <dialog
      ref={dialog}
      aria-labelledby="model-title"
      onCancel={(e) => {
        e.preventDefault();
        if (!pending) onClose();
      }}
    >
      <h3 id="model-title">
        模型配置
        <button disabled={!!pending} onClick={onClose} aria-label="关闭">
          <X size={19} />
        </button>
      </h3>
      <p>
        DeepSeek ·{" "}
        {config.token && config.model
          ? "已配置 " + config.model
          : config.model
            ? "服务器默认 · " + config.model
            : "当前使用本地分析"}
      </p>
      <fieldset disabled={!!pending}>
        <label htmlFor="secret">API Key</label>
        <div className="secret">
          <input
            id="secret"
            type={visible ? "text" : "password"}
            autoComplete="off"
            spellCheck={false}
            placeholder={
              config.token && config.model
                ? "已配置，留空沿用当前密钥"
                : "输入 DeepSeek API Key"
            }
            value={key}
            onChange={(e) => {
              setKey(e.target.value);
              setModels([]);
              setCustom(true);
              setNotice("");
            }}
          />
          <button
            aria-label={visible ? "隐藏密钥" : "显示密钥"}
            onClick={() => setVisible(!visible)}
          >
            {visible ? <EyeOff size={17} /> : <Eye size={17} />}
          </button>
        </div>
        <div className="modelrow">
          <label htmlFor="modelid">模型</label>
          <button onClick={() => perform("list")}>
            <RefreshCw size={14} />
            {pending === "list" ? "获取中…" : "获取模型列表"}
          </button>
        </div>
        <select
          id="modelid"
          value={custom ? "" : model}
          onChange={(e) => {
            setCustom(!e.target.value);
            setModel(e.target.value);
            setNotice("");
          }}
        >
          {models.map((id) => (
            <option key={id} value={id}>
              {id}
            </option>
          ))}
          <option value="">手动输入模型 ID</option>
        </select>
        {custom && (
          <input
            aria-label="自定义模型 ID"
            placeholder="输入模型 ID"
            value={model}
            onChange={(e) => {
              setModel(e.target.value);
              setNotice("");
            }}
          />
        )}
        <small>
          密钥仅在服务内存中保留，最长 8
          小时。测试会发送一次示例请求，启用后问题和相关业务数据会发给
          DeepSeek。
        </small>
        <div role="status">{notice}</div>
        <div className="actions">
          <button onClick={() => perform("clear")}>切回本地</button>
          <button onClick={() => perform("test")}>
            {pending === "test" ? "测试中…" : "测试连接"}
          </button>
          <button className="apply" onClick={() => perform("save")}>
            保存并启用
          </button>
        </div>
      </fieldset>
    </dialog>
  );
}

function App() {
  const [settings, setSettings] = useState(false);
  const [config, setConfig] = useState(
    () =>
      JSON.parse(sessionStorage.getItem("yuanfan-model") || "null") || {
        token: "",
        model: "",
      },
  );
  useEffect(() => {
    let active = true;
    api("model", { headers: { "X-Model-Session": config.token } })
      .then(({ model }) => {
        if (active) setConfig((old) => ({ ...old, model }));
      })
      .catch((err) => {
        if (active && err.message.includes("已过期")) {
          const reset = { token: "local", model: "" };
          sessionStorage.setItem("yuanfan-model", JSON.stringify(reset));
          setConfig(reset);
        }
      });
    return () => {
      active = false;
    };
  }, [config.token]);
  const [page, setPage] = useState(0),
    [period, setPeriod] = useState("2026-11"),
    [site, setSite] = useState("");
  const [orders, setOrders] = useState(null),
    [rules, setRules] = useState([]),
    [error, setError] = useState("");
  const [input, setInput] = useState(""),
    [history, setHistory] = useState([]),
    [busy, setBusy] = useState(false);
  const [filter, setFilter] = useState(""),
    [refundOnly, setRefundOnly] = useState(false),
    [menu, setMenu] = useState(false);
  const end = useRef(null),
    field = useRef(null);
  useEffect(() => {
    let active = true;
    setOrders(null);
    setError("");
    api(`orders?period=${period}&site=${encodeURIComponent(site)}`)
      .then((data) => {
        if (active) setOrders(data);
      })
      .catch((err) => {
        if (active) setError(err.message);
      });
    return () => {
      active = false;
    };
  }, [period, site]);
  useEffect(() => {
    if (page === 2)
      api("rules")
        .then(setRules)
        .catch((err) => setError(err.message));
  }, [page]);
  useEffect(() => {
    end.current?.scrollIntoView({ block: "end" });
  }, [history, busy, page]);
  function navigate(index) {
    setPage(index);
    setFilter("");
    setMenu(false);
  }
  function fresh() {
    navigate(0);
    setInput("");
    setHistory([]);
    field.current?.focus();
  }
  async function ask(text) {
    if (busy || !text.trim()) return;
    const question = text.trim(),
      previous = history.at(-1)?.result?.question || "";
    setBusy(true);
    setInput("");
    setHistory((old) => [...old, { question }]);
    try {
      const result = await api("ask", {
        method: "POST",
        headers: {
          "Content-Type": "application/json",
          "X-Model-Session": config.token,
        },
        body: JSON.stringify({ question, previous: previous.slice(-800) }),
      });
      setHistory((old) => [...old.slice(0, -1), { question, result }]);
      if (result.stats && months.includes(result.period)) {
        setPeriod(result.period);
        setSite(result.site);
      }
    } catch (err) {
      setHistory((old) => [
        ...old.slice(0, -1),
        { question, error: err.message },
      ]);
    } finally {
      setBusy(false);
      field.current?.focus();
    }
  }
  const picker = (
    <select
      aria-label="统计月份"
      value={period}
      onChange={(e) => setPeriod(e.target.value)}
    >
      {months.map((m) => (
        <option key={m} value={m}>
          {m.replace("-", " 年 ")} 月
        </option>
      ))}
    </select>
  );
  const data =
    orders?.rows.filter(
      (r) =>
        (!refundOnly || r.refunded) &&
        r.id.toLowerCase().includes(filter.trim().toLowerCase()),
    ) || [];
  return (
    <div className="shell">
      <aside className={menu ? "open" : ""}>
        <div className="brand">
          <i>
            <Sailboat size={24} />
          </i>
          远帆<span>运营台</span>
        </div>
        <button className="new" disabled={busy} onClick={fresh}>
          <Plus size={18} />
          新对话
        </button>
        <nav>
          {pages.map(([label, Icon], i) => (
            <button
              key={i}
              className={i === page ? "active" : ""}
              onClick={() => navigate(i)}
            >
              <Icon size={18} />
              {label}
            </button>
          ))}
        </nav>
        {!!history.length && (
          <div className="recent">
            <small>当前对话</small>
            {history.slice(-6).map((h, i) => (
              <button
                key={i}
                onClick={() => {
                  navigate(0);
                  setTimeout(
                    () =>
                      document
                        .getElementById("turn" + history.indexOf(h))
                        ?.scrollIntoView(),
                    80,
                  );
                }}
              >
                <Clock3 size={14} />
                <span>{h.question}</span>
              </button>
            ))}
          </div>
        )}
        <footer>
          <Globe2 size={18} />
          跨境电商 · 模拟数据
        </footer>
      </aside>
      {menu && (
        <button
          className="veil"
          onClick={() => setMenu(false)}
          aria-label="关闭菜单"
        />
      )}
      <main>
        <header>
          <button
            className="mobile"
            onClick={() => setMenu(true)}
            aria-label="菜单"
          >
            <PanelLeft size={19} />
          </button>
          {pages[page][0]}
          <span> / </span>
          <small>跨境业务助手</small>
          <button
            className="modelButton"
            aria-label="模型配置"
            disabled={busy}
            onClick={() => setSettings(true)}
          >
            <Settings2 size={17} />
            模型配置<em>{config.model || "本地分析"}</em>
          </button>
        </header>
        {settings && (
          <ModelSettings
            config={config}
            onChange={setConfig}
            onClose={() => setSettings(false)}
          />
        )}
        {page === 0 ? (
          <div className="workspace">
            <section className="chat">
              <div className="scroll">
                <div className="conversation">
                  {!history.length && (
                    <div className="welcome">
                      <i className="avatar">
                        <Sailboat size={32} />
                      </i>
                      <h1>今天想了解什么？</h1>
                      <p>查订单、看经营表现，或核对一条跨境售后规则。</p>
                      <div className="examples">
                        {examples.map(([Icon, title, q]) => (
                          <button key={title} onClick={() => ask(q)}>
                            <b>
                              <Icon size={18} />
                              {title}
                              <ArrowUpRight size={16} />
                            </b>
                            {q}
                          </button>
                        ))}
                      </div>
                    </div>
                  )}
                  {history.map(({ question, result, error }, i) => (
                    <article id={"turn" + i} key={i}>
                      <div className="user">{question}</div>
                      <h3>
                        <i className="avatar">
                          <Sailboat size={18} />
                        </i>
                        远帆助手
                      </h3>
                      <div className="answer">
                        {error || result?.answer || "正在核对数据与规则…"}
                      </div>
                      {result?.sources.map((s) => (
                        <details key={s.id}>
                          <summary>
                            <BookOpen size={16} />
                            {s.id} · {s.title}
                            <ChevronRight size={16} />
                          </summary>
                          <p>{s.body}</p>
                          <small>远帆跨境业务手册 · {s.version}</small>
                        </details>
                      ))}
                      {result?.stats?.count > 0 && (
                        <button
                          className="link"
                          onClick={() => {
                            setPeriod(result.period);
                            setSite(result.site);
                            setRefundOnly(false);
                            navigate(1);
                          }}
                        >
                          查看 {result.period} 订单明细{" "}
                          <ArrowUpRight size={15} />
                        </button>
                      )}
                      {result && (
                        <small className="timing">
                          {result.mode} · {result.ms} ms
                        </small>
                      )}
                    </article>
                  ))}
                  <div ref={end} />
                </div>
              </div>
              <div className="bottom">
                <form
                  onSubmit={(e) => {
                    e.preventDefault();
                    ask(input);
                  }}
                >
                  <textarea
                    ref={field}
                    maxLength={400}
                    rows={2}
                    aria-label="提问"
                    placeholder="输入问题，例如：2026 年 11 月德国站退款多少？"
                    value={input}
                    onChange={(e) => setInput(e.target.value)}
                    onKeyDown={(e) => {
                      if (
                        e.key === "Enter" &&
                        !e.shiftKey &&
                        !e.nativeEvent.isComposing
                      ) {
                        e.preventDefault();
                        ask(input);
                      }
                    }}
                  />
                  <button disabled={busy || !input.trim()} aria-label="发送">
                    <ArrowUp size={21} />
                  </button>
                </form>
              </div>
            </section>
            <section className="rail">
              <h3>
                <ChartNoAxesCombined size={18} />
                经营快照
              </h3>
              {picker}
              <p>{site ? site + "站" : "全部站点"} · 人民币</p>
              {orders ? <Metrics s={orders.summary} /> : error || "读取中…"}
              <button
                className="link"
                onClick={() => {
                  navigate(1);
                  setRefundOnly(false);
                }}
              >
                查看订单明细
                <ChevronRight size={16} />
              </button>
            </section>
          </div>
        ) : (
          <section className="content">
            <h1>{pages[page][0]}</h1>
            {page === 1 ? (
              <>
                <div className="filters">
                  {picker}
                  <select
                    value={site}
                    aria-label="站点"
                    onChange={(e) => setSite(e.target.value)}
                  >
                    <option value="">全部站点</option>
                    {["美国", "英国", "德国", "日本"].map((s) => (
                      <option value={s} key={s}>
                        {s}站
                      </option>
                    ))}
                  </select>
                </div>
                {orders ? <Metrics s={orders.summary} /> : error || "读取中…"}
                <div className="filters">
                  <h3>订单明细 · {data.length}</h3>
                  <label>
                    <input
                      type="checkbox"
                      checked={refundOnly}
                      onChange={(e) => setRefundOnly(e.target.checked)}
                    />
                    仅退款
                  </label>
                  <input
                    placeholder="搜索订单号"
                    value={filter}
                    onChange={(e) => setFilter(e.target.value)}
                  />
                </div>
                <table>
                  <thead>
                    <tr>
                      <th>订单号</th>
                      <th>站点</th>
                      <th>金额</th>
                      <th>状态</th>
                    </tr>
                  </thead>
                  <tbody>
                    {data.map((r) => (
                      <tr key={r.id}>
                        <td>{r.id}</td>
                        <td>{r.site}</td>
                        <td>{money(r.amount)}</td>
                        <td className={r.refunded ? "refund" : ""}>
                          {r.refunded ? "已退款" : "已完成"}
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </>
            ) : (
              <>
                <div className="filters">
                  <Search size={18} />
                  <input
                    placeholder="搜索规则标题或内容"
                    value={filter}
                    onChange={(e) => setFilter(e.target.value)}
                  />
                </div>
                <p>远帆跨境业务手册 · 模拟政策</p>
                {error}
                {rules
                  .filter((r) => (r.title + r.body + r.id).includes(filter))
                  .map((r) => (
                    <div className="rule" key={r.id}>
                      <h3>
                        {r.id}　{r.title}
                        <small>{r.version}</small>
                      </h3>
                      <p>{r.body}</p>
                    </div>
                  ))}
                {!rules.some((r) =>
                  (r.title + r.body + r.id).includes(filter),
                ) && "暂无匹配条款"}
              </>
            )}
          </section>
        )}
      </main>
    </div>
  );
}
createRoot(document.getElementById("root")).render(<App />);
