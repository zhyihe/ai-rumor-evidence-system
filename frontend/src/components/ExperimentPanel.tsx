import { BarChart3, Trophy } from "lucide-react";
import type { ExperimentResponse, ExperimentRow } from "../types";
import { formatPercent } from "../utils/format";

interface ExperimentPanelProps {
  data: ExperimentResponse | null;
}

export function ExperimentPanel({ data }: ExperimentPanelProps) {
  const rows = data?.rows ?? [];
  const overallRows = rows
    .filter((row) => row.test_data === "overall")
    .sort((a, b) => b.macro_f1_mean - a.macro_f1_mean);
  const best = data?.summary.best_overall;

  return (
    <section className="panel experiment-panel">
      <div className="panel-title horizontal">
        <div>
          <h2>实验结果对比</h2>
          <p>汇总当前目录下的复现实验 CSV，用于比较不同模型和训练设置。</p>
        </div>
        <BarChart3 size={22} />
      </div>

      {best ? (
        <div className="best-strip">
          <Trophy size={20} />
          <span>
            当前 overall Macro F1 最优：<strong>{best.model}</strong> / {best.mode}，
            Macro F1 {formatPercent(best.macro_f1_mean)}
          </span>
        </div>
      ) : (
        <div className="empty-state compact">暂无实验结果文件</div>
      )}

      <div className="experiment-grid">
        {overallRows.map((row) => (
          <ExperimentCard key={`${row.source_file}-${row.model}-${row.mode}`} row={row} />
        ))}
      </div>

      <div className="table-wrap">
        <table>
          <thead>
            <tr>
              <th>模型</th>
              <th>模式</th>
              <th>测试集</th>
              <th>Accuracy</th>
              <th>Macro F1</th>
              <th>训练量</th>
              <th>来源</th>
            </tr>
          </thead>
          <tbody>
            {rows.length ? (
              rows.map((row) => (
                <tr key={`${row.source_file}-${row.model}-${row.mode}-${row.test_data}`}>
                  <td>{row.model}</td>
                  <td>{row.mode}</td>
                  <td>{row.test_data}</td>
                  <td>{formatPercent(row.accuracy_mean)}</td>
                  <td>{formatPercent(row.macro_f1_mean)}</td>
                  <td>{row.train_n}</td>
                  <td>{row.source_file}</td>
                </tr>
              ))
            ) : (
              <tr>
                <td colSpan={7}>暂无实验结果</td>
              </tr>
            )}
          </tbody>
        </table>
      </div>
    </section>
  );
}

function ExperimentCard({ row }: { row: ExperimentRow }) {
  return (
    <article className="metric-card">
      <div>
        <strong>{row.model}</strong>
        <span>{row.mode}</span>
      </div>
      <p>Accuracy {formatPercent(row.accuracy_mean)}</p>
      <div className="large-metric">{formatPercent(row.macro_f1_mean)}</div>
      <small>overall Macro F1</small>
    </article>
  );
}
