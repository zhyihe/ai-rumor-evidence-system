const statusEl = document.querySelector("#status");
const predictBtn = document.querySelector("#predict");
const extractUrlBtn = document.querySelector("#extractUrl");
const urlModeTab = document.querySelector("#urlModeTab");
const manualModeTab = document.querySelector("#manualModeTab");
const urlInputSection = document.querySelector("#urlInputSection");
const manualInputSection = document.querySelector("#manualInputSection");
const refreshBtn = document.querySelector("#refresh");
const profileRefreshOverlayEl = document.querySelector("#profileRefreshOverlay");
const historyRefreshOverlayEl = document.querySelector("#historyRefreshOverlay");
const historyRefreshWrapEl = document.querySelector("#historyRefreshWrap");
const resultPanel = document.querySelector("#resultPanel");
const detectWorkspace = document.querySelector("#detectWorkspace");
const labelEl = document.querySelector("#label");
const realProbEl = document.querySelector("#realProb");
const fakeProbEl = document.querySelector("#fakeProb");
const realBarEl = document.querySelector("#realBar");
const fakeBarEl = document.querySelector("#fakeBar");
const checkpointEl = document.querySelector("#checkpoint");
const warningBoxEl = document.querySelector("#warningBox");
const searchSpreadBtn = document.querySelector("#searchSpread");
const spreadErrorEl = document.querySelector("#spreadError");
const spreadResultsEl = document.querySelector("#spreadResults");
const spreadModal = document.querySelector("#spreadModal");
const closeSpreadModalBtn = document.querySelector("#closeSpreadModal");
const spreadModalMetaEl = document.querySelector("#spreadModalMeta");
const spreadModalBodyEl = document.querySelector("#spreadModalBody");
const detectImagesBtn = document.querySelector("#detectImages");
const imageAiErrorEl = document.querySelector("#imageAiError");
const imageAiResultsEl = document.querySelector("#imageAiResults");
const imageDropZoneEl = document.querySelector("#imageDropZone");
const imageFileInputEl = document.querySelector("#imageFileInput");
const imagePreviewEl = document.querySelector("#imagePreview");
const imageAiModal = document.querySelector("#imageAiModal");
const closeImageAiModalBtn = document.querySelector("#closeImageAiModal");
const imageAiModalMetaEl = document.querySelector("#imageAiModalMeta");
const imageAiModalBodyEl = document.querySelector("#imageAiModalBody");
const detectTextAiBtn = document.querySelector("#detectTextAi");
const textAiErrorEl = document.querySelector("#textAiError");
const textAiResultsEl = document.querySelector("#textAiResults");
const textAiModal = document.querySelector("#textAiModal");
const closeTextAiModalBtn = document.querySelector("#closeTextAiModal");
const textAiModalMetaEl = document.querySelector("#textAiModalMeta");
const textAiModalBodyEl = document.querySelector("#textAiModalBody");
const historyBody = document.querySelector("#historyBody");
const totalCountEl = document.querySelector("#totalCount");
const fakeCountEl = document.querySelector("#fakeCount");
const realCountEl = document.querySelector("#realCount");
const categoryListEl = document.querySelector("#categoryList");
const rumorFeedTitleEl = document.querySelector("#rumorFeedTitle");
const rumorFeedMetaEl = document.querySelector("#rumorFeedMeta");
const rumorTrackEl = document.querySelector("#rumorTrack");
const pageSizeEl = document.querySelector("#pageSize");
const prevPageEl = document.querySelector("#prevPage");
const nextPageEl = document.querySelector("#nextPage");
const pageInfoEl = document.querySelector("#pageInfo");
const jumpFormEl = document.querySelector("#jumpForm");
const jumpPageEl = document.querySelector("#jumpPage");
const detailModal = document.querySelector("#detailModal");
const closeDetailBtn = document.querySelector("#closeDetail");
const detailLabelEl = document.querySelector("#detailLabel");
const detailTitleEl = document.querySelector("#detailTitle");
const detailMetaEl = document.querySelector("#detailMeta");
const detailContentEl = document.querySelector("#detailContent");
const toggleDetailContentBtn = document.querySelector("#toggleDetailContent");
const detailFieldsEl = document.querySelector("#detailFields");
const detailLinkEl = document.querySelector("#detailLink");
const landingCloudEl = document.querySelector("#landingCloud");
const landingMetaEl = document.querySelector("#landingMeta");
const enterHomeBtn = document.querySelector("#enterHome");
const loginFormEl = document.querySelector("#loginForm");
const loginAccountEl = document.querySelector("#loginAccount");
const loginCodeEl = document.querySelector("#loginCode");
const loginCodeFieldEl = document.querySelector("#loginCodeField");
const loginErrorEl = document.querySelector("#loginError");
const loginNoticeEl = document.querySelector("#loginNotice");
const sendLoginCodeBtn = document.querySelector("#sendLoginCode");
const authUserEl = document.querySelector("#authUser");
const logoutBtn = document.querySelector("#logoutBtn");
const backHomeFromLoginBtn = document.querySelector("#backHomeFromLogin");

let selectedCategory = "全部";
let currentPage = 1;
let currentPageSize = 10;
let totalPages = 1;
let currentRumorItems = [];
let currentUser = loadCurrentUser();
let latestExtractedStats = {};
let latestExtractedImages = [];
let selectedImageFile = null;
let latestSpreadRows = [];
let postLoginPage = "detect";
let lastPredictPayload = null;

function pct(value) {
  return `${Math.round(Number(value || 0) * 1000) / 10}%`;
}

function escapeHtml(value) {
  return String(value ?? "")
    .replaceAll("&", "&amp;")
    .replaceAll("<", "&lt;")
    .replaceAll(">", "&gt;")
    .replaceAll('"', "&quot;")
    .replaceAll("'", "&#39;");
}

function setStatus(text, className = "") {
  statusEl.textContent = text;
  statusEl.className = `status ${className}`.trim();
}

function loadCurrentUser() {
  try {
    const raw = localStorage.getItem("rumor_system_user");
    return raw ? JSON.parse(raw) : null;
  } catch {
    return null;
  }
}

function saveCurrentUser(user) {
  currentUser = user;
  if (user) {
    localStorage.setItem("rumor_system_user", JSON.stringify(user));
  } else {
    localStorage.removeItem("rumor_system_user");
  }
  renderAuthState();
}

function renderAuthState() {
  if (!authUserEl || !logoutBtn) {
    return;
  }
  if (currentUser?.account) {
    authUserEl.textContent = currentUser.account;
    logoutBtn.classList.remove("hidden");
  } else {
    authUserEl.textContent = "未登录";
    logoutBtn.classList.add("hidden");
  }
}

function isValidLoginAccount(value) {
  const account = String(value || "").trim();
  return isEmail(account) || isPhone(account);
}

function isEmail(value) {
  const account = String(value || "").trim();
  const email = /^[^\s@]+@[^\s@]+\.[^\s@]+$/;
  return email.test(account);
}

function isPhone(value) {
  const account = String(value || "").trim();
  const phone = /^1[3-9]\d{9}$/;
  return phone.test(account);
}

function showLoginError(message) {
  loginErrorEl.textContent = message;
  loginErrorEl.classList.toggle("hidden", !message);
}

function showLoginNotice(message) {
  loginNoticeEl.textContent = message;
  loginNoticeEl.classList.toggle("hidden", !message);
}

async function requestLoginCode() {
  const account = loginAccountEl.value.trim();
  showLoginError("");
  showLoginNotice("");
  if (!isEmail(account)) {
    if (isPhone(account)) {
      showLoginNotice("手机号当前作为本地 MVP 登录方式，无需邮箱验证码。");
      return;
    }
    showLoginError("请输入有效邮箱后再发送验证码。");
    return;
  }
  sendLoginCodeBtn.disabled = true;
  sendLoginCodeBtn.textContent = "发送中...";
  try {
    const result = await requestJson("/api/auth/request-code", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ account }),
    });
    loginCodeFieldEl.classList.remove("hidden");
    loginCodeEl.focus();
    const devHint = result.dev_code ? `开发模式验证码：${result.dev_code}` : "";
    showLoginNotice(result.sent ? "验证码已发送，请查收邮箱。" : `${result.warning || "邮件未发送。"} ${devHint}`.trim());
  } catch (error) {
    showLoginError(error.message);
  } finally {
    sendLoginCodeBtn.disabled = false;
    sendLoginCodeBtn.textContent = "发送验证码";
  }
}

async function verifyEmailLogin(account, code) {
  return requestJson("/api/auth/verify-code", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ account, code }),
  });
}

function fieldValue(id) {
  return document.querySelector(`#${id}`).value.trim();
}

function setFieldValue(id, value) {
  const field = document.querySelector(`#${id}`);
  if (field) {
    field.value = value ?? "";
  }
  if (id === "pic_url" && value) {
    selectedImageFile = null;
    renderImageUrlPreview(value);
  }
}

function numberValue(id) {
  return Number(document.querySelector(`#${id}`).value || 0);
}

function jsonValue(id) {
  const raw = fieldValue(id);
  if (!raw) {
    return {};
  }
  try {
    const data = JSON.parse(raw);
    return data && typeof data === "object" && !Array.isArray(data) ? data : {};
  } catch {
    return {};
  }
}

function getPayload() {
  const savedStats = jsonValue("social_stats_json");
  return {
    title: fieldValue("title"),
    content: fieldValue("content"),
    hashtag: fieldValue("hashtag"),
    platform: fieldValue("platform") || "manual",
    pic_url: fieldValue("pic_url"),
    user_account: currentUser?.account || "",
    comments: fieldValue("comments")
      .split("\n")
      .map((item) => item.trim())
      .filter(Boolean),
    social_stats: {
      ...savedStats,
      ...latestExtractedStats,
      comments_count: numberValue("comments_count"),
      like_sum: numberValue("like_sum"),
      repost_sum: numberValue("repost_sum"),
    },
  };
}

function clearResult() {
  resultPanel.classList.add("hidden");
  detectWorkspace.classList.add("single-column");
  labelEl.textContent = "-";
  labelEl.classList.remove("fake");
  realProbEl.textContent = "0%";
  fakeProbEl.textContent = "0%";
  realBarEl.style.width = "0%";
  fakeBarEl.style.width = "0%";
  checkpointEl.textContent = "";
  if (warningBoxEl) {
    warningBoxEl.classList.add("hidden");
    warningBoxEl.innerHTML = "";
  }
  if (spreadErrorEl) {
    spreadErrorEl.classList.add("hidden");
    spreadErrorEl.textContent = "";
  }
  if (spreadResultsEl) {
    spreadResultsEl.classList.add("hidden");
    spreadResultsEl.innerHTML = "";
  }
  if (imageAiErrorEl) {
    imageAiErrorEl.classList.add("hidden");
    imageAiErrorEl.textContent = "";
  }
  if (imageAiResultsEl) {
    imageAiResultsEl.classList.add("hidden");
    imageAiResultsEl.innerHTML = "";
  }
  if (textAiErrorEl) {
    textAiErrorEl.classList.add("hidden");
    textAiErrorEl.textContent = "";
  }
  if (textAiResultsEl) {
    textAiResultsEl.classList.add("hidden");
    textAiResultsEl.innerHTML = "";
  }
}

async function requestJson(url, options) {
  const response = await fetch(url, options);
  const data = await response.json().catch(() => ({}));
  if (!response.ok) {
    throw new Error(data.detail || `请求失败：${response.status}`);
  }
  return data;
}

function showPage(pageName) {
  if ((pageName === "detect" || pageName === "profile") && !currentUser) {
    postLoginPage = pageName;
    pageName = "login";
  }
  document.querySelectorAll(".tab").forEach((tab) => {
    tab.classList.toggle("active", tab.dataset.page === pageName);
  });
  document.querySelectorAll(".page").forEach((page) => {
    page.classList.remove("active");
  });
  document.querySelector(`#${pageName}Page`).classList.add("active");
}

function openDetectPage() {
  showPage(currentUser ? "detect" : "login");
}

function openHomeFromLanding(category = "全部") {
  showPage("home");
  currentPage = 1;
  loadRumorHome(category);
}

function showResult(result) {
  const real = result.probabilities["事实"] || 0;
  const fake = result.probabilities["谣言"] || 0;

  resultPanel.classList.remove("hidden");
  detectWorkspace.classList.remove("single-column");
  labelEl.textContent = result.prediction;
  labelEl.classList.toggle("fake", result.prediction === "谣言");
  realProbEl.textContent = pct(real);
  fakeProbEl.textContent = pct(fake);
  realBarEl.style.width = pct(real);
  fakeBarEl.style.width = pct(fake);
  if (warningBoxEl) {
    const warnings = Array.isArray(result.warnings) ? result.warnings : [];
    warningBoxEl.classList.toggle("hidden", warnings.length === 0);
    warningBoxEl.innerHTML = warnings.map((item) => `<p>${escapeHtml(item)}</p>`).join("");
  }
  checkpointEl.textContent = [
    `模型：${result.model}`,
    `耗时：${result.inference_ms ?? "-"} ms`,
    `输入：${result.input_chars ?? "-"} 字 / ${result.input_comments_count ?? 0} 条评论`,
    `Hash：${result.input_hash ?? "-"}`,
    `Checkpoint：${result.checkpoint}`,
  ].join("；");
}

function setInputMode(mode) {
  const isUrl = mode === "url";
  urlModeTab.classList.toggle("active", isUrl);
  manualModeTab.classList.toggle("active", !isUrl);
  urlInputSection.classList.toggle("active", isUrl);
  manualInputSection.classList.toggle("active", !isUrl);
}

async function predict() {
  const payload = getPayload();
  if (!payload.title) {
    setStatus("请输入标题", "bad");
    return;
  }

  predictBtn.disabled = true;
  clearResult();
  predictBtn.textContent = "检测中...";
  setStatus("模型推理中");

  try {
    const result = await requestJson("/api/predict", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(payload),
    });
    lastPredictPayload = payload;
    showResult(result);
    setStatus("检测完成", "ok");
    await loadHistory();
  } catch (error) {
    setStatus(error.message, "bad");
  } finally {
    predictBtn.disabled = false;
    predictBtn.textContent = "开始检测";
  }
}

async function searchSpread() {
  if (!lastPredictPayload) {
    setStatus("请先完成一次检测", "bad");
    return;
  }
  searchSpreadBtn.disabled = true;
  searchSpreadBtn.textContent = "查询中...";
  if (spreadErrorEl) {
    spreadErrorEl.classList.add("hidden");
    spreadErrorEl.textContent = "";
  }
  try {
    const data = await requestJson("/api/search-spread", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        title: lastPredictPayload.title,
        content: lastPredictPayload.content,
        limit: 10,
      }),
    });
    renderSpreadResults(data);
  } catch (error) {
    if (spreadErrorEl) {
      spreadErrorEl.classList.remove("hidden");
      spreadErrorEl.textContent = error.message || "传播查询失败，请稍后重试。";
    }
  } finally {
    searchSpreadBtn.disabled = false;
    searchSpreadBtn.textContent = "查询传播";
  }
}

async function detectImages() {
  if (selectedImageFile) {
    await detectUploadedImage(selectedImageFile);
    return;
  }
  const urls = [...latestExtractedImages];
  const manualUrl = fieldValue("pic_url");
  if (manualUrl) {
    urls.unshift(manualUrl);
  }
  const imageUrls = Array.from(new Set(urls.filter(Boolean)));
  if (!imageUrls.length) {
    imageAiErrorEl.classList.remove("hidden");
    imageAiErrorEl.textContent = "没有可检测的图片 URL。请先抓取包含图片的网页，或手动填写图片 URL。";
    return;
  }
  detectImagesBtn.disabled = true;
  detectImagesBtn.textContent = "检测中...";
  imageAiErrorEl.classList.add("hidden");
  imageAiErrorEl.textContent = "";
  try {
    const data = await requestJson("/api/detect-images", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ image_urls: imageUrls }),
    });
    renderImageAiResults(data);
  } catch (error) {
    imageAiErrorEl.classList.remove("hidden");
    imageAiErrorEl.textContent = error.message || "图片 AI 检测失败。";
  } finally {
    detectImagesBtn.disabled = false;
    detectImagesBtn.textContent = "检测图片 AI 风险";
  }
}

async function detectUploadedImage(file) {
  detectImagesBtn.disabled = true;
  detectImagesBtn.textContent = "检测中...";
  imageAiErrorEl.classList.add("hidden");
  imageAiErrorEl.textContent = "";
  try {
    const formData = new FormData();
    formData.append("file", file);
    const response = await fetch("/api/detect-image-upload", { method: "POST", body: formData });
    const data = await response.json().catch(() => ({}));
    if (!response.ok) {
      throw new Error(data.detail || `请求失败：${response.status}`);
    }
    renderImageAiResults(data);
  } catch (error) {
    imageAiErrorEl.classList.remove("hidden");
    imageAiErrorEl.textContent = error.message || "图片 AI 检测失败。";
  } finally {
    detectImagesBtn.disabled = false;
    detectImagesBtn.textContent = "检测图片 AI 风险";
  }
}

function renderImageAiResults(data) {
  const rows = Array.isArray(data.results) ? data.results : [];
  imageAiResultsEl.classList.remove("hidden");
  if (!rows.length) {
    imageAiResultsEl.innerHTML = '<p class="empty-note">未获得有效图片检测结果。</p>';
    imageAiModalMetaEl.textContent = "未获得有效图片检测结果。";
    imageAiModalBodyEl.innerHTML = '<p class="empty-note">未获得有效图片检测结果。</p>';
    openImageAiModal();
    return;
  }
  imageAiModalMetaEl.textContent = `${escapeHtml(data.summary || "图片检测完成")}，共检测 ${rows.length} 张图片。`;
  imageAiModalBodyEl.innerHTML = rows
    .map(
      (item, index) => `
        <a class="image-ai-modal-item" href="${escapeHtml(item.url)}" target="_blank" rel="noreferrer">
          <div class="image-ai-modal-media">
            ${isLikelyRemoteImage(item.url) ? `<img src="${escapeHtml(item.url)}" alt="待检测图片" loading="lazy" />` : `<span>${index + 1}</span>`}
          </div>
          <div>
            <strong>图片 ${index + 1}</strong>
            <div class="image-ai-modal-meta">
              <span>AI 生成概率 ${pct(item.ai_generated || 0)}</span>
              <span>真实图片概率 ${pct(item.real || 0)}</span>
              <span>${escapeHtml(item.status || "unknown")}</span>
            </div>
            ${item.error ? `<p class="image-ai-error">${escapeHtml(item.error)}</p>` : `<p>${riskSentence(item.ai_generated || 0)}</p>`}
            <small>${escapeHtml(item.url || "")}</small>
          </div>
        </a>
      `,
    )
    .join("");
  imageAiResultsEl.innerHTML = `
    <div class="image-ai-summary">
      <strong>${escapeHtml(data.summary || "图片检测完成")}</strong>
      <span>最高 AI 生成概率 ${pct(data.max_ai_generated || 0)}</span>
      <button id="openImageAiModal" class="secondary" type="button">查看图片检测窗口</button>
    </div>
  `;
  document.querySelector("#openImageAiModal")?.addEventListener("click", openImageAiModal);
  openImageAiModal();
}

function openImageAiModal() {
  imageAiModal?.classList.remove("hidden");
}

function closeImageAiModal() {
  imageAiModal?.classList.add("hidden");
}

function isLikelyRemoteImage(value) {
  return /^https?:\/\//i.test(String(value || ""));
}

function riskSentence(score) {
  const value = Number(score || 0);
  if (value >= 0.8) {
    return "该图片呈现较强 AI 生成特征，建议结合来源和上下文人工复核。";
  }
  if (value >= 0.5) {
    return "该图片存在一定 AI 生成风险，建议谨慎使用。";
  }
  return "暂未发现明显 AI 生成特征。";
}

async function detectTextAi() {
  const payload = getPayload();
  const text = `${payload.title}\n${payload.content}`.trim();
  if (text.length < 50) {
    textAiErrorEl.classList.remove("hidden");
    textAiErrorEl.textContent = "文本过短，建议至少输入 50 个字符后再检测。";
    return;
  }
  detectTextAiBtn.disabled = true;
  detectTextAiBtn.textContent = "检测中...";
  textAiErrorEl.classList.add("hidden");
  textAiErrorEl.textContent = "";
  try {
    const data = await requestJson("/api/detect-text-ai", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ title: payload.title, content: payload.content }),
    });
    renderTextAiResults(data);
  } catch (error) {
    textAiErrorEl.classList.remove("hidden");
    textAiErrorEl.textContent = error.message || "文本 AI 检测失败。";
  } finally {
    detectTextAiBtn.disabled = false;
    detectTextAiBtn.textContent = "检测文本 AI 风险";
  }
}

function renderTextAiResults(data) {
  const sentences = Array.isArray(data.sentences) ? data.sentences : [];
  textAiResultsEl.classList.remove("hidden");
  textAiModalMetaEl.textContent = `${escapeHtml(data.summary || "文本检测完成")}。`;
  textAiModalBodyEl.innerHTML = `
    <div class="text-ai-score-card">
      <strong>AI 生成概率 ${pct(data.ai_generated || 0)}</strong>
      <span>人工文本概率 ${pct(data.human || 0)}</span>
      <p>${textRiskSentence(data.ai_generated || 0)}</p>
    </div>
    ${
      sentences.length
        ? `<div class="text-ai-sentence-list">
            <h3>句子级风险</h3>
            ${sentences
              .map(
                (item, index) => `
                  <div class="text-ai-sentence">
                    <b>${index + 1}</b>
                    <div>
                      <strong>AI 概率 ${pct(item.score || 0)}</strong>
                      <p>${escapeHtml(item.sentence || "")}</p>
                    </div>
                  </div>
                `,
              )
              .join("")}
          </div>`
        : '<p class="empty-note">该 API 未返回句子级风险。</p>'
    }
  `;
  textAiResultsEl.innerHTML = `
    <div class="text-ai-summary">
      <strong>${escapeHtml(data.summary || "文本检测完成")}</strong>
      <span>AI 生成概率 ${pct(data.ai_generated || 0)}</span>
      <button id="openTextAiModal" class="secondary" type="button">查看文本检测窗口</button>
    </div>
  `;
  document.querySelector("#openTextAiModal")?.addEventListener("click", openTextAiModal);
  openTextAiModal();
}

function openTextAiModal() {
  textAiModal?.classList.remove("hidden");
}

function closeTextAiModal() {
  textAiModal?.classList.add("hidden");
}

function textRiskSentence(score) {
  const value = Number(score || 0);
  if (value >= 0.8) {
    return "该文本呈现较强 AI 生成特征。注意：这只表示写作风格风险，不代表内容一定虚假。";
  }
  if (value >= 0.5) {
    return "该文本存在一定 AI 生成风险，建议结合来源、发布时间和传播路径继续核查。";
  }
  return "暂未发现明显 AI 生成写作特征。";
}

function renderImageUrlPreview(url) {
  imagePreviewEl.classList.remove("hidden");
  imagePreviewEl.innerHTML = `
    <img src="${escapeHtml(url)}" alt="网页图片预览" />
    <div>
      <strong>已填入网页图片</strong>
      <span>${escapeHtml(url)}</span>
    </div>
  `;
  imageDropZoneEl.classList.add("has-file");
}

function selectImageFile(file) {
  if (!file) {
    return;
  }
  if (!file.type.startsWith("image/")) {
    imageAiErrorEl.classList.remove("hidden");
    imageAiErrorEl.textContent = "请上传图片文件。";
    return;
  }
  selectedImageFile = file;
  latestExtractedImages = [];
  setFieldValue("pic_url", "");
  imageAiErrorEl.classList.add("hidden");
  imageAiErrorEl.textContent = "";
  const objectUrl = URL.createObjectURL(file);
  imagePreviewEl.classList.remove("hidden");
  imagePreviewEl.innerHTML = `
    <img src="${objectUrl}" alt="已选择图片" />
    <div>
      <strong>${escapeHtml(file.name)}</strong>
      <span>${Math.round(file.size / 1024)} KB · 点击可重新选择</span>
    </div>
  `;
  imageDropZoneEl.classList.add("has-file");
}

function renderSpreadResults(data) {
  if (!spreadResultsEl || !spreadModalBodyEl) {
    return;
  }
  const rows = Array.isArray(data.results) ? data.results : [];
  spreadResultsEl.classList.remove("hidden");
  if (!rows.length) {
    spreadResultsEl.innerHTML = '<p class="empty-note">暂未检索到明显传播页面。</p>';
    spreadModalMetaEl.textContent = "暂未检索到明显传播页面。";
    spreadModalBodyEl.innerHTML = '<p class="empty-note">暂未检索到明显传播页面。</p>';
    openSpreadModal();
    return;
  }
  spreadModalMetaEl.textContent = `共检索到 ${rows.length} 条疑似传播页面，按相似度从高到低展示。`;
  latestSpreadRows = rows;
  spreadModalBodyEl.innerHTML = rows
    .map(
      (item, index) => `
        <a class="spread-modal-item" href="${escapeHtml(item.url)}" target="_blank" rel="noreferrer">
          <div class="spread-rank">${index + 1}</div>
          <div>
            <strong>${escapeHtml(item.title || "未命名页面")}</strong>
            <div class="spread-modal-meta">
              <span>${escapeHtml(item.platform || "未知平台")}</span>
              <span>相似度 ${pct(item.similarity || 0)}</span>
              ${item.publish_time ? `<span>${escapeHtml(item.publish_time)}</span>` : "<span>时间未知</span>"}
              ${item.source ? `<span>${escapeHtml(item.source)}</span>` : ""}
              ${item.crawlable ? "<span>可抓取</span>" : ""}
            </div>
            <p>${escapeHtml(item.snippet || "暂无摘要")}</p>
            <small>${escapeHtml(item.url || "")}</small>
          </div>
        </a>
      `,
    )
    .join("");
  spreadResultsEl.innerHTML = `
    <div class="spread-summary">
      <strong>已找到 ${rows.length} 条相似传播</strong>
      <button id="openSpreadModal" class="secondary" type="button">查看传播窗口</button>
    </div>
  `;
  document.querySelector("#openSpreadModal")?.addEventListener("click", openSpreadModal);
  renderSpreadPathControls(rows);
  openSpreadModal();
}

function openSpreadModal() {
  spreadModal?.classList.remove("hidden");
}

function closeSpreadModal() {
  spreadModal?.classList.add("hidden");
}

function renderSpreadPathControls(rows) {
  const existing = document.querySelector("#spreadPathPanel");
  existing?.remove();
  const panel = document.createElement("div");
  panel.id = "spreadPathPanel";
  panel.className = "spread-path-panel";
  panel.innerHTML = `
    <div class="spread-path-controls">
      <label>
        传播路径阈值
        <select id="spreadThreshold">
          <option value="0.8">相似度 ≥ 80%</option>
          <option value="0.6" selected>相似度 ≥ 60%</option>
          <option value="0.4">相似度 ≥ 40%</option>
          <option value="0.2">相似度 ≥ 20%</option>
        </select>
      </label>
      <button id="buildSpreadPath" class="secondary" type="button">生成传播路径</button>
    </div>
    <div id="spreadPathTimeline" class="spread-path-timeline hidden"></div>
  `;
  spreadModalBodyEl.before(panel);
  document.querySelector("#buildSpreadPath")?.addEventListener("click", () => {
    const threshold = Number(document.querySelector("#spreadThreshold")?.value || 0.6);
    renderSpreadTimeline(rows, threshold);
  });
}

function renderSpreadTimeline(rows, threshold) {
  const timelineEl = document.querySelector("#spreadPathTimeline");
  if (!timelineEl) {
    return;
  }
  const filtered = rows
    .filter((item) => Number(item.similarity || 0) >= threshold)
    .sort((a, b) => {
      const left = Number(a.publish_ts || 0) || Number.MAX_SAFE_INTEGER;
      const right = Number(b.publish_ts || 0) || Number.MAX_SAFE_INTEGER;
      return left - right;
    });
  timelineEl.classList.remove("hidden");
  if (!filtered.length) {
    timelineEl.innerHTML = `<p class="empty-note">没有相似度达到 ${pct(threshold)} 的传播页面。</p>`;
    return;
  }
  timelineEl.innerHTML = `
    <div class="spread-path-title">
      <strong>初步传播路径</strong>
      <span>${filtered.length} 个节点 · 阈值 ${pct(threshold)}</span>
    </div>
    ${filtered
      .map(
        (item, index) => `
          <a class="spread-path-node" href="${escapeHtml(item.url)}" target="_blank" rel="noreferrer">
            <div class="spread-path-index">${index + 1}</div>
            <div>
              <strong>${escapeHtml(item.publish_time || "时间未知")} · ${escapeHtml(item.platform || "未知平台")}</strong>
              <span>相似度 ${pct(item.similarity || 0)} · ${escapeHtml(item.source || "search")}</span>
              <p>${escapeHtml(item.title || "未命名页面")}</p>
            </div>
          </a>
        `,
      )
      .join("")}
  `;
}

async function extractSourceUrl() {
  const url = fieldValue("source_url");
  if (!url) {
    setStatus("请输入网页 URL", "bad");
    return;
  }
  clearResult();
  extractUrlBtn.disabled = true;
  extractUrlBtn.textContent = "抓取中...";
  setStatus("正在抓取网页");
  try {
    const page = await requestJson("/api/extract-url", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ url }),
    });
    const payload = page.model_payload || page;
    latestExtractedImages = Array.isArray(payload.image_urls)
      ? payload.image_urls
      : Array.isArray(page.images)
        ? page.images
        : [];
    const stats = payload.social_stats || {};
    latestExtractedStats = { ...stats };
    setFieldValue("social_stats_json", JSON.stringify(stats));
    setFieldValue("title", payload.title || "");
    setFieldValue("content", payload.content || "");
    setFieldValue("pic_url", payload.pic_url || latestExtractedImages[0] || "");
    setFieldValue("hashtag", payload.hashtag || "");
    setFieldValue("platform", payload.platform || page.site || "web");
    setFieldValue("comments", Array.isArray(payload.comments) ? payload.comments.join("\n") : "");
    setFieldValue("comments_count", stats.comments_count || 0);
    setFieldValue("like_sum", stats.like_sum || 0);
    setFieldValue("repost_sum", stats.repost_sum || 0);
    setInputMode("manual");
    setStatus("网页内容已填充", "ok");
  } catch (error) {
    latestExtractedStats = {};
    latestExtractedImages = [];
    setFieldValue("social_stats_json", "");
    setInputMode("manual");
    setStatus(error.message || "抓取失败，请尝试手动输入内容。", "bad");
  } finally {
    extractUrlBtn.disabled = false;
    extractUrlBtn.textContent = "抓取网页";
  }
}

async function checkHealth() {
  try {
    const health = await requestJson("/health");
    if (health.checkpoint_exists) {
      setStatus(health.model_loaded ? "模型已加载" : "服务就绪", "ok");
    } else {
      setStatus("缺少模型文件", "bad");
    }
  } catch {
    setStatus("服务未启动", "bad");
  }
}

async function loadHistory() {
  const showRefresh = Boolean(refreshBtn && document.querySelector("#profilePage")?.classList.contains("active"));
  if (showRefresh) {
    refreshBtn.disabled = true;
    refreshBtn.textContent = "刷新中...";
    profileRefreshOverlayEl?.classList.remove("hidden");
    historyRefreshOverlayEl?.classList.remove("hidden");
    document.querySelector(".profile-grid")?.classList.add("is-refreshing");
    historyRefreshWrapEl?.classList.add("is-refreshing");
  }
  try {
    if (!currentUser?.account) {
      historyBody.innerHTML = '<tr><td colspan="5">登录后查看个人检测记录</td></tr>';
      totalCountEl.textContent = "0";
      fakeCountEl.textContent = "0";
      realCountEl.textContent = "0";
      return;
    }
    const params = new URLSearchParams({ limit: "30", account: currentUser.account });
    const rows = await requestJson(`/api/history?${params.toString()}`);
    historyBody.innerHTML = "";
    totalCountEl.textContent = String(rows.length);
    fakeCountEl.textContent = String(rows.filter((row) => row.prediction === "谣言").length);
    realCountEl.textContent = String(rows.filter((row) => row.prediction === "事实").length);

    if (!rows.length) {
      historyBody.innerHTML = '<tr><td colspan="5">暂无检测记录</td></tr>';
      return;
    }

    for (const row of rows) {
      const tr = document.createElement("tr");
      tr.innerHTML = `
        <td>${escapeHtml(row.created_at || "")}</td>
        <td>${escapeHtml(row.title || "")}</td>
        <td>${escapeHtml(row.prediction || "")}</td>
        <td>${pct(row.real_probability)}</td>
        <td>${pct(row.fake_probability)}</td>
      `;
      historyBody.appendChild(tr);
    }
  } catch (error) {
    historyBody.innerHTML = `<tr><td colspan="5">${escapeHtml(error.message)}</td></tr>`;
  } finally {
    if (showRefresh) {
      refreshBtn.disabled = false;
      refreshBtn.textContent = "刷新";
      profileRefreshOverlayEl?.classList.add("hidden");
      historyRefreshOverlayEl?.classList.add("hidden");
      document.querySelector(".profile-grid")?.classList.remove("is-refreshing");
      historyRefreshWrapEl?.classList.remove("is-refreshing");
    }
  }
}

async function loadLandingRumors() {
  try {
    const items = await requestJson("/api/trending-rumors?limit=9");
    renderLandingRumors(items);
  } catch (error) {
    landingCloudEl.innerHTML = `<button class="landing-rumor">${escapeHtml(error.message)}</button>`;
    landingMetaEl.textContent = "加载失败";
  }
}

function renderLandingRumors(items) {
  const displayItems = items.slice(0, 9);
  if (!displayItems.length) {
    landingCloudEl.innerHTML = '<button class="landing-rumor">暂无高频谣言样本</button>';
    landingMetaEl.textContent = "暂无数据";
    return;
  }
  landingMetaEl.textContent = `${displayItems.length} 条重点谣言样本`;
  landingCloudEl.innerHTML = displayItems
    .map((item, index) => {
      const slot = index % 9;
      const delay = -index * 4;
      return `
        <button class="landing-rumor slot-${slot}" style="--delay:${delay}s;" data-category="${escapeHtml(item.hashtag || "全部")}" type="button">
          <span>${escapeHtml(item.hashtag || "综合热议")}</span>
          <strong>${escapeHtml(item.title || item.content || "未命名谣言")}</strong>
          <small>${escapeHtml(item.platform || "未知平台")} · ${escapeHtml(item.publish_time || "")}</small>
        </button>
      `;
    })
    .join("");
  landingCloudEl.querySelectorAll(".landing-rumor").forEach((item) => {
    item.addEventListener("click", () => openHomeFromLanding(item.dataset.category || "全部"));
  });
}

function rumorUrl(category) {
  const params = new URLSearchParams({
    limit: String(currentPageSize),
    page: String(currentPage),
  });
  if (category !== "全部") {
    params.set("category", category);
  }
  return `/api/rumors?${params.toString()}`;
}

async function loadRumorHome(category = selectedCategory) {
  try {
    const [categories, rumors] = await Promise.all([
      requestJson("/api/rumor-categories"),
      requestJson(rumorUrl(category)),
    ]);
    selectedCategory = category;
    renderCategories(categories);
    renderRumors(rumors);
  } catch (error) {
    rumorTrackEl.innerHTML = `<article class="rumor-card">${escapeHtml(error.message)}</article>`;
  }
}

function renderCategories(categories) {
  categoryListEl.innerHTML = categories
    .map(
      (category) => `
        <button class="${category.name === selectedCategory ? "active" : ""}" data-category="${escapeHtml(category.name)}" type="button">
          <span>${escapeHtml(category.name)}</span>
          <strong>${category.count}</strong>
        </button>
      `,
    )
    .join("");
  categoryListEl.querySelectorAll("button").forEach((button) => {
    button.addEventListener("click", () => {
      currentPage = 1;
      loadRumorHome(button.dataset.category);
    });
  });
}

function renderRumors(rumors) {
  const items = rumors.items || [];
  currentRumorItems = items;
  currentPage = rumors.page || 1;
  totalPages = rumors.total_pages || 1;
  rumorFeedTitleEl.textContent = `${selectedCategory} 核查信息流`;
  rumorFeedMetaEl.textContent = `共 ${rumors.total || 0} 条，当前第 ${currentPage} / ${totalPages} 页。`;
  pageInfoEl.textContent = `${currentPage} / ${totalPages}`;
  jumpPageEl.value = String(currentPage);
  jumpPageEl.max = String(totalPages);
  prevPageEl.disabled = currentPage <= 1;
  nextPageEl.disabled = currentPage >= totalPages;

  if (!items.length) {
    rumorTrackEl.innerHTML = '<article class="rumor-card">当前分类暂无谣言样本</article>';
    return;
  }

  rumorTrackEl.innerHTML = items
    .map((rumor, index) => {
      const url = String(rumor.url || "").trim();
      const hasUrl = /^https?:\/\//i.test(url);
      return `
        <article class="rumor-card clickable" data-rumor-index="${index}" tabindex="0">
          <div>
            <span>${escapeHtml(rumor.hashtag)}</span>
            <small>${escapeHtml(rumor.platform || "未知平台")}</small>
          </div>
          <b class="label-badge ${labelClass(rumor.label)}">${escapeHtml(rumor.label || "未知")}</b>
          <h3>${escapeHtml(rumor.title)}</h3>
          <p>${escapeHtml(rumor.content || "暂无正文摘要")}</p>
          ${hasUrl ? `<a class="source-link" href="${escapeHtml(url)}" target="_blank" rel="noreferrer">访问来源</a>` : ""}
        </article>
      `;
    })
    .join("");
  rumorTrackEl.querySelectorAll(".rumor-card").forEach((card) => {
    card.addEventListener("click", () => openDetail(Number(card.dataset.rumorIndex)));
    card.addEventListener("keydown", (event) => {
      if (event.key === "Enter") {
        openDetail(Number(card.dataset.rumorIndex));
      }
    });
  });
  rumorTrackEl.querySelectorAll(".source-link").forEach((link) => {
    link.addEventListener("click", (event) => event.stopPropagation());
  });
}

function openDetail(index) {
  const item = currentRumorItems[index];
  if (!item) {
    return;
  }
  const url = String(item.url || "").trim();
  detailLabelEl.textContent = item.label || "未知";
  detailLabelEl.className = `label-badge ${labelClass(item.label)}`;
  detailTitleEl.textContent = item.title || "未命名信息";
  detailMetaEl.textContent = `${item.hashtag || "综合热议"} · ${item.platform || "未知平台"}${item.publish_time ? " · " + item.publish_time : ""}`;
  const content = item.content || "暂无正文内容。";
  const looksTruncated = /(\.\.\.|…)\s*$/.test(content.trim());
  const canToggle = content.length > 120 || looksTruncated;
  detailContentEl.textContent = content;
  detailContentEl.className = `detail-content ${canToggle ? "collapsed" : "expanded"}`;
  toggleDetailContentBtn.classList.toggle("hidden", !canToggle);
  toggleDetailContentBtn.textContent = "展开全文";
  detailFieldsEl.innerHTML = detailRows(item)
    .map(
      ([name, value]) => `
        <div>
          <strong>${escapeHtml(name)}</strong>
          <span>${escapeHtml(value || "无")}</span>
        </div>
      `,
    )
    .join("");
  if (/^https?:\/\//i.test(url)) {
    detailLinkEl.href = url;
    detailLinkEl.classList.remove("hidden");
  } else {
    detailLinkEl.removeAttribute("href");
    detailLinkEl.classList.add("hidden");
  }
  detailModal.classList.remove("hidden");
}

function detailRows(item) {
  return [
    ["核查标签", item.label],
    ["分类", item.hashtag],
    ["平台", item.platform],
    ["发布时间", item.publish_time],
    ["标题", item.title],
    ["来源 URL", item.url],
  ];
}

function closeDetail() {
  detailModal.classList.add("hidden");
}

function labelClass(label) {
  if (label === "事实") {
    return "real";
  }
  if (label === "谣言") {
    return "fake";
  }
  return "unknown";
}

document.querySelectorAll(".tab").forEach((tab) => {
  tab.addEventListener("click", () => showPage(tab.dataset.page));
});
document.querySelectorAll("[data-open-detect]").forEach((button) => {
  button.addEventListener("click", openDetectPage);
});
enterHomeBtn.addEventListener("click", () => openHomeFromLanding("全部"));
loginFormEl.addEventListener("submit", (event) => {
  event.preventDefault();
  const account = loginAccountEl.value.trim();
  if (!isValidLoginAccount(account)) {
    showLoginError("请输入有效的邮箱或中国大陆手机号。");
    return;
  }
  if (isPhone(account)) {
    saveCurrentUser({ account, loginAt: new Date().toISOString(), method: "phone-local" });
    showLoginError("");
    showLoginNotice("");
    loadHistory();
    showPage(postLoginPage);
    return;
  }
  const code = loginCodeEl.value.trim();
  if (!code) {
    showLoginError("请输入邮箱验证码。");
    loginCodeFieldEl.classList.remove("hidden");
    return;
  }
  loginFormEl.querySelector('button[type="submit"]').disabled = true;
  verifyEmailLogin(account, code)
    .then((result) => {
      saveCurrentUser({ account: result.account, loginAt: result.login_at, method: "email-code" });
      showLoginError("");
      showLoginNotice("");
      loginCodeEl.value = "";
      loadHistory();
      showPage(postLoginPage);
    })
    .catch((error) => showLoginError(error.message))
    .finally(() => {
      loginFormEl.querySelector('button[type="submit"]').disabled = false;
    });
});
sendLoginCodeBtn.addEventListener("click", requestLoginCode);
backHomeFromLoginBtn.addEventListener("click", () => showPage("home"));
logoutBtn.addEventListener("click", () => {
  saveCurrentUser(null);
  loadHistory();
  showPage("home");
});
urlModeTab.addEventListener("click", () => setInputMode("url"));
manualModeTab.addEventListener("click", () => {
  latestExtractedStats = {};
  latestExtractedImages = [];
  selectedImageFile = null;
  setFieldValue("social_stats_json", "");
  setInputMode("manual");
});
predictBtn.addEventListener("click", predict);
searchSpreadBtn.addEventListener("click", searchSpread);
detectImagesBtn.addEventListener("click", detectImages);
detectTextAiBtn.addEventListener("click", detectTextAi);
imageDropZoneEl.addEventListener("click", () => imageFileInputEl.click());
imageDropZoneEl.addEventListener("keydown", (event) => {
  if (event.key === "Enter" || event.key === " ") {
    event.preventDefault();
    imageFileInputEl.click();
  }
});
imageDropZoneEl.addEventListener("dragover", (event) => {
  event.preventDefault();
  imageDropZoneEl.classList.add("dragging");
});
imageDropZoneEl.addEventListener("dragleave", () => imageDropZoneEl.classList.remove("dragging"));
imageDropZoneEl.addEventListener("drop", (event) => {
  event.preventDefault();
  imageDropZoneEl.classList.remove("dragging");
  selectImageFile(event.dataTransfer?.files?.[0]);
});
imageFileInputEl.addEventListener("change", () => selectImageFile(imageFileInputEl.files?.[0]));
document.querySelector("#pic_url").addEventListener("input", (event) => {
  const value = event.target.value.trim();
  if (value) {
    selectedImageFile = null;
    latestExtractedImages = [value];
    renderImageUrlPreview(value);
  }
});
extractUrlBtn.addEventListener("click", extractSourceUrl);
refreshBtn.addEventListener("click", loadHistory);
pageSizeEl.addEventListener("change", () => {
  currentPageSize = Number(pageSizeEl.value);
  currentPage = 1;
  loadRumorHome(selectedCategory);
});
prevPageEl.addEventListener("click", () => {
  currentPage = Math.max(1, currentPage - 1);
  loadRumorHome(selectedCategory);
});
nextPageEl.addEventListener("click", () => {
  currentPage = Math.min(totalPages, currentPage + 1);
  loadRumorHome(selectedCategory);
});
jumpFormEl.addEventListener("submit", (event) => {
  event.preventDefault();
  const page = Number(jumpPageEl.value);
  if (Number.isFinite(page)) {
    currentPage = Math.min(Math.max(1, page), totalPages);
    loadRumorHome(selectedCategory);
  }
});
closeDetailBtn.addEventListener("click", closeDetail);
toggleDetailContentBtn.addEventListener("click", () => {
  const expanded = detailContentEl.classList.toggle("expanded");
  detailContentEl.classList.toggle("collapsed", !expanded);
  toggleDetailContentBtn.textContent = expanded ? "收起全文" : "展开全文";
});
detailModal.addEventListener("click", (event) => {
  if (event.target === detailModal) {
    closeDetail();
  }
});
closeSpreadModalBtn.addEventListener("click", closeSpreadModal);
spreadModal.addEventListener("click", (event) => {
  if (event.target === spreadModal) {
    closeSpreadModal();
  }
});
closeImageAiModalBtn.addEventListener("click", closeImageAiModal);
imageAiModal.addEventListener("click", (event) => {
  if (event.target === imageAiModal) {
    closeImageAiModal();
  }
});
closeTextAiModalBtn.addEventListener("click", closeTextAiModal);
textAiModal.addEventListener("click", (event) => {
  if (event.target === textAiModal) {
    closeTextAiModal();
  }
});

showPage("landing");
checkHealth();
renderAuthState();
loadHistory();
loadRumorHome();
loadLandingRumors();
