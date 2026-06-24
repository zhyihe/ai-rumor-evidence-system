import type { CSSProperties, FormEvent } from "react";
import { useEffect, useState } from "react";
import {
  deleteDetection,
  evaluateEvidence,
  getCheckpoints,
  getHealth,
  getHistory,
  getModelInfo,
  getRumorCategories,
  getRumors,
  getTrendingRumors,
  requestLoginCode,
  searchSpread,
  selectModel,
  verifyLoginCode,
} from "../api/client";
import { AppNav, type AppPage } from "../components/AppNav";
import { DetectionForm } from "../components/DetectionForm";
import { HistoryTable } from "../components/HistoryTable";
import { ResultPanel } from "../components/ResultPanel";
import { RumorPortal } from "../components/RumorPortal";
import type {
  CheckpointInfo,
  EvidenceReport,
  HealthResponse,
  HistoryItem,
  ModelInfo,
  PredictPayload,
  RumorCategory,
  RumorItem,
  RumorPage,
  SpreadSearchResponse,
} from "../types";

export function HomePage() {
  const [activePage, setActivePage] = useState<AppPage>("landing");
  const [userAccount, setUserAccount] = useState<string | null>(() => readSavedUser());
  const [health, setHealth] = useState<HealthResponse | null>(null);
  const [modelInfo, setModelInfo] = useState<ModelInfo | null>(null);
  const [checkpoints, setCheckpoints] = useState<CheckpointInfo[]>([]);
  const [categories, setCategories] = useState<RumorCategory[]>([]);
  const [trendingRumors, setTrendingRumors] = useState<RumorItem[]>([]);
  const [selectedCategory, setSelectedCategory] = useState("全部");
  const [rumorPage, setRumorPage] = useState<RumorPage | null>(null);
  const [pageSize, setPageSize] = useState(10);
  const [lastPayload, setLastPayload] = useState<PredictPayload | null>(null);
  const [spreadResult, setSpreadResult] = useState<SpreadSearchResponse | null>(null);
  const [spreadLoading, setSpreadLoading] = useState(false);
  const [spreadError, setSpreadError] = useState<string | null>(null);
  const [evidenceReport, setEvidenceReport] = useState<EvidenceReport | null>(null);
  const [evidenceLoading, setEvidenceLoading] = useState(false);
  const [evidenceError, setEvidenceError] = useState<string | null>(null);
  const [history, setHistory] = useState<HistoryItem[]>([]);
  const [loading, setLoading] = useState(false);
  const [historyLoading, setHistoryLoading] = useState(false);
  const [switchingModel, setSwitchingModel] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [postLoginPage, setPostLoginPage] = useState<AppPage>("detect");

  async function refreshSystem() {
    const [healthData, modelData, checkpointData] = await Promise.all([getHealth(), getModelInfo(), getCheckpoints()]);
    setHealth(healthData);
    setModelInfo(modelData);
    setCheckpoints(checkpointData);
  }

  async function refreshHistory() {
    setHistoryLoading(true);
    try {
      setHistory(userAccount ? await getHistory(30, userAccount) : []);
    } finally {
      setHistoryLoading(false);
    }
  }

  async function refreshRumors(category = selectedCategory, page = 1, size = pageSize) {
    const [categoryRows, rumorRows] = await Promise.all([getRumorCategories(), getRumors(category, size, page)]);
    setCategories(categoryRows);
    setRumorPage(rumorRows);
  }

  async function refreshTrendingRumors() {
    setTrendingRumors(await getTrendingRumors(9));
  }

  async function handleSelectCategory(category: string) {
    setSelectedCategory(category);
    setRumorPage(await getRumors(category, pageSize, 1));
  }

  async function handlePageChange(page: number) {
    setRumorPage(await getRumors(selectedCategory, pageSize, page));
  }

  async function handlePageSizeChange(size: number) {
    setPageSize(size);
    setRumorPage(await getRumors(selectedCategory, size, 1));
  }

  async function handlePredict(payload: PredictPayload) {
    if (!payload.title.trim()) {
      setError("请输入需要核验的传言。");
      return;
    }
    setLoading(true);
    setError(null);
    setSpreadResult(null);
    setSpreadError(null);
    setEvidenceReport(null);
    setEvidenceError(null);
    setEvidenceLoading(true);
    try {
      const payloadWithAccount = { ...payload, user_account: userAccount || "" };
      setLastPayload(payloadWithAccount);
      setEvidenceReport(
        await evaluateEvidence({
          title: payload.title,
          content: payload.content || payload.title,
          limit: 8,
          weibo_check: true,
          official_web_check: true,
          xhs_check: false,
          douyin_check: false,
          max_weibo_queries: 2,
          max_weibo_results_per_query: 3,
          max_official_web_queries: 2,
          max_official_web_results_per_query: 5,
          official_web_search_types: "web",
        }),
      );
    } catch (err) {
      setError(err instanceof Error ? err.message : "证据核验失败。");
    } finally {
      setLoading(false);
      setEvidenceLoading(false);
    }
  }

  async function handleSearchSpread() {
    if (!lastPayload) {
      setSpreadError("请先完成一次谣言检测。");
      return;
    }
    setSpreadLoading(true);
    setSpreadError(null);
    try {
      setSpreadResult(
        await searchSpread({
          title: lastPayload.title,
          content: lastPayload.content,
          limit: 10,
        }),
      );
    } catch (err) {
      setSpreadError(err instanceof Error ? err.message : "传播查询失败。");
    } finally {
      setSpreadLoading(false);
    }
  }

  async function handleDelete(id: number) {
    setError(null);
    try {
      await deleteDetection(id, userAccount || "");
      await refreshHistory();
    } catch (err) {
      setError(err instanceof Error ? err.message : "删除失败。");
    }
  }

  async function handleSelectModel(checkpointId: string) {
    if (!checkpointId || checkpointId === modelInfo?.checkpoint_id) {
      return;
    }
    setSwitchingModel(true);
    setError(null);
    try {
      const nextModel = await selectModel(checkpointId);
      setModelInfo(nextModel);
      setHealth(await getHealth());
    } catch (err) {
      setError(err instanceof Error ? err.message : "模型切换失败。");
    } finally {
      setSwitchingModel(false);
    }
  }

  function navigate(page: AppPage) {
    if ((page === "detect" || page === "profile") && !userAccount) {
      setPostLoginPage(page);
      setActivePage("login");
      return;
    }
    setActivePage(page);
  }

  function handleLogin(account: string) {
    const user = { account, loginAt: new Date().toISOString() };
    localStorage.setItem("rumor_system_user", JSON.stringify(user));
    setUserAccount(account);
    setActivePage(postLoginPage);
    getHistory(30, account)
      .then(setHistory)
      .catch((err) => setError(err instanceof Error ? err.message : "历史记录获取失败。"));
  }

  function handleLogout() {
    localStorage.removeItem("rumor_system_user");
    setUserAccount(null);
    setHistory([]);
    if (activePage === "detect" || activePage === "profile") {
      setActivePage("home");
    }
  }

  useEffect(() => {
    refreshSystem().catch((err) => setError(err instanceof Error ? err.message : "服务状态获取失败。"));
    refreshHistory().catch((err) => setError(err instanceof Error ? err.message : "历史记录获取失败。"));
    refreshRumors("全部").catch((err) => setError(err instanceof Error ? err.message : "谣言列表获取失败。"));
    refreshTrendingRumors().catch((err) => setError(err instanceof Error ? err.message : "高频谣言获取失败。"));
  }, []);

  return (
    <main className="app-shell">
      <AppNav activePage={activePage} onChange={navigate} userAccount={userAccount} onLogout={handleLogout} />

      {activePage === "landing" ? (
        <LandingMonitor
          items={trendingRumors}
          onEnterHome={(category) => {
            setActivePage("home");
            handleSelectCategory(category);
          }}
          onOpenDetect={() => navigate("detect")}
        />
      ) : null}

      {activePage === "home" ? (
        <RumorPortal
          categories={categories}
          selectedCategory={selectedCategory}
          rumorPage={rumorPage}
          pageSize={pageSize}
          onSelectCategory={handleSelectCategory}
          onPageChange={handlePageChange}
          onPageSizeChange={handlePageSizeChange}
          onOpenDetect={() => navigate("detect")}
        />
      ) : null}

      {activePage === "login" ? <LoginPanel onLogin={handleLogin} onBack={() => setActivePage("home")} /> : null}

      {activePage === "detect" ? (
        <section className={`workspace ${evidenceReport || evidenceLoading || error ? "" : "single-column"}`}>
          <DetectionForm
            loading={loading}
            onSubmit={handlePredict}
            onResetResult={() => {
              setError(null);
              setSpreadResult(null);
              setSpreadError(null);
              setEvidenceReport(null);
              setEvidenceError(null);
            }}
          />
          {evidenceReport || evidenceLoading || error ? (
            <ResultPanel
              error={error}
              spreadResult={spreadResult}
              spreadLoading={spreadLoading}
              spreadError={spreadError}
              evidenceReport={evidenceReport}
              evidenceLoading={evidenceLoading}
              evidenceError={evidenceError}
              onSearchSpread={handleSearchSpread}
            />
          ) : null}
        </section>
      ) : null}

      {activePage === "profile" ? (
        <section className="page-stack">
          <ProfileSummary history={history} loading={historyLoading} />
          <HistoryTable rows={history} loading={historyLoading} onRefresh={refreshHistory} onDelete={handleDelete} />
        </section>
      ) : null}
    </main>
  );
}

function LandingMonitor({
  items,
  onEnterHome,
  onOpenDetect,
}: {
  items: RumorItem[];
  onEnterHome: (category: string) => void;
  onOpenDetect: () => void;
}) {
  const displayItems = items.slice(0, 9);
  return (
    <section className="landing-stage">
      <div className="landing-frame panel">
        <div className="landing-copy">
          <span className="eyebrow">Rumor Monitoring Matrix</span>
          <h2>谣言监测系统</h2>
          <p>实时聚合高频谣言样本，观察传播主题、来源平台与核查标签。悬停聚焦文本，点击进入首页查看对应分类。</p>
          <div className="landing-actions">
            <button type="button" onClick={() => onEnterHome("全部")}>
              进入首页
            </button>
            <button className="secondary-button" type="button" onClick={onOpenDetect}>
              进入检测
            </button>
          </div>
        </div>
        <div className="monitor-shell" aria-label="高频谣言监测框架">
          <div className="monitor-grid">
            <span />
            <span />
            <span />
            <span />
          </div>
          <div className="monitor-head">
            <strong>Rapid Rumor Stream</strong>
            <small>{displayItems.length ? `${displayItems.length} 条重点谣言样本` : "正在加载传播样本"}</small>
          </div>
          <div className="rumor-cloud">
            {displayItems.map((item, index) => {
              return (
                <button
                  key={item.news_id || `${item.title}-${index}`}
                  className="landing-rumor"
                  style={{ "--delay": `${-index * 4}s` } as CSSProperties}
                  type="button"
                  onClick={() => onEnterHome(item.hashtag || "全部")}
                >
                  <span>{item.hashtag || "综合热议"}</span>
                  <strong>{item.title || item.content || "未命名谣言"}</strong>
                  <small>
                    {item.platform || "未知平台"} · {item.publish_time || ""}
                  </small>
                </button>
              );
            })}
          </div>
        </div>
      </div>
    </section>
  );
}

function readSavedUser() {
  try {
    const raw = localStorage.getItem("rumor_system_user");
    if (!raw) {
      return null;
    }
    const parsed = JSON.parse(raw);
    return typeof parsed.account === "string" ? parsed.account : null;
  } catch {
    return null;
  }
}

function isValidLoginAccount(value: string) {
  const account = value.trim();
  return isEmail(account) || isPhone(account);
}

function isEmail(value: string) {
  return /^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(value.trim());
}

function isPhone(value: string) {
  return /^1[3-9]\d{9}$/.test(value.trim());
}

function LoginPanel({ onLogin, onBack }: { onLogin: (account: string) => void; onBack: () => void }) {
  const [account, setAccount] = useState("");
  const [code, setCode] = useState("");
  const [sending, setSending] = useState(false);
  const [verifying, setVerifying] = useState(false);
  const [notice, setNotice] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);

  async function handleSendCode() {
    setError(null);
    setNotice(null);
    if (!isEmail(account)) {
      if (isPhone(account)) {
        setNotice("手机号当前作为本地 MVP 登录方式，无需邮箱验证码。");
        return;
      }
      setError("请输入有效邮箱后再发送验证码。");
      return;
    }
    setSending(true);
    try {
      const result = await requestLoginCode(account.trim());
      const devHint = result.dev_code ? `开发模式验证码：${result.dev_code}` : "";
      setNotice(result.sent ? "验证码已发送，请查收邮箱。" : `${result.warning || "邮件未发送。"} ${devHint}`.trim());
    } catch (err) {
      setError(err instanceof Error ? err.message : "验证码发送失败。");
    } finally {
      setSending(false);
    }
  }

  async function handleSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (!isValidLoginAccount(account)) {
      setError("请输入有效的邮箱或中国大陆手机号。");
      return;
    }
    if (isPhone(account)) {
      setError(null);
      onLogin(account.trim());
      return;
    }
    if (!code.trim()) {
      setError("请输入邮箱验证码。");
      return;
    }
    setVerifying(true);
    setError(null);
    try {
      const result = await verifyLoginCode(account.trim(), code.trim());
      onLogin(result.account);
    } catch (err) {
      setError(err instanceof Error ? err.message : "验证码校验失败。");
    } finally {
      setVerifying(false);
    }
  }

  return (
    <section className="login-layout">
      <div className="panel login-panel">
        <div className="panel-title">
          <span className="eyebrow">Secure Access</span>
          <h2>登录后进入谣言检测</h2>
          <p>检测入口需要先确认用户身份，支持邮箱或手机号登录。</p>
        </div>
        <form className="login-form" onSubmit={handleSubmit}>
          <label>
            邮箱或手机号
            <div className="login-row">
              <input
                autoComplete="username"
                value={account}
                placeholder="name@example.com / 13800138000"
                onChange={(event) => setAccount(event.target.value)}
              />
              <button className="secondary-button" type="button" disabled={sending} onClick={handleSendCode}>
                {sending ? "发送中" : "发送验证码"}
              </button>
            </div>
          </label>
          <label>
            邮箱验证码
            <input
              inputMode="numeric"
              maxLength={6}
              value={code}
              placeholder="请输入 6 位验证码"
              onChange={(event) => setCode(event.target.value)}
            />
          </label>
          <p className="input-help">手机号支持中国大陆 11 位号码；邮箱验证码 10 分钟内有效。</p>
          {notice ? <div className="notice-box">{notice}</div> : null}
          {error ? <div className="error-box">{error}</div> : null}
          <div className="login-actions">
            <button className="primary-button compact" type="submit" disabled={verifying}>
              {verifying ? "验证中" : "验证并进入检测"}
            </button>
            <button className="secondary-button" type="button" onClick={onBack}>
              返回首页
            </button>
          </div>
        </form>
      </div>
    </section>
  );
}

function ProfileSummary({ history, loading }: { history: HistoryItem[]; loading: boolean }) {
  const total = history.length;
  const fakeCount = history.filter((item) => item.prediction === "谣言").length;
  const realCount = history.filter((item) => item.prediction === "事实").length;

  return (
    <section className="panel profile-panel">
      <div className="panel-title">
        <h2>个人信息</h2>
        <p>这里集中展示当前本地用户的检测记录概览。</p>
      </div>
      <div className={`profile-grid refreshable ${loading ? "is-refreshing" : ""}`}>
        {loading ? <div className="refresh-overlay">刷新中...</div> : null}
        <div>
          <strong>{total}</strong>
          <span>检测记录</span>
        </div>
        <div>
          <strong>{fakeCount}</strong>
          <span>谣言判定</span>
        </div>
        <div>
          <strong>{realCount}</strong>
          <span>事实判定</span>
        </div>
      </div>
    </section>
  );
}
