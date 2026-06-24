import { Globe2, Loader2, Search } from "lucide-react";
import type { FormEvent, MouseEvent } from "react";
import { useState } from "react";
import { extractUrl } from "../api/client";
import type { PredictPayload } from "../types";

interface DetectionFormProps {
  loading: boolean;
  onSubmit: (payload: PredictPayload) => void;
  onResetResult?: () => void;
}

function formValue(form: FormData, key: string) {
  return String(form.get(key) ?? "").trim();
}

function numericValue(form: FormData, key: string) {
  return Number(form.get(key) || 0);
}

function jsonStatsValue(form: FormData) {
  const raw = formValue(form, "social_stats_json");
  if (!raw) {
    return {};
  }
  try {
    const data = JSON.parse(raw);
    return data && typeof data === "object" && !Array.isArray(data) ? (data as Record<string, number>) : {};
  } catch {
    return {};
  }
}

export function DetectionForm({ loading, onSubmit, onResetResult }: DetectionFormProps) {
  const [extracting, setExtracting] = useState(false);
  const [extractError, setExtractError] = useState<string | null>(null);
  const [extractNotice, setExtractNotice] = useState<string | null>(null);
  const [formError, setFormError] = useState<string | null>(null);
  const [inputMode, setInputMode] = useState<"url" | "manual">("url");
  const [extractedStats, setExtractedStats] = useState<Record<string, number>>({});

  function clearMessages() {
    setExtractError(null);
    setExtractNotice(null);
    setFormError(null);
  }

  function isValidHttpUrl(url: string) {
    try {
      const parsed = new URL(url);
      return parsed.protocol === "http:" || parsed.protocol === "https:";
    } catch {
      return false;
    }
  }

  async function handleExtract(event: MouseEvent<HTMLButtonElement>) {
    const form = event.currentTarget.form;
    if (!form) {
      return;
    }
    const data = new FormData(form);
    const url = formValue(data, "source_url");
    clearMessages();
    if (!url) {
      setExtractError("请输入网页 URL。");
      return;
    }
    if (!isValidHttpUrl(url)) {
      setExtractError("请输入以 http:// 或 https:// 开头的有效网页 URL。");
      return;
    }
    setExtracting(true);
    onResetResult?.();
    try {
      const page = await extractUrl(url);
      const payload = page.model_payload ?? {
        title: page.title || "",
        content: page.content || "",
        hashtag: page.hashtag || "",
        platform: page.site || "web",
        pic_url: page.images?.[0] || "",
        comments: page.comments || [],
        social_stats: page.social_stats || {},
      };
      const stats = payload.social_stats || {};
      setExtractedStats(stats);
      (form.elements.namedItem("social_stats_json") as HTMLInputElement).value = JSON.stringify(stats);
      (form.elements.namedItem("title") as HTMLInputElement).value = payload.title || "";
      (form.elements.namedItem("content") as HTMLTextAreaElement).value = payload.content || "";
      (form.elements.namedItem("pic_url") as HTMLInputElement).value = payload.pic_url || "";
      (form.elements.namedItem("hashtag") as HTMLInputElement).value = payload.hashtag || "";
      (form.elements.namedItem("platform") as HTMLInputElement).value = payload.platform || "web";
      (form.elements.namedItem("comments") as HTMLTextAreaElement).value = Array.isArray(payload.comments)
        ? payload.comments.join("\n")
        : "";
      (form.elements.namedItem("comments_count") as HTMLInputElement).value = String(stats.comments_count || 0);
      (form.elements.namedItem("like_sum") as HTMLInputElement).value = String(stats.like_sum || 0);
      (form.elements.namedItem("repost_sum") as HTMLInputElement).value = String(stats.repost_sum || 0);
      (form.elements.namedItem("posts_count") as HTMLInputElement).value = String(stats.posts_count || 0);
      setExtractNotice(page.cache_hit ? "已使用缓存结果填入表单。" : "网页内容已抓取并填入表单。");
      setInputMode("manual");
    } catch (err) {
      setExtractedStats({});
      const hiddenStats = form.elements.namedItem("social_stats_json") as HTMLInputElement | null;
      if (hiddenStats) {
        hiddenStats.value = "";
      }
      const message = err instanceof Error ? err.message : "";
      setExtractNotice(null);
      setExtractError(message || "抓取失败，请尝试手动输入内容。");
      setInputMode("manual");
    } finally {
      setExtracting(false);
    }
  }

  function handleSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const form = new FormData(event.currentTarget);
    const savedStats = jsonStatsValue(form);
    const title = formValue(form, "title");
    const content = formValue(form, "content");
    const textLength = `${title}${content}`.trim().length;
    if (!title) {
      setFormError("请先填写新闻标题。");
      return;
    }
    if (textLength < 2) {
      setFormError("请输入需要核验的传言或新闻信息。");
      return;
    }
    clearMessages();
    onResetResult?.();
      onSubmit({
        title,
      content: content || title,
      hashtag: formValue(form, "hashtag"),
      platform: formValue(form, "platform") || "manual",
      pic_url: formValue(form, "pic_url"),
      comments: formValue(form, "comments")
        .split("\n")
        .map((item) => item.trim())
        .filter(Boolean),
      social_stats: {
        ...savedStats,
        ...extractedStats,
        comments_count: numericValue(form, "comments_count"),
        like_sum: numericValue(form, "like_sum"),
        repost_sum: numericValue(form, "repost_sum"),
        posts_count: numericValue(form, "posts_count"),
      },
    });
  }

  return (
    <form className="panel editor" onSubmit={handleSubmit}>
      <input name="social_stats_json" type="hidden" />
      <div className="panel-title">
        <div>
          <h1>证据核验式谣言识别系统</h1>
          <p>输入传言或新闻片段，系统会按历史谣言库、事件分类和权威来源证据进行风险评估。</p>
        </div>
      </div>

      <div className="input-tabs">
        <button className={inputMode === "url" ? "active" : ""} type="button" onClick={() => setInputMode("url")}>
          网页链接抓取
        </button>
        <button
          className={inputMode === "manual" ? "active" : ""}
          type="button"
          onClick={() => {
            setExtractedStats({});
            clearMessages();
            const hiddenStats = document.querySelector<HTMLInputElement>('input[name="social_stats_json"]');
            if (hiddenStats) {
              hiddenStats.value = "";
            }
            setInputMode("manual");
          }}
        >
          手动填写内容
        </button>
      </div>

      <section className={`input-section ${inputMode === "url" ? "active" : ""}`}>
        <label>
          网页 URL
          <div className="url-row">
            <input name="source_url" type="url" placeholder="https://example.com/news" />
            <button className="secondary-button" type="button" disabled={extracting} onClick={handleExtract}>
              {extracting ? <Loader2 className="spin" size={17} /> : <Globe2 size={17} />}
              {extracting ? "抓取中" : "抓取网页"}
            </button>
          </div>
        </label>
        <p className="input-help">系统会尝试提取网页标题和正文，提取成功后自动填入手动表单。</p>
      </section>
      {extractError ? <div className="error-box">{extractError}</div> : null}
      {extractNotice ? <div className="notice-box">{extractNotice}</div> : null}
      {formError ? <div className="error-box">{formError}</div> : null}

      <section className={`input-section ${inputMode === "manual" ? "active" : ""}`}>
        <label>
          标题
          <input name="title" required placeholder="例如：网传某地自来水含致癌物" />
        </label>

        <label>
          正文
          <textarea name="content" rows={7} placeholder="输入新闻正文或网传内容" />
        </label>

        <label>
          图片 URL
          <input name="pic_url" placeholder="可选：多模态模型使用" />
        </label>

        <div className="field-grid">
          <label>
            话题
            <input name="hashtag" placeholder="民生 / 科技 / 医疗" />
          </label>
          <label>
            平台
            <input name="platform" placeholder="manual" />
          </label>
        </div>

        <label>
          评论，每行一条
          <textarea name="comments" rows={5} placeholder={"是真的吗？求证\n感觉像假的\n官方辟谣了吗"} />
        </label>

        <div className="field-grid stats-grid">
          <label>
            评论数
            <input name="comments_count" type="number" min="0" defaultValue="0" />
          </label>
          <label>
            点赞数
            <input name="like_sum" type="number" min="0" defaultValue="0" />
          </label>
          <label>
            转发数
            <input name="repost_sum" type="number" min="0" defaultValue="0" />
          </label>
          <label>
            帖子数
            <input name="posts_count" type="number" min="0" defaultValue="0" />
          </label>
        </div>

        <button className="primary-button" disabled={loading} type="submit">
          {loading ? <Loader2 className="spin" size={18} /> : <Search size={18} />}
          {loading ? "检测中" : "开始检测"}
        </button>
      </section>
    </form>
  );
}
