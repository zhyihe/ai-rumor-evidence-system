import { Cpu, RefreshCw } from "lucide-react";
import type { CheckpointInfo, ModelInfo } from "../types";

interface ModelSelectorProps {
  checkpoints: CheckpointInfo[];
  modelInfo: ModelInfo | null;
  loading: boolean;
  onSelect: (checkpointId: string) => void;
}

export function ModelSelector({ checkpoints, modelInfo, loading, onSelect }: ModelSelectorProps) {
  return (
    <div className="model-selector">
      <label>
        当前模型
        <div className="select-row">
          <Cpu size={18} />
          <select
            value={modelInfo?.checkpoint_id ?? ""}
            disabled={loading || !checkpoints.length}
            onChange={(event) => onSelect(event.target.value)}
          >
            {!checkpoints.length ? <option value="">未发现 checkpoint</option> : null}
            {checkpoints.map((item) => (
              <option key={item.id} value={item.id}>
                {checkpointLabel(item)}
              </option>
            ))}
          </select>
          {loading ? <RefreshCw className="spin" size={16} /> : null}
        </div>
      </label>
    </div>
  );
}

function checkpointLabel(item: CheckpointInfo) {
  const seed = item.seed === null ? "" : ` seed${item.seed}`;
  const comments = item.max_comments === null ? "" : ` mc${item.max_comments}`;
  return `${item.model} · ${item.mode}${seed}${comments}`;
}
