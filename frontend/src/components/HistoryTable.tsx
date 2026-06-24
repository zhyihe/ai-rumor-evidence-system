import { RefreshCw, Trash2 } from "lucide-react";
import type { HistoryItem } from "../types";
import { formatPercent } from "../utils/format";

interface HistoryTableProps {
  rows: HistoryItem[];
  loading: boolean;
  onRefresh: () => void;
  onDelete: (id: number) => void;
}

export function HistoryTable({ rows, loading, onRefresh, onDelete }: HistoryTableProps) {
  return (
    <section className="panel history-panel">
      <div className="panel-title horizontal">
        <div>
          <h2>检测历史</h2>
          <p>最近的检测记录会保存到本地 SQLite。</p>
        </div>
        <button className="icon-button" type="button" onClick={onRefresh} disabled={loading} title="刷新历史">
          <RefreshCw size={18} className={loading ? "spin" : ""} />
        </button>
      </div>

      <div className={`table-wrap refreshable ${loading ? "is-refreshing" : ""}`}>
        {loading ? <div className="refresh-overlay">刷新中...</div> : null}
        <table>
          <thead>
            <tr>
              <th>时间</th>
              <th>标题</th>
              <th>结果</th>
              <th>事实</th>
              <th>谣言</th>
              <th>模型</th>
              <th>操作</th>
            </tr>
          </thead>
          <tbody>
            {rows.length ? (
              rows.map((row) => (
                <tr key={row.id}>
                  <td>{row.created_at}</td>
                  <td>{row.title}</td>
                  <td>
                    <span className={`tag ${row.prediction === "谣言" ? "fake" : "real"}`}>{row.prediction}</span>
                  </td>
                  <td>{formatPercent(row.real_probability)}</td>
                  <td>{formatPercent(row.fake_probability)}</td>
                  <td>{row.model}</td>
                  <td>
                    <button className="icon-button danger" type="button" onClick={() => onDelete(row.id)} title="删除记录">
                      <Trash2 size={16} />
                    </button>
                  </td>
                </tr>
              ))
            ) : (
              <tr>
                <td colSpan={7}>暂无检测记录</td>
              </tr>
            )}
          </tbody>
        </table>
      </div>
    </section>
  );
}
