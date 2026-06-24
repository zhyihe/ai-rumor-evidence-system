import { ChevronLeft, ChevronRight, Search, ShieldCheck } from "lucide-react";
import { useState } from "react";
import type { RumorCategory, RumorItem, RumorPage } from "../types";

interface RumorPortalProps {
  categories: RumorCategory[];
  selectedCategory: string;
  rumorPage: RumorPage | null;
  pageSize: number;
  onSelectCategory: (category: string) => void;
  onPageChange: (page: number) => void;
  onPageSizeChange: (pageSize: number) => void;
  onOpenDetect: () => void;
}

export function RumorPortal({
  categories,
  selectedCategory,
  rumorPage,
  pageSize,
  onSelectCategory,
  onPageChange,
  onPageSizeChange,
  onOpenDetect,
}: RumorPortalProps) {
  const [detail, setDetail] = useState<RumorItem | null>(null);
  const rumors = rumorPage?.items ?? [];
  const currentPage = rumorPage?.page ?? 1;
  const totalPages = rumorPage?.total_pages ?? 1;

  return (
    <section className="portal-layout">
      <aside className="panel category-panel">
        <h2>核查分类</h2>
        <p>拖动或滚轮浏览全部 hashtag。</p>
        <div className="category-list" title="可拖动滚动浏览分类">
          {categories.map((category) => (
            <button
              key={category.name}
              className={selectedCategory === category.name ? "active" : ""}
              type="button"
              onClick={() => onSelectCategory(category.name)}
            >
              <span>{category.name}</span>
              <strong>{category.count}</strong>
            </button>
          ))}
        </div>
        <div className="drag-hint">拖动列表继续浏览</div>
      </aside>

      <section className="portal-main">
        <div className="portal-hero panel">
          <div>
            <span className="eyebrow">MCFEND Rumor Intelligence</span>
            <h2>浏览已有核查样本，快速观察高频传播主题</h2>
            <p>左侧按 hashtag 分类筛选，右侧展示当前 CSV 数据中的标题、平台、摘要和核查标签。</p>
          </div>
          <button className="hero-action" type="button" onClick={onOpenDetect}>
            <Search size={18} />
            进入检测
          </button>
        </div>

        <div className="portal-content panel">
          <div className="panel-title horizontal">
            <div>
              <h2>{selectedCategory} 核查信息流</h2>
              <p>
                共 {rumorPage?.total ?? 0} 条，当前第 {currentPage} / {totalPages} 页。
              </p>
            </div>
            <ShieldCheck size={24} />
          </div>

          <div className="rumor-list" aria-label="核查信息列表">
            <div className="rumor-track">
              {rumors.map((rumor) => (
                <RumorCard key={rumor.news_id} rumor={rumor} onOpen={() => setDetail(rumor)} />
              ))}
            </div>
          </div>

          <div className="pager-bar">
            <label>
              每页
              <select value={pageSize} onChange={(event) => onPageSizeChange(Number(event.target.value))}>
                {[10, 20, 30, 50].map((size) => (
                  <option key={size} value={size}>
                    {size} 条
                  </option>
                ))}
              </select>
            </label>
            <div className="pager-actions">
              <button type="button" disabled={currentPage <= 1} onClick={() => onPageChange(currentPage - 1)}>
                <ChevronLeft size={16} />
                上一页
              </button>
              <span>{currentPage} / {totalPages}</span>
              <button type="button" disabled={currentPage >= totalPages} onClick={() => onPageChange(currentPage + 1)}>
                下一页
                <ChevronRight size={16} />
              </button>
            </div>
            <form
              className="jump-form"
              onSubmit={(event) => {
                event.preventDefault();
                const form = new FormData(event.currentTarget);
                const page = Number(form.get("jumpPage"));
                if (Number.isFinite(page)) {
                  onPageChange(Math.min(Math.max(1, page), totalPages));
                }
              }}
            >
              <span>跳转到</span>
              <input name="jumpPage" type="number" min="1" max={totalPages} defaultValue={currentPage} />
              <button type="submit">确定</button>
            </form>
          </div>
        </div>
      </section>

      {detail ? <RumorDetail rumor={detail} onClose={() => setDetail(null)} /> : null}
    </section>
  );
}

function RumorCard({ rumor, onOpen }: { rumor: RumorItem; onOpen: () => void }) {
  const hasUrl = rumor.url && /^https?:\/\//i.test(rumor.url);

  return (
    <article className="rumor-card clickable" tabIndex={0} onClick={onOpen} onKeyDown={(event) => event.key === "Enter" && onOpen()}>
      <div>
        <span>{rumor.hashtag}</span>
        <small>{rumor.platform || "未知平台"}</small>
      </div>
      <b className={`label-badge ${labelClass(rumor.label)}`}>{rumor.label || "未知"}</b>
      <h3>{rumor.title}</h3>
      <p>{rumor.content || "暂无正文摘要"}</p>
      {hasUrl ? (
        <a className="source-link" href={rumor.url} target="_blank" rel="noreferrer" onClick={(event) => event.stopPropagation()}>
          访问来源
        </a>
      ) : null}
    </article>
  );
}

function RumorDetail({ rumor, onClose }: { rumor: RumorItem; onClose: () => void }) {
  const hasUrl = rumor.url && /^https?:\/\//i.test(rumor.url);
  const [expanded, setExpanded] = useState(false);
  const content = rumor.content || "暂无正文内容。";
  const looksTruncated = /(\.\.\.|…)\s*$/.test(content.trim());
  const canToggle = content.length > 120 || looksTruncated;

  return (
    <div className="modal" role="dialog" aria-modal="true" onClick={onClose}>
      <div className="modal-card" onClick={(event) => event.stopPropagation()}>
        <button className="modal-close" type="button" onClick={onClose} aria-label="关闭详情">
          ×
        </button>
        <b className={`label-badge ${labelClass(rumor.label)}`}>{rumor.label || "未知"}</b>
        <h2>{rumor.title || "未命名信息"}</h2>
        <div className="detail-meta">
          {rumor.hashtag || "综合热议"} · {rumor.platform || "未知平台"}
          {rumor.publish_time ? ` · ${rumor.publish_time}` : ""}
        </div>
        <p className={`detail-content ${canToggle && !expanded ? "collapsed" : "expanded"}`}>{content}</p>
        {canToggle ? (
          <button className="secondary-button detail-toggle" type="button" onClick={() => setExpanded((value) => !value)}>
            {expanded ? "收起全文" : "展开全文"}
          </button>
        ) : null}
        <div className="detail-fields">
          {detailRows(rumor).map(([name, value]) => (
            <div key={name}>
              <strong>{name}</strong>
              <span>{value || "无"}</span>
            </div>
          ))}
        </div>
        {hasUrl ? (
          <a className="source-link" href={rumor.url} target="_blank" rel="noreferrer">
            访问来源
          </a>
        ) : null}
      </div>
    </div>
  );
}

function detailRows(rumor: RumorItem): Array<[string, string]> {
  return [
    ["核查标签", rumor.label],
    ["分类", rumor.hashtag],
    ["平台", rumor.platform],
    ["发布时间", rumor.publish_time],
    ["标题", rumor.title],
    ["来源 URL", rumor.url],
  ];
}

function labelClass(label: string) {
  if (label === "事实") {
    return "real";
  }
  if (label === "谣言") {
    return "fake";
  }
  return "unknown";
}
