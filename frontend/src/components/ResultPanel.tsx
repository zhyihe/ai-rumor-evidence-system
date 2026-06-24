import { ExternalLink, FileSearch, Radar } from "lucide-react";
import { useEffect, useState } from "react";
import { getEvidenceReportText } from "../api/client";
import type { EvidenceMatch, EvidenceReport, SpreadSearchResponse } from "../types";
import { formatPercent } from "../utils/format";

interface ResultPanelProps {
  error: string | null;
  spreadResult: SpreadSearchResponse | null;
  spreadLoading: boolean;
  spreadError: string | null;
  evidenceReport: EvidenceReport | null;
  evidenceLoading: boolean;
  evidenceError: string | null;
  onSearchSpread: () => void;
}

export function ResultPanel({
  error,
  spreadResult,
  spreadLoading,
  spreadError,
  evidenceReport,
  evidenceLoading,
  evidenceError,
  onSearchSpread,
}: ResultPanelProps) {
  const [spreadOpen, setSpreadOpen] = useState(false);
  const [evidenceOpen, setEvidenceOpen] = useState(false);

  useEffect(() => {
    if (evidenceReport) {
      setEvidenceOpen(true);
    }
  }, [evidenceReport]);

  return (
    <>
    <aside className="panel result-panel evidence-result-panel">
      <div className="panel-title">
        <div>
          <h2>证据核验结果</h2>
          <p>当前检测以历史谣言库、事件分类、微博官方来源和官方网页/新闻证据为主。</p>
        </div>
      </div>

      {error ? <div className="error-box">{error}</div> : null}
      <EvidenceWindowEntry
        report={evidenceReport}
        loading={evidenceLoading}
        error={evidenceError}
        onOpen={() => setEvidenceOpen(true)}
      />

      {evidenceReport ? (
        <div className="spread-search">
          <button className="secondary-button" type="button" disabled={spreadLoading} onClick={onSearchSpread}>
            <Radar size={16} />
            {spreadLoading ? "查询中" : "查询传播"}
          </button>
          {spreadError ? <div className="error-box">{spreadError}</div> : null}
          {spreadResult ? (
            <div className="spread-results">
              <div className="spread-summary">
                <strong>{spreadResult.count ? `已找到 ${spreadResult.count} 条相似传播` : "暂未检索到明显传播页面"}</strong>
                <button className="secondary-button" type="button" onClick={() => setSpreadOpen(true)}>
                  查看传播窗口
                </button>
              </div>
            </div>
          ) : null}
        </div>
      ) : null}

    </aside>
    {evidenceReport && evidenceOpen ? <EvidenceModal report={evidenceReport} onClose={() => setEvidenceOpen(false)} /> : null}
    {spreadResult && spreadOpen ? <SpreadModal spreadResult={spreadResult} onClose={() => setSpreadOpen(false)} /> : null}
    </>
  );
}

function EvidenceWindowEntry({
  report,
  loading,
  error,
  onOpen,
}: {
  report: EvidenceReport | null;
  loading: boolean;
  error: string | null;
  onOpen: () => void;
}) {
  if (loading && !report) {
    return <div className="notice-box">正在生成证据核验结果...</div>;
  }
  if (error) {
    return <div className="error-box">{error}</div>;
  }
  if (!report) {
    return <div className="notice-box">提交后将在这里生成证据核验结果。</div>;
  }
  const summary = getEvidenceSummary(report);
  return (
    <div className="evidence-standalone-summary">
      <div>
        <span className="eyebrow">Evidence Risk</span>
        <h3>{summary.finalRisk}</h3>
        <p>
          {summary.category ? `事件类别：${summary.category}，` : ""}
          综合风险分：{formatPercent(summary.finalScore)}
        </p>
      </div>
      <button className="primary-button compact" type="button" onClick={onOpen}>
        <FileSearch size={16} />
        打开核验窗口
      </button>
    </div>
  );
}

function EvidenceModal({ report, onClose }: { report: EvidenceReport; onClose: () => void }) {
  const [fullReportOpen, setFullReportOpen] = useState(false);
  const [fullReportText, setFullReportText] = useState("");
  const [fullReportLoading, setFullReportLoading] = useState(false);
  const [fullReportError, setFullReportError] = useState<string | null>(null);

  async function handleOpenFullReport() {
    setFullReportOpen(true);
    if (fullReportText || fullReportLoading) {
      return;
    }
    setFullReportLoading(true);
    setFullReportError(null);
    try {
      setFullReportText(await getEvidenceReportText("markdown"));
    } catch (err) {
      setFullReportError(err instanceof Error ? err.message : "完整报告读取失败。");
    } finally {
      setFullReportLoading(false);
    }
  }

  return (
    <div className="modal evidence-modal" role="dialog" aria-modal="true" onClick={onClose}>
      <div className="modal-card evidence-modal-card" onClick={(event) => event.stopPropagation()}>
        <button className="modal-close" type="button" onClick={onClose} aria-label="关闭证据核验窗口">
          x
        </button>
        <div className="spread-modal-head">
          <div>
            <span className="eyebrow">Evidence Check</span>
            <h2>证据核验窗口</h2>
            <p>单独展示历史谣言、平台证据、分类结果和综合风险原因。</p>
          </div>
        </div>
        <div className="spread-modal-body evidence-modal-body">
          <EvidenceReportView report={report} />
          <button className="primary-button compact full-report-button" type="button" onClick={handleOpenFullReport}>
            <FileSearch size={16} />
            查看完整报告
          </button>
        </div>
      </div>
      {fullReportOpen ? (
        <FullReportModal
          text={fullReportText}
          loading={fullReportLoading}
          error={fullReportError}
          onClose={() => setFullReportOpen(false)}
        />
      ) : null}
    </div>
  );
}

function FullReportModal({
  text,
  loading,
  error,
  onClose,
}: {
  text: string;
  loading: boolean;
  error: string | null;
  onClose: () => void;
}) {
  return (
    <div
      className="modal full-report-modal"
      role="dialog"
      aria-modal="true"
      onClick={(event) => {
        event.stopPropagation();
        onClose();
      }}
    >
      <div className="modal-card full-report-card" onClick={(event) => event.stopPropagation()}>
        <button className="modal-close" type="button" onClick={onClose} aria-label="关闭完整报告">
          x
        </button>
        <div className="spread-modal-head">
          <div>
            <span className="eyebrow">Full Report</span>
            <h2>完整报告</h2>
            <p>展示后端生成的 Markdown 核验报告原文。</p>
          </div>
        </div>
        {loading ? <div className="notice-box">正在读取完整报告...</div> : null}
        {error ? <div className="error-box">{error}</div> : null}
        {!loading && !error ? <pre className="full-report-content">{text}</pre> : null}
      </div>
    </div>
  );
}

function EvidenceReportView({ report }: { report: EvidenceReport }) {
  const summary = getEvidenceSummary(report);
  const facts = [
    ...(report.core_facts.subjects || []),
    ...(report.core_facts.locations || []),
    ...(report.core_facts.times || []),
    ...(report.core_facts.quoted_claims || []),
  ].filter(Boolean);
  const evidenceItems: EvidenceMatch[] = [
    ...(report.matched_historical_rumors || []),
    ...(report.matched_vector_rumors || []),
    ...(report.matched_evidence || []),
  ];
  const platformEntries = Object.entries(report.api_summary?.platforms || {}).filter(([, value]) => Boolean(value));

  return (
    <section className="evidence-report evidence-report-expanded">
      <div className="evidence-report-head">
        <div>
          <span className="eyebrow">Final Risk</span>
          <h3>{summary.finalRisk}</h3>
        </div>
        <strong>{formatPercent(summary.finalScore)}</strong>
      </div>

      <p className="evidence-ai-risk">
        {summary.category ? `事件类别：${summary.category}，` : ""}
        AI生成/模板化风险：{formatPercent(summary.aiScore)}
      </p>

      {facts.length ? (
        <div className="fact-chip-row">
          {facts.slice(0, 14).map((item) => (
            <span key={item}>{item}</span>
          ))}
        </div>
      ) : null}

      <div className="evidence-score-grid evidence-score-grid-wide">
        <ScoreTile label="最终风险" value={summary.finalScore} />
        <ScoreTile label="历史相似" value={Number(report.history_max_similarity || report.api_summary?.history_max_similarity || 0)} />
        <ScoreTile label="向量相似" value={Number(report.vector_max_similarity || report.api_summary?.vector_max_similarity || 0)} />
        <ScoreTile label="AI疑似" value={summary.aiScore} />
      </div>

      {platformEntries.length ? (
        <div className="evidence-score-grid evidence-score-grid-wide">
          {platformEntries.map(([platform, value]) => {
            const info = value as Record<string, unknown>;
            return (
              <div key={platform}>
                <span>{platform}</span>
                <strong>{String(info.best_stance || "uncertain")}</strong>
              </div>
            );
          })}
        </div>
      ) : null}

      <ul className="reason-list">
        {summary.reasons.slice(0, 12).map((item) => (
          <li key={item}>{item}</li>
        ))}
      </ul>

      {report.risk_assessment?.evidence_signals?.length ? (
        <div className="evidence-list evidence-list-two-col">
          {report.risk_assessment.evidence_signals.slice(0, 8).map((item, index) => (
            <div className="evidence-item" key={`${String(item.signal || "signal")}-${index}`}>
              <strong>{String(item.signal || "风险信号")}</strong>
              <span>
                weight={String(item.weight ?? "-")} · value={String(item.value ?? "-")}
              </span>
            </div>
          ))}
        </div>
      ) : null}

      {evidenceItems.length ? (
        <div className="evidence-list evidence-list-two-col">
          {evidenceItems.slice(0, 10).map((item, index) => (
            <a className="evidence-item" href={item.url || undefined} target="_blank" rel="noreferrer" key={item.evidence_id || item.url || index}>
              <strong>{item.title || item.claim_text || "未命名证据"}</strong>
              <span>
                {item.platform || item.source_type} · {item.stance || "historical"} · 相似度
                {formatPercent(Number(item.similarity || item.vector_similarity || 0))}
              </span>
              <p>{item.snippet || item.claim_text}</p>
            </a>
          ))}
        </div>
      ) : null}

      {report.report_paths?.json_report ? <p className="evidence-ai-risk">完整报告：{report.report_paths.json_report}</p> : null}
    </section>
  );
}

function getEvidenceSummary(report: EvidenceReport) {
  const risk = report.risk_assessment;
  const apiSummary = report.api_summary;
  return {
    finalRisk: apiSummary?.final_rumor_risk || risk?.final_rumor_risk || report.rumor_risk,
    finalScore: Number(apiSummary?.final_rumor_score ?? risk?.final_rumor_score ?? report.rumor_score ?? 0),
    category: apiSummary?.claim_category_label || risk?.claim_category?.label || report.core_facts.claim_category?.label || "",
    aiScore: Number(apiSummary?.ai_generation_risk_score ?? risk?.ai_generation_risk_score ?? report.ai_generation_score ?? 0),
    reasons: risk?.risk_reasons || apiSummary?.risk_reasons || report.reasons || [],
  };
}

function ScoreTile({ label, value }: { label: string; value: number }) {
  return (
    <div>
      <span>{label}</span>
      <strong>{formatPercent(value)}</strong>
    </div>
  );
}

function SpreadModal({ spreadResult, onClose }: { spreadResult: SpreadSearchResponse; onClose: () => void }) {
  return (
    <div className="modal" role="dialog" aria-modal="true" onClick={onClose}>
      <div className="modal-card spread-modal-card" onClick={(event) => event.stopPropagation()}>
        <button className="modal-close" type="button" onClick={onClose} aria-label="关闭传播结果">
          x
        </button>
        <div className="spread-modal-head">
          <div>
            <span className="eyebrow">Spread Search</span>
            <h2>相似传播页面</h2>
            <p>{spreadResult.count ? `共检索到 ${spreadResult.count} 条疑似传播页面，按相似度从高到低展示。` : "暂未检索到明显传播页面。"}</p>
          </div>
        </div>
        <div className="spread-modal-body">
          {spreadResult.results.length ? (
            spreadResult.results.map((item, index) => (
              <a className="spread-modal-item" href={item.url} target="_blank" rel="noreferrer" key={item.url}>
                <div className="spread-rank">{index + 1}</div>
                <div>
                  <strong>
                    {item.title}
                    <ExternalLink size={15} />
                  </strong>
                  <div className="spread-modal-meta">
                    <span>{item.platform}</span>
                    <span>相似度 {formatPercent(item.similarity)}</span>
                    {item.source ? <span>{item.source}</span> : null}
                    {item.crawlable ? <span>可抓取</span> : null}
                  </div>
                  <p>{item.snippet || "暂无摘要"}</p>
                  <small>{item.url}</small>
                </div>
              </a>
            ))
          ) : (
            <p className="empty-note">暂未检索到明显传播页面。</p>
          )}
        </div>
      </div>
    </div>
  );
}
