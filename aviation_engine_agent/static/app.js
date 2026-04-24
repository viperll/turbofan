const initialStateNode = document.getElementById("initial-state");
const initialState = initialStateNode ? JSON.parse(initialStateNode.textContent) : {};
const authStateNode = document.getElementById("auth-state");
const initialAuthState = authStateNode ? JSON.parse(authStateNode.textContent) : {
  enabled: false,
  authenticated: true,
  username: "",
  registration_open: false,
  user_count: 0,
};
const HISTORY_STORAGE_PREFIX = "aviation_engine_agent_history_v5";

const SOURCE_LABELS = {
  local_pdf: "本地手册",
  reference_library: "扩展参考库",
  external_literature: "外部文献",
  memory: "会话记忆",
};

const SCOPE_LABELS = {
  local_manuals: "本地手册",
  reference_library: "扩展参考库",
  external_literature: "外部文献",
  session_memory: "会话记忆",
  engineering_priors: "工程经验",
};

const state = {
  conversationSummary: "",
  conversationId: "",
  lastEnvelope: null,
  lastRun: null,
  allSelected: false,
  pollingJobs: new Set(),
  history: [],
  currentEvidence: [],
  activeTab: "overview",
  auth: initialAuthState,
  authMode: "login",
};

const els = {
  authPanel: document.getElementById("auth-panel"),
  protectedShell: document.getElementById("protected-shell"),
  authHeading: document.getElementById("auth-heading"),
  authSummary: document.getElementById("auth-summary"),
  authUserChip: document.getElementById("auth-user-chip"),
  authModeChip: document.getElementById("auth-mode-chip"),
  authFeedback: document.getElementById("auth-feedback"),
  authLoginTab: document.getElementById("auth-login-tab"),
  authRegisterTab: document.getElementById("auth-register-tab"),
  loginForm: document.getElementById("login-form"),
  registerForm: document.getElementById("register-form"),
  loginUsernameInput: document.getElementById("login-username-input"),
  loginPasswordInput: document.getElementById("login-password-input"),
  registerUsernameInput: document.getElementById("register-username-input"),
  registerPasswordInput: document.getElementById("register-password-input"),
  registerConfirmInput: document.getElementById("register-confirm-input"),
  logoutBtn: document.getElementById("logout-btn"),
  questionInput: document.getElementById("question-input"),
  summaryInput: document.getElementById("summary-input"),
  conversationIdInput: document.getElementById("conversation-id-input"),
  memoryToggle: document.getElementById("memory-toggle"),
  externalToggle: document.getElementById("external-toggle"),
  priorToggle: document.getElementById("prior-toggle"),
  expandBtn: document.getElementById("expand-btn"),
  askBtn: document.getElementById("ask-btn"),
  resetSummaryBtn: document.getElementById("reset-summary-btn"),
  newConversationBtn: document.getElementById("new-conversation-btn"),
  requestHint: document.getElementById("request-hint"),
  normalizedQuestion: document.getElementById("normalized-question"),
  questionProfile: document.getElementById("question-profile"),
  profileDuplicate: document.getElementById("profile-duplicate"),
  runOverview: document.getElementById("run-overview"),
  termStrip: document.getElementById("term-strip"),
  answerOutput: document.getElementById("answer-output"),
  answerMode: document.getElementById("answer-mode"),
  answerMeta: document.getElementById("answer-meta"),
  evidenceList: document.getElementById("evidence-list"),
  evidenceCount: document.getElementById("evidence-count"),
  envelopeOutput: document.getElementById("envelope-output"),
  pdfCount: document.getElementById("pdf-count"),
  pageCount: document.getElementById("page-count"),
  chunkCount: document.getElementById("chunk-count"),
  memoryTurnCount: document.getElementById("memory-turn-count"),
  memoryConversationCount: document.getElementById("memory-conversation-count"),
  referenceDocCount: document.getElementById("reference-doc-count"),
  remoteProviderStatus: document.getElementById("remote-provider-status"),
  llmStatus: document.getElementById("llm-status"),
  sourceScopeBox: document.getElementById("source-scope-box"),
  sourcePolicyBox: document.getElementById("source-policy-box"),
  matchInput: document.getElementById("match-input"),
  maxPagesInput: document.getElementById("max-pages-input"),
  pdfLimitInput: document.getElementById("pdf-limit-input"),
  forceInput: document.getElementById("force-input"),
  startIndexBtn: document.getElementById("start-index-btn"),
  refreshStatusBtn: document.getElementById("refresh-status-btn"),
  pdfList: document.getElementById("pdf-list"),
  togglePdfsBtn: document.getElementById("toggle-pdfs-btn"),
  jobList: document.getElementById("job-list"),
  jobCount: document.getElementById("job-count"),
  copyQuestionBtn: document.getElementById("copy-question-btn"),
  copyAnswerBtn: document.getElementById("copy-answer-btn"),
  copyEnvelopeBtn: document.getElementById("copy-envelope-btn"),
  exportJsonBtn: document.getElementById("export-json-btn"),
  exportMarkdownBtn: document.getElementById("export-markdown-btn"),
  exportHistoryBtn: document.getElementById("export-history-btn"),
  clearHistoryBtn: document.getElementById("clear-history-btn"),
  historyList: document.getElementById("history-list"),
  sourceFilter: document.getElementById("source-filter"),
  evidenceFilter: document.getElementById("evidence-filter"),
  tabButtons: Array.from(document.querySelectorAll(".tab-btn")),
  panes: Array.from(document.querySelectorAll(".result-pane")),
};

function setHint(message) {
  els.requestHint.textContent = message;
}

function isAuthenticated() {
  return !state.auth.enabled || Boolean(state.auth.authenticated);
}

function historyStorageKey() {
  if (state.auth.enabled && !isAuthenticated()) {
    return null;
  }
  const scope = state.auth.username ? state.auth.username.toLowerCase() : "default";
  return `${HISTORY_STORAGE_PREFIX}:${scope}`;
}

function parseNumber(value) {
  if (!value) {
    return null;
  }
  const parsed = Number(value);
  return Number.isFinite(parsed) && parsed > 0 ? parsed : null;
}

function selectedPdfs() {
  const checked = [];
  document.querySelectorAll(".pdf-check").forEach((node) => {
    if (node.checked) {
      checked.push(node.value);
    }
  });
  return checked;
}

function loadHistory() {
  const storageKey = historyStorageKey();
  if (!storageKey) {
    state.history = [];
    return;
  }
  try {
    const raw = window.localStorage.getItem(storageKey);
    state.history = raw ? JSON.parse(raw) : [];
  } catch (_error) {
    state.history = [];
  }
}

function saveHistory() {
  const storageKey = historyStorageKey();
  if (!storageKey) {
    return;
  }
  window.localStorage.setItem(storageKey, JSON.stringify(state.history));
}

function setActiveTab(tabName) {
  state.activeTab = tabName;
  els.tabButtons.forEach((button) => {
    button.classList.toggle("is-active", button.dataset.tab === tabName);
  });
  els.panes.forEach((pane) => {
    pane.classList.toggle("is-active", pane.dataset.pane === tabName);
  });
}

function setAuthFeedback(message) {
  els.authFeedback.textContent = message;
}

function switchAuthMode(mode) {
  const normalizedMode = mode === "register" ? "register" : "login";
  state.authMode = normalizedMode;
  const showRegister = normalizedMode === "register";
  els.loginForm.hidden = showRegister;
  els.registerForm.hidden = !showRegister;
  els.authLoginTab.classList.toggle("is-active", normalizedMode === "login");
  els.authRegisterTab.classList.toggle("is-active", normalizedMode === "register");
}

function renderAuthState() {
  const authenticated = isAuthenticated();
  if (state.auth.enabled) {
    els.authPanel.dataset.authenticated = authenticated ? "true" : "false";
    els.authPanel.hidden = false;
    els.protectedShell.classList.toggle("is-locked", !authenticated);
  } else {
    els.authPanel.hidden = true;
    els.protectedShell.classList.remove("is-locked");
    return;
  }

  els.authRegisterTab.hidden = !state.auth.registration_open;
  els.logoutBtn.hidden = !authenticated;

  if (authenticated) {
    els.authHeading.textContent = "已登录";
    els.authSummary.textContent = `当前账户 ${state.auth.username} 已通过认证，可以继续使用问答、索引和状态面板。`;
    els.authUserChip.textContent = state.auth.username || "已登录";
    els.authModeChip.textContent = "访问已开放";
    setAuthFeedback("登录状态有效。页面能力已解锁。");
    switchAuthMode("login");
  } else {
    els.authHeading.textContent = "登录后使用";
    els.authSummary.textContent = state.auth.registration_open
      ? "先注册账户，再通过密码登录进入这个页面。"
      : "当前注册已关闭，请使用已有账户登录。";
    els.authUserChip.textContent = state.auth.user_count > 0 ? `已有 ${state.auth.user_count} 个账户` : "还没有账户";
    els.authModeChip.textContent = state.auth.registration_open ? "可注册" : "仅可登录";
    setAuthFeedback("请先登录后再访问问答与索引接口。");
    switchAuthMode(state.auth.registration_open ? state.authMode : "login");
  }
}

function sourceKindLabel(kind) {
  return SOURCE_LABELS[kind] || kind || "未知来源";
}

function scopeLabel(scope) {
  return SCOPE_LABELS[scope] || scope || "未指定";
}

function renderStatus(status) {
  const manifest = status.manifest || {};
  const files = status.pdf_files || [];
  const memory = status.memory || {};
  const referenceLibrary = status.reference_library || {};
  const remoteReferences = status.remote_references || {};
  const remoteProviders = remoteReferences.providers || [];

  els.pdfCount.textContent = String(status.pdf_count || files.length || 0);
  els.pageCount.textContent = String(manifest.total_pages_processed || 0);
  els.chunkCount.textContent = String(manifest.total_chunks || 0);
  els.memoryTurnCount.textContent = String(memory.turn_count || 0);
  els.memoryConversationCount.textContent = memory.enabled
    ? `${memory.conversation_count || 0} 个会话`
    : "记忆功能未启用";
  els.referenceDocCount.textContent = String(referenceLibrary.file_count || 0);
  if (remoteReferences.enabled) {
    const providerLabel = remoteProviders.length ? remoteProviders.join(" / ") : "已启用";
    const chunkCount = Number(referenceLibrary.chunk_count || 0);
    els.remoteProviderStatus.textContent = `外部参考已启用: ${providerLabel} · 参考切片 ${chunkCount}`;
  } else {
    els.remoteProviderStatus.textContent = "外部参考未启用";
  }

  if (status.llm_enabled) {
    els.llmStatus.textContent = "LLM 已连接";
    els.llmStatus.classList.add("is-online");
    els.llmStatus.classList.remove("is-offline");
  } else {
    els.llmStatus.textContent = "LLM 未配置，当前返回离线提示词预览";
    els.llmStatus.classList.add("is-offline");
    els.llmStatus.classList.remove("is-online");
  }

  renderPdfList(files);
  renderJobs(status.jobs || []);
}

function renderPdfList(files) {
  if (!files.length) {
    els.pdfList.innerHTML = '<div class="empty-box">当前目录下没有可索引的 PDF。</div>';
    return;
  }
  const existing = new Set(selectedPdfs());
  els.pdfList.innerHTML = files.map((file) => `
    <label class="pdf-item">
      <input class="pdf-check" type="checkbox" value="${escapeHtml(file)}" ${existing.has(file) || state.allSelected ? "checked" : ""}>
      <div>
        <strong>${escapeHtml(file)}</strong>
        <span>会按当前索引参数加入后台任务。</span>
      </div>
    </label>
  `).join("");
}

function renderAskResult(payload, options = {}) {
  const appendToHistory = options.appendToHistory !== false;
  state.lastRun = payload;
  state.lastEnvelope = payload.context_envelope || null;
  state.currentEvidence = payload.evidence || [];
  state.conversationSummary = payload.conversation_summary || "";
  state.conversationId = payload.conversation_id || state.conversationId || "";

  els.summaryInput.value = state.conversationSummary;
  els.conversationIdInput.value = state.conversationId;

  const questionProfileHtml = renderQuestionProfile(payload.normalized_question);
  els.normalizedQuestion.textContent = payload.normalized_question.completed_question || "";
  els.normalizedQuestion.classList.remove("empty");
  els.questionProfile.innerHTML = questionProfileHtml;
  els.questionProfile.classList.remove("empty");
  els.profileDuplicate.innerHTML = questionProfileHtml;
  els.profileDuplicate.classList.remove("empty-box");

  els.answerOutput.innerHTML = renderStructuredAnswer(payload.answer || "");
  els.answerOutput.classList.remove("empty");
  els.answerMode.textContent = payload.llm_used ? "LLM 实时回答" : "离线提示词预览";
  els.answerMeta.textContent = buildAnswerMeta(payload);
  els.envelopeOutput.textContent = JSON.stringify(payload.context_envelope || {}, null, 2);
  els.envelopeOutput.classList.remove("empty");

  renderRunOverview(payload);
  renderTermStrip(payload.normalized_question.key_terms || []);
  updateEvidenceFilters(payload.evidence || []);
  renderEvidence(payload.evidence || [], payload.normalized_question.key_terms || []);
  renderSourcePolicy(payload.context_envelope || null);
  setActiveTab("answer");

  if (appendToHistory) {
    appendHistoryItem(payload);
  }
}

function renderExpandResult(payload) {
  const placeholderAnswer = "仅完成问题补全，未执行检索与问答。";
  state.lastRun = {
    normalized_question: payload,
    answer: placeholderAnswer,
    evidence: [],
    context_envelope: null,
    conversation_summary: els.summaryInput.value.trim(),
    conversation_id: els.conversationIdInput.value.trim(),
    llm_used: false,
    memory_written: false,
  };
  state.lastEnvelope = null;
  state.currentEvidence = [];
  state.conversationSummary = els.summaryInput.value.trim();
  state.conversationId = els.conversationIdInput.value.trim();

  const questionProfileHtml = renderQuestionProfile(payload);
  els.normalizedQuestion.textContent = payload.completed_question || "";
  els.normalizedQuestion.classList.remove("empty");
  els.questionProfile.innerHTML = questionProfileHtml;
  els.questionProfile.classList.remove("empty");
  els.profileDuplicate.innerHTML = questionProfileHtml;
  els.profileDuplicate.classList.remove("empty-box");
  els.answerOutput.innerHTML = renderStructuredAnswer(placeholderAnswer);
  els.answerOutput.classList.remove("empty");
  els.answerMode.textContent = "问题补全";
  els.answerMeta.textContent = state.conversationId
    ? `未执行问答 · 会话 ${state.conversationId}`
    : "未执行问答";
  els.envelopeOutput.textContent = JSON.stringify(payload, null, 2);
  els.envelopeOutput.classList.remove("empty");

  renderRunOverview(state.lastRun);
  renderTermStrip(payload.key_terms || []);
  updateEvidenceFilters([]);
  renderEvidence([], payload.key_terms || []);
  renderSourcePolicy(null);
  setActiveTab("overview");
}

function buildAnswerMeta(payload) {
  const parts = [`${(payload.evidence || []).length} 条证据`];
  parts.push(`会话 ${payload.conversation_id || "auto"}`);
  if (payload.memory_written) {
    parts.push("已写入记忆");
  }
  parts.push(payload.llm_used ? "Qwen 已生成回答" : "仅展示离线工程草案");
  return parts.join(" · ");
}

function renderRunOverview(payload) {
  if (!payload || !payload.normalized_question) {
    els.runOverview.innerHTML = "等待运行。完成补全或问答后，这里会显示当前任务边界、来源范围和待确认项。";
    return;
  }

  const question = payload.normalized_question;
  const evidence = payload.evidence || [];
  const envelope = payload.context_envelope || {};
  const missingInfo = question.missing_information || [];
  const followUps = question.follow_up_questions || [];
  const retrievalQueries = question.retrieval_queries || [];
  const sourceScope = (envelope.source_scope || []).map(scopeLabel);
  const sourceSummary = formatSourceSummary(envelope.source_summary || {});
  const subsystemLabel = (question.subsystems || []).length
    ? question.subsystems.join(" / ")
    : "未识别子系统";
  let modeLabel = "仅问题补全";
  if (payload.llm_used) {
    modeLabel = "LLM 实时回答";
  } else if (evidence.length) {
    modeLabel = "离线证据预览";
  }

  els.runOverview.innerHTML = `
    <div class="run-grid">
      <article class="run-card emphasis">
        <span>当前任务</span>
        <strong>${escapeHtml(question.intent || "工程分析")}</strong>
        <p>${escapeHtml(subsystemLabel)} · ${escapeHtml(question.lifecycle_phase || "未指定阶段")}</p>
      </article>
      <article class="run-card">
        <span>对象与工况</span>
        <strong>${escapeHtml(question.engine_type || "未指定")}</strong>
        <p>${escapeHtml((question.operating_contexts || []).slice(0, 2).join("；") || "等待补充工况边界")}</p>
      </article>
      <article class="run-card">
        <span>运行模式</span>
        <strong>${escapeHtml(modeLabel)}</strong>
        <p>${escapeHtml(sourceSummary || "当前没有证据摘要")}</p>
      </article>
      <article class="run-card">
        <span>待确认项</span>
        <strong>${missingInfo.length}</strong>
        <p>${escapeHtml(missingInfo[0] || "当前没有显著缺口")}</p>
      </article>
    </div>
    <div class="run-notes">
      <section class="run-note">
        <h4>来源范围</h4>
        ${renderChipGroupOrFallback(sourceScope, "本次只完成了问题补全，还没有确定来源范围。")}
      </section>
      <section class="run-note">
        <h4>建议追问</h4>
        ${renderListOrFallback(followUps, "当前没有额外追问建议。")}
      </section>
      <section class="run-note">
        <h4>检索方向</h4>
        ${renderListOrFallback(retrievalQueries.slice(0, 4), "当前没有检索方向。")}
      </section>
      <section class="run-note">
        <h4>关键输入缺口</h4>
        ${renderListOrFallback(missingInfo, "当前没有明显缺口。")}
      </section>
    </div>
  `;
}

function renderTermStrip(terms) {
  const visibleTerms = (terms || []).filter(Boolean).slice(0, 12);
  if (!visibleTerms.length) {
    els.termStrip.innerHTML = "关键术语会在运行后显示。";
    return;
  }
  els.termStrip.innerHTML = visibleTerms
    .map((term) => `<span class="term-chip">${escapeHtml(term)}</span>`)
    .join("");
}

function renderListOrFallback(items, fallback, ordered = false) {
  if (!items || !items.length) {
    return `<p class="muted-line">${escapeHtml(fallback)}</p>`;
  }
  const tag = ordered ? "ol" : "ul";
  return `<${tag}>${items.map((item) => `<li>${escapeHtml(item)}</li>`).join("")}</${tag}>`;
}

function renderChipGroupOrFallback(items, fallback) {
  if (!items || !items.length) {
    return `<p class="muted-line">${escapeHtml(fallback)}</p>`;
  }
  return `<div class="term-strip">${items.map((item) => `<span class="term-chip">${escapeHtml(item)}</span>`).join("")}</div>`;
}

function renderQuestionProfile(question) {
  const subsystemText = (question.subsystems || []).length ? question.subsystems.join(" / ") : "-";
  const meta = `
    <div class="profile-grid">
      <div><span>意图</span><strong>${escapeHtml(question.intent || "-")}</strong></div>
      <div><span>对象</span><strong>${escapeHtml(question.engine_type || "-")}</strong></div>
      <div><span>子系统</span><strong>${escapeHtml(subsystemText)}</strong></div>
      <div><span>阶段</span><strong>${escapeHtml(question.lifecycle_phase || "-")}</strong></div>
    </div>
  `;

  const sections = [
    renderProfileSection("目标", question.objectives),
    renderProfileSection("约束", question.constraints),
    renderProfileSection("工况与场景", question.operating_contexts),
    renderProfileSection("关键输入", question.required_inputs),
    renderProfileSection("分析维度", question.analysis_dimensions),
    renderProfileSection("验证计划", question.verification_plan),
    renderProfileSection("待确认项", question.missing_information),
    renderProfileSection("追问建议", question.follow_up_questions),
    renderProfileSection("回答大纲", question.answer_outline, true),
    renderProfileSection("输出契约", question.output_contract),
    renderProfileSection("前置假设", question.assumptions),
  ];

  return meta + sections.join("");
}

function renderProfileSection(title, items, ordered = false) {
  if (!items || !items.length) {
    return `
      <section class="profile-section">
        <h4>${escapeHtml(title)}</h4>
        <p class="muted-line">暂无内容。</p>
      </section>
    `;
  }
  const tag = ordered ? "ol" : "ul";
  return `
    <section class="profile-section">
      <h4>${escapeHtml(title)}</h4>
      <${tag}>
        ${items.map((item) => `<li>${escapeHtml(item)}</li>`).join("")}
      </${tag}>
    </section>
  `;
}

function updateEvidenceFilters(evidence) {
  const current = els.sourceFilter.value;
  const sources = Array.from(new Set((evidence || []).map((item) => item.chunk.source_title))).sort();
  els.sourceFilter.innerHTML = '<option value="">全部来源</option>'
    + sources.map((source) => `<option value="${escapeHtml(source)}">${escapeHtml(source)}</option>`).join("");
  if (sources.includes(current)) {
    els.sourceFilter.value = current;
  }
  els.evidenceCount.textContent = `${(evidence || []).length} 条`;
}

function renderEvidence(evidence, keyTerms = []) {
  const sourceFilter = els.sourceFilter.value.trim();
  const keywordFilter = els.evidenceFilter.value.trim().toLowerCase();
  const filtered = (evidence || []).filter((item) => {
    const matchesSource = !sourceFilter || item.chunk.source_title === sourceFilter;
    const haystack = `${item.chunk.text} ${item.matched_query} ${item.chunk.source_title}`.toLowerCase();
    const matchesKeyword = !keywordFilter || haystack.includes(keywordFilter);
    return matchesSource && matchesKeyword;
  });

  if (!filtered.length) {
    els.evidenceList.innerHTML = '<div class="empty-box">当前筛选条件下没有证据。</div>';
    return;
  }

  const highlightTerms = keyTerms.slice(0, 8).filter(Boolean);
  els.evidenceList.innerHTML = filtered.map((item) => {
    const metadata = item.chunk.metadata || {};
    const pageLabel = item.chunk.page_start === item.chunk.page_end
      ? `p.${item.chunk.page_start}`
      : `p.${item.chunk.page_start}-${item.chunk.page_end}`;
    const topic = metadata.topic ? ` · ${metadata.topic}` : "";
    const provider = metadata.provider ? ` · ${String(metadata.provider).toUpperCase()}` : "";
    const year = metadata.year ? ` · ${metadata.year}` : "";
    const queryLine = item.matched_query ? `匹配查询: ${item.matched_query}` : "匹配查询: -";
    const pageRole = metadata.page_role ? `页面角色: ${metadata.page_role}` : "页面角色: content";
    const sourceKind = sourceKindLabel(metadata.source_kind);
    const authors = Array.isArray(metadata.authors) && metadata.authors.length
      ? `作者: ${metadata.authors.slice(0, 4).join(", ")}`
      : "";
    const externalLink = metadata.external_url
      ? `<a class="citation" href="${escapeHtml(metadata.external_url)}" target="_blank" rel="noreferrer">打开原文链接</a>`
      : "";
    const sourcePath = item.chunk.source_path
      ? `<span class="citation">${escapeHtml(item.chunk.source_path)}</span>`
      : "";
    const text = highlightText(item.chunk.text, highlightTerms);

    return `
      <article class="evidence-item">
        <div class="evidence-meta">
          <strong>${escapeHtml(item.chunk.source_title)} ${escapeHtml(pageLabel)}</strong>
          <span>score=${Number(item.score).toFixed(3)} · ${escapeHtml(sourceKind)} · ${escapeHtml(item.chunk.extraction_method)}${escapeHtml(topic)}${escapeHtml(provider)}${escapeHtml(year)}</span>
        </div>
        <div class="evidence-meta">
          <span>${escapeHtml(queryLine)}</span>
          <span>${escapeHtml(pageRole)}</span>
        </div>
        ${authors ? `<div class="evidence-meta"><span>${escapeHtml(authors)}</span><span>${externalLink || sourcePath}</span></div>` : (externalLink || sourcePath ? `<div class="evidence-meta"><span>${escapeHtml(sourceKind)}</span><span>${externalLink || sourcePath}</span></div>` : "")}
        <p class="evidence-text">${text}</p>
      </article>
    `;
  }).join("");
}

function renderSourcePolicy(envelope) {
  if (!envelope) {
    els.sourceScopeBox.innerHTML = "等待问答后显示当前启用的来源范围。";
    els.sourcePolicyBox.innerHTML = "来源优先级、引用策略和回答约束会在这里显示。";
    return;
  }

  const sourceScope = (envelope.source_scope || []).map(scopeLabel);
  const sourceSummary = formatSourceSummary(envelope.source_summary || {});
  els.sourceScopeBox.innerHTML = `
    ${renderChipGroupOrFallback(sourceScope, "当前没有来源范围信息。")}
    <p class="muted-line">${escapeHtml(sourceSummary || "当前没有来源摘要。")}</p>
  `;

  const policyItems = [];
  (envelope.reference_policy || []).forEach((item) => policyItems.push(item));
  (envelope.response_contract || []).slice(0, 4).forEach((item) => policyItems.push(item));
  if (!policyItems.length) {
    els.sourcePolicyBox.innerHTML = "当前没有来源策略说明。";
    return;
  }
  els.sourcePolicyBox.innerHTML = renderListOrFallback(policyItems, "当前没有来源策略说明。");
}

function formatSourceSummary(summary) {
  const entries = Object.entries(summary || {});
  if (!entries.length) {
    return "";
  }
  return entries
    .map(([key, value]) => `${sourceKindLabel(key)} ${value}`)
    .join(" · ");
}

function renderJobs(jobs) {
  els.jobCount.textContent = String(jobs.length);
  if (!jobs.length) {
    els.jobList.innerHTML = '<div class="empty-box">暂无索引任务。</div>';
    return;
  }

  els.jobList.innerHTML = jobs.map((job) => {
    const result = job.result || {};
    const summary = result.total_chunks
      ? `页数 ${result.total_pages_processed || 0} · 切片 ${result.total_chunks || 0}`
      : "等待结果";
    return `
      <article class="job-item">
        <div class="job-meta">
          <strong>${escapeHtml(job.job_id.slice(0, 8))}</strong>
          <span class="job-status-${escapeHtml(job.status)}">${escapeHtml(job.status)}</span>
        </div>
        <div class="job-meta">
          <span>创建: ${escapeHtml(job.created_at)}</span>
          <span>更新: ${escapeHtml(job.updated_at)}</span>
        </div>
        <p class="evidence-text">${escapeHtml(summary)}</p>
        ${job.error ? `<pre class="job-error">${escapeHtml(job.error)}</pre>` : ""}
      </article>
    `;
  }).join("");
}

function renderHistory() {
  if (!state.history.length) {
    els.historyList.innerHTML = '<div class="empty-box">尚无历史记录。</div>';
    return;
  }

  els.historyList.innerHTML = state.history.map((item, index) => {
    const question = item.normalized_question?.completed_question || item.question || "";
    const evidenceCount = Array.isArray(item.evidence) ? item.evidence.length : 0;
    return `
      <article class="history-item" data-index="${index}">
        <div class="history-meta">
          <strong>${escapeHtml(item.question || "未命名问题")}</strong>
          <span>${escapeHtml(item.created_at || "")}</span>
        </div>
        <p>${escapeHtml(question.slice(0, 160))}</p>
        <div class="history-meta">
          <span>会话 ${escapeHtml(item.conversation_id || "auto")} · ${escapeHtml(item.llm_used ? "LLM" : "offline")} · 证据 ${evidenceCount}</span>
          <span>${escapeHtml(historyStrategySummary(item.strategy || {}))}</span>
        </div>
        <div class="history-actions">
          <button class="ghost-btn history-load-btn" data-index="${index}">恢复</button>
          <button class="ghost-btn history-delete-btn" data-index="${index}">删除</button>
        </div>
      </article>
    `;
  }).join("");
}

function historyStrategySummary(strategy) {
  const labels = [];
  labels.push(strategy.memory ? "记忆" : "无记忆");
  labels.push(strategy.external ? "外参" : "本地");
  labels.push(strategy.priors ? "经验" : "无经验");
  return labels.join(" / ");
}

function appendHistoryItem(payload) {
  const item = {
    created_at: new Date().toISOString(),
    question: payload.normalized_question.original_input,
    normalized_question: payload.normalized_question,
    answer: payload.answer,
    evidence: payload.evidence,
    context_envelope: payload.context_envelope,
    conversation_summary: payload.conversation_summary,
    conversation_id: payload.conversation_id || "",
    llm_used: payload.llm_used,
    memory_written: payload.memory_written,
    strategy: {
      memory: Boolean(els.memoryToggle.checked),
      external: Boolean(els.externalToggle.checked),
      priors: Boolean(els.priorToggle.checked),
    },
  };

  state.history = state.history.filter((existing) => {
    return !(
      existing.question === item.question
      && existing.conversation_id === item.conversation_id
      && existing.created_at === item.created_at
    );
  });
  state.history.unshift(item);
  state.history = state.history.slice(0, 20);
  saveHistory();
  renderHistory();
}

function restoreHistoryItem(index) {
  const item = state.history[index];
  if (!item) {
    return;
  }

  els.questionInput.value = item.question || "";
  els.summaryInput.value = item.conversation_summary || "";
  els.conversationIdInput.value = item.conversation_id || "";
  els.memoryToggle.checked = Boolean(item.strategy?.memory ?? true);
  els.externalToggle.checked = Boolean(item.strategy?.external ?? true);
  els.priorToggle.checked = Boolean(item.strategy?.priors ?? true);

  state.conversationSummary = item.conversation_summary || "";
  state.conversationId = item.conversation_id || "";

  renderAskResult({
    normalized_question: item.normalized_question,
    answer: item.answer,
    evidence: item.evidence || [],
    context_envelope: item.context_envelope || null,
    conversation_summary: item.conversation_summary || "",
    conversation_id: item.conversation_id || "",
    llm_used: Boolean(item.llm_used),
    memory_written: Boolean(item.memory_written),
  }, { appendToHistory: false });
  setHint("已恢复历史记录。");
}

function deleteHistoryItem(index) {
  state.history.splice(index, 1);
  saveHistory();
  renderHistory();
  setHint("已删除该条历史记录。");
}

async function api(path, options = {}) {
  const response = await fetch(path, {
    headers: { "Content-Type": "application/json" },
    credentials: "same-origin",
    ...options,
  });
  if (!response.ok) {
    let detail = response.statusText;
    const rawBody = await response.text();
    if (rawBody) {
      try {
        const payload = JSON.parse(rawBody);
        detail = payload.detail || JSON.stringify(payload);
      } catch (_error) {
        detail = rawBody;
      }
    }
    if (response.status === 401 && state.auth.enabled) {
      setAuthFeedback("登录状态已失效，请重新登录。");
      window.setTimeout(() => window.location.reload(), 120);
    }
    throw new Error(detail);
  }
  return response.json();
}

async function refreshStatus() {
  if (!isAuthenticated()) {
    return {};
  }
  const status = await api("/api/status");
  renderStatus(status);
  return status;
}

async function handleLogin(event) {
  event.preventDefault();
  const username = els.loginUsernameInput.value.trim();
  const password = els.loginPasswordInput.value;
  if (!username || !password) {
    setAuthFeedback("请输入用户名和密码。");
    return;
  }

  setAuthFeedback("正在登录...");
  try {
    await api("/api/auth/login", {
      method: "POST",
      body: JSON.stringify({ username, password }),
    });
    window.location.reload();
  } catch (error) {
    setAuthFeedback(`登录失败: ${error.message}`);
  }
}

async function handleRegister(event) {
  event.preventDefault();
  const username = els.registerUsernameInput.value.trim();
  const password = els.registerPasswordInput.value;
  const confirmPassword = els.registerConfirmInput.value;
  if (!username || !password || !confirmPassword) {
    setAuthFeedback("请完整填写注册信息。");
    return;
  }

  setAuthFeedback("正在注册...");
  try {
    await api("/api/auth/register", {
      method: "POST",
      body: JSON.stringify({
        username,
        password,
        confirm_password: confirmPassword,
      }),
    });
    window.location.reload();
  } catch (error) {
    setAuthFeedback(`注册失败: ${error.message}`);
  }
}

async function handleLogout() {
  setAuthFeedback("正在退出...");
  try {
    await api("/api/auth/logout", { method: "POST", body: JSON.stringify({}) });
    window.location.reload();
  } catch (error) {
    setAuthFeedback(`退出失败: ${error.message}`);
  }
}

async function handleExpand() {
  if (!isAuthenticated()) {
    setHint("请先登录后再补全问题。");
    setAuthFeedback("请先登录。");
    return;
  }
  const question = els.questionInput.value.trim();
  if (!question) {
    setHint("请先输入问题。");
    return;
  }
  setHint("正在补全问题...");
  try {
    const payload = await api("/api/expand", {
      method: "POST",
      body: JSON.stringify({ question }),
    });
    renderExpandResult(payload);
    setHint("问题补全完成。");
  } catch (error) {
    setHint(`补全失败: ${error.message}`);
  }
}

async function handleAsk() {
  if (!isAuthenticated()) {
    setHint("请先登录后再发起问答。");
    setAuthFeedback("请先登录。");
    return;
  }
  const question = els.questionInput.value.trim();
  if (!question) {
    setHint("请先输入问题。");
    return;
  }

  setHint("正在检索手册、记忆和外部参考，并组织工程回答...");
  try {
    const payload = await api("/api/ask", {
      method: "POST",
      body: JSON.stringify({
        question,
        conversation_summary: els.summaryInput.value.trim(),
        conversation_id: els.conversationIdInput.value.trim(),
        enable_memory: Boolean(els.memoryToggle.checked),
        enable_external_references: Boolean(els.externalToggle.checked),
        enable_engineering_priors: Boolean(els.priorToggle.checked),
      }),
    });
    renderAskResult(payload);
    setHint("问答完成。");
  } catch (error) {
    setHint(`问答失败: ${error.message}`);
  }
}

async function handleStartIndex() {
  if (!isAuthenticated()) {
    setHint("请先登录后再提交索引任务。");
    setAuthFeedback("请先登录。");
    return;
  }
  setHint("正在提交索引任务...");
  try {
    const payload = await api("/api/index-jobs", {
      method: "POST",
      body: JSON.stringify({
        force: els.forceInput.checked,
        max_pages_per_pdf: parseNumber(els.maxPagesInput.value),
        pdf_limit: parseNumber(els.pdfLimitInput.value),
        match: els.matchInput.value.trim() || null,
        include_pdfs: selectedPdfs(),
      }),
    });
    setHint(`索引任务已启动: ${payload.job_id}`);
    pollJob(payload.job_id);
    await refreshStatus();
  } catch (error) {
    setHint(`索引任务提交失败: ${error.message}`);
  }
}

async function pollJob(jobId) {
  if (state.pollingJobs.has(jobId)) {
    return;
  }
  state.pollingJobs.add(jobId);

  const tick = async () => {
    try {
      const job = await api(`/api/index-jobs/${jobId}`);
      const status = await refreshStatus();
      if (job.status === "queued" || job.status === "running") {
        window.setTimeout(tick, 2500);
        return;
      }

      state.pollingJobs.delete(jobId);
      const manifest = status.manifest || {};
      setHint(`索引任务 ${job.status}。当前总页数 ${manifest.total_pages_processed || 0}，总切片 ${manifest.total_chunks || 0}。`);
    } catch (error) {
      state.pollingJobs.delete(jobId);
      setHint(`任务轮询失败: ${error.message}`);
    }
  };

  tick().catch((error) => {
    state.pollingJobs.delete(jobId);
    setHint(`任务轮询失败: ${error.message}`);
  });
}

function renderStructuredAnswer(source) {
  if (!source) {
    return '<p class="muted-line">暂无内容。</p>';
  }

  const text = String(source).replace(/\r\n?/g, "\n");
  const lines = text.split("\n");
  const html = [];
  let paragraph = [];
  let listType = null;
  let listItems = [];
  let inCodeBlock = false;
  let codeLines = [];
  let inMathBlock = false;
  let mathLines = [];

  function flushParagraph() {
    if (!paragraph.length) {
      return;
    }
    html.push(`<p>${renderInline(paragraph.join(" "))}</p>`);
    paragraph = [];
  }

  function flushList() {
    if (!listType || !listItems.length) {
      listType = null;
      listItems = [];
      return;
    }
    html.push(`<${listType}>${listItems.map((item) => `<li>${renderInline(item)}</li>`).join("")}</${listType}>`);
    listType = null;
    listItems = [];
  }

  function flushCode() {
    if (!codeLines.length) {
      return;
    }
    html.push(`<pre><code>${escapeHtml(codeLines.join("\n"))}</code></pre>`);
    codeLines = [];
  }

  function flushMath() {
    if (!mathLines.length) {
      return;
    }
    html.push(renderFormulaBlock(mathLines.join("\n")));
    mathLines = [];
  }

  for (const rawLine of lines) {
    const line = rawLine.replace(/\t/g, "  ");
    const trimmed = line.trim();

    if (trimmed.startsWith("```")) {
      flushParagraph();
      flushList();
      if (inCodeBlock) {
        flushCode();
        inCodeBlock = false;
      } else {
        inCodeBlock = true;
        codeLines = [];
      }
      continue;
    }

    if (inCodeBlock) {
      codeLines.push(line);
      continue;
    }

    if (isFormulaEnvironmentStart(trimmed)) {
      flushParagraph();
      flushList();
      inMathBlock = true;
      mathLines = [trimmed];
      continue;
    }

    if ((trimmed === "$$" || trimmed === "\\[") && !inMathBlock) {
      flushParagraph();
      flushList();
      inMathBlock = true;
      mathLines = [];
      continue;
    }

    if ((trimmed === "$$" || trimmed === "\\]") && inMathBlock) {
      flushParagraph();
      flushList();
      flushMath();
      inMathBlock = false;
      continue;
    }

    if (inMathBlock) {
      mathLines.push(trimmed);
      if (isFormulaEnvironmentEnd(trimmed)) {
        flushMath();
        inMathBlock = false;
      }
      continue;
    }

    if (/^\$\$.+\$\$$/.test(trimmed)) {
      flushParagraph();
      flushList();
      html.push(renderFormulaBlock(trimmed.replace(/^\$\$|\$\$$/g, "")));
      continue;
    }

    if (/^\\\[(.+)\\\]$/.test(trimmed)) {
      flushParagraph();
      flushList();
      html.push(renderFormulaBlock(trimmed.replace(/^\\\[|\\\]$/g, "")));
      continue;
    }

    if (!trimmed) {
      flushParagraph();
      flushList();
      continue;
    }

    const headingMatch = trimmed.match(/^(#{1,4})\s+(.+)$/);
    if (headingMatch) {
      flushParagraph();
      flushList();
      const level = Math.min(6, headingMatch[1].length + 2);
      html.push(`<h${level}>${renderInline(headingMatch[2])}</h${level}>`);
      continue;
    }

    const bulletMatch = trimmed.match(/^[-*]\s+(.+)$/);
    if (bulletMatch) {
      flushParagraph();
      if (listType !== "ul") {
        flushList();
        listType = "ul";
      }
      listItems.push(bulletMatch[1]);
      continue;
    }

    const orderedMatch = trimmed.match(/^\d+\.\s+(.+)$/);
    if (orderedMatch) {
      flushParagraph();
      if (listType !== "ol") {
        flushList();
        listType = "ol";
      }
      listItems.push(orderedMatch[1]);
      continue;
    }

    if (looksLikeFormulaLine(trimmed)) {
      flushParagraph();
      flushList();
      html.push(renderFormulaBlock(trimmed));
      continue;
    }

    paragraph.push(trimmed);
  }

  flushParagraph();
  flushList();
  flushCode();
  flushMath();

  return html.join("") || '<p class="muted-line">暂无内容。</p>';
}

function renderInline(text) {
  let output = String(text || "");
  const placeholders = [];

  function stash(html) {
    const key = `__HTML_${placeholders.length}__`;
    placeholders.push({ key, html });
    return key;
  }

  output = escapeHtml(output);
  output = output.replace(/`([^`]+)`/g, (_match, inner) => stash(`<code>${escapeHtml(inner)}</code>`));
  output = output.replace(/\\\((.+?)\\\)/g, (_match, inner) => stash(renderInlineFormula(inner)));
  output = output.replace(/\$([^$\n]+)\$/g, (_match, inner) => stash(renderInlineFormula(inner)));
  output = output.replace(/\*\*([^*]+)\*\*/g, "<strong>$1</strong>");
  output = output.replace(/\*([^*]+)\*/g, "<em>$1</em>");
  output = output.replace(/(\[[^\]]+ p\.\d+(?:-\d+)?\])/g, '<span class="citation">$1</span>');

  for (const placeholder of placeholders) {
    output = output.replaceAll(placeholder.key, placeholder.html);
  }
  return output;
}

function renderInlineFormula(source) {
  const original = String(source || "").trim();
  const normalized = normalizeFormula(original).replace(/\n+/g, " ");
  const title = containsTeXCommands(original) && normalized !== original
    ? ` title="${escapeHtml(original)}"`
    : "";
  return `<span class="formula-inline"${title}>${escapeHtml(normalized)}</span>`;
}

function renderFormulaBlock(source) {
  const original = String(source || "").trim();
  const normalized = normalizeFormula(original);
  const showOriginal = containsTeXCommands(original) && normalized !== original;
  const originalHtml = showOriginal
    ? `
      <details class="formula-details">
        <summary>查看原始 TeX</summary>
        <pre class="formula-raw">${escapeHtml(original)}</pre>
      </details>
    `
    : "";
  return `
    <div class="formula-block">
      <div class="formula-label">工程记法</div>
      <pre class="formula-main">${escapeHtml(normalized)}</pre>
      ${originalHtml}
    </div>
  `;
}

function containsTeXCommands(text) {
  return /\\[A-Za-z]+|\\[()[\]]|[_^{}]/.test(text);
}

function isFormulaEnvironmentStart(line) {
  return /^\\begin\{(?:aligned|align\*?|equation\*?|gather\*?|cases|array|bmatrix|pmatrix|matrix|split)\}/.test(line);
}

function isFormulaEnvironmentEnd(line) {
  return /^\\end\{(?:aligned|align\*?|equation\*?|gather\*?|cases|array|bmatrix|pmatrix|matrix|split)\}/.test(line);
}

function looksLikeFormulaLine(line) {
  if (!line) {
    return false;
  }
  const normalized = line.trim();
  if (normalized.length > 180) {
    return false;
  }
  if (containsTeXCommands(normalized)) {
    return true;
  }
  if (/[=<>]/.test(normalized) && /[A-Za-z][A-Za-z0-9_]*/.test(normalized)) {
    return /[/*()+\-]/.test(normalized) || /\s[<>]?=\s/.test(normalized);
  }
  return false;
}

function normalizeFormula(source) {
  let text = String(source || "").replace(/\r\n?/g, "\n").trim();
  text = text.replace(/\\begin\{(?:aligned|align\*?|equation\*?|gather\*?|cases|array|bmatrix|pmatrix|matrix|split)\}/g, "");
  text = text.replace(/\\end\{(?:aligned|align\*?|equation\*?|gather\*?|cases|array|bmatrix|pmatrix|matrix|split)\}/g, "");
  text = text.replace(/\\\\/g, "\n");
  text = text.replace(/&/g, "");

  const replacements = new Map([
    ["\\\\cdot", "*"],
    ["\\\\times", "x"],
    ["\\\\leq", "<="],
    ["\\\\geq", ">="],
    ["\\\\neq", "!="],
    ["\\\\approx", "~="],
    ["\\\\pm", "+/-"],
    ["\\\\mp", "-/+"],
    ["\\\\to", "->"],
    ["\\\\Rightarrow", "=>"],
    ["\\\\leftarrow", "<-"],
    ["\\\\partial", "partial"],
    ["\\\\sum", "sum"],
    ["\\\\prod", "prod"],
    ["\\\\int", "int"],
    ["\\\\Delta", "Delta"],
    ["\\\\delta", "delta"],
    ["\\\\eta", "eta"],
    ["\\\\pi", "pi"],
    ["\\\\alpha", "alpha"],
    ["\\\\beta", "beta"],
    ["\\\\gamma", "gamma"],
    ["\\\\theta", "theta"],
    ["\\\\lambda", "lambda"],
    ["\\\\mu", "mu"],
    ["\\\\rho", "rho"],
    ["\\\\sigma", "sigma"],
    ["\\\\phi", "phi"],
    ["\\\\omega", "omega"],
    ["\\\\infty", "infinity"],
    ["\\\\quad", " "],
    ["\\\\qquad", "  "],
  ]);

  for (const [pattern, replacement] of replacements.entries()) {
    text = text.replace(new RegExp(pattern, "g"), replacement);
  }

  for (let index = 0; index < 10; index += 1) {
    const previous = text;
    text = text.replace(/\\frac\s*\{([^{}]+)\}\s*\{([^{}]+)\}/g, "($1) / ($2)");
    text = text.replace(/\\sqrt\s*\{([^{}]+)\}/g, "sqrt($1)");
    text = text.replace(/\\dot\s*\{([^{}]+)\}/g, "$1_dot");
    text = text.replace(/\\bar\s*\{([^{}]+)\}/g, "bar($1)");
    text = text.replace(/\\hat\s*\{([^{}]+)\}/g, "hat($1)");
    text = text.replace(/\\tilde\s*\{([^{}]+)\}/g, "tilde($1)");
    text = text.replace(/\\(?:mathrm|text|operatorname|mathbf|mathit)\s*\{([^{}]+)\}/g, "$1");
    text = text.replace(/\^\{([^{}]+)\}/g, "^($1)");
    text = text.replace(/_\{([^{}]+)\}/g, "_($1)");
    text = text.replace(/\^([A-Za-z0-9+\-]+)/g, "^($1)");
    text = text.replace(/_([A-Za-z0-9+\-]+)/g, "_($1)");
    if (text === previous) {
      break;
    }
  }

  text = text
    .replace(/\\left|\\right/g, "")
    .replace(/\\[,;:!]/g, " ")
    .replace(/\\ /g, " ")
    .replace(/[ \t]+\n/g, "\n")
    .replace(/\n[ \t]+/g, "\n")
    .replace(/[{}]/g, "")
    .replace(/\n{3,}/g, "\n\n")
    .replace(/[ \t]{2,}/g, " ")
    .trim();

  return text;
}

function highlightText(text, terms) {
  let output = escapeHtml(text);
  for (const term of terms) {
    if (!term || term.length < 2) {
      continue;
    }
    const escaped = escapeRegExp(term);
    const pattern = new RegExp(escaped, "gi");
    output = output.replace(pattern, (match) => `<mark>${match}</mark>`);
  }
  return output;
}

function escapeRegExp(value) {
  return value.replace(/[.*+?^${}()|[\]\\]/g, "\\$&");
}

function escapeHtml(value) {
  return String(value)
    .replaceAll("&", "&amp;")
    .replaceAll("<", "&lt;")
    .replaceAll(">", "&gt;")
    .replaceAll('"', "&quot;")
    .replaceAll("'", "&#39;");
}

async function copyText(text, label) {
  if (!text) {
    setHint(`${label}为空。`);
    return;
  }
  try {
    await navigator.clipboard.writeText(text);
    setHint(`${label}已复制。`);
  } catch (_error) {
    setHint(`无法复制${label}，请检查浏览器权限。`);
  }
}

function downloadText(filename, content, mimeType = "text/plain;charset=utf-8") {
  const blob = new Blob([content], { type: mimeType });
  const url = URL.createObjectURL(blob);
  const anchor = document.createElement("a");
  anchor.href = url;
  anchor.download = filename;
  anchor.click();
  URL.revokeObjectURL(url);
}

function exportCurrentJson() {
  if (!state.lastRun) {
    setHint("当前没有可导出的结果。");
    return;
  }
  downloadText("aviation-engine-agent-run.json", JSON.stringify(state.lastRun, null, 2), "application/json");
  setHint("已导出当前结果 JSON。");
}

function exportCurrentMarkdown() {
  if (!state.lastRun) {
    setHint("当前没有可导出的结果。");
    return;
  }

  const run = state.lastRun;
  const envelope = run.context_envelope || {};
  const lines = [
    `# ${run.normalized_question.original_input || "Aviation Engine Agent Run"}`,
    "",
    "## 补全问题",
    run.normalized_question.completed_question || "",
    "",
    "## 任务画像",
    `- 意图: ${run.normalized_question.intent || ""}`,
    `- 对象: ${run.normalized_question.engine_type || ""}`,
    `- 子系统: ${(run.normalized_question.subsystems || []).join(" / ")}`,
    `- 阶段: ${run.normalized_question.lifecycle_phase || ""}`,
    `- 会话: ${run.conversation_id || "auto"}`,
    `- 来源范围: ${(envelope.source_scope || []).map(scopeLabel).join(" / ")}`,
    "",
    "### 工况与场景",
    ...(run.normalized_question.operating_contexts || []).map((item) => `- ${item}`),
    "",
    "### 关键输入",
    ...(run.normalized_question.required_inputs || []).map((item) => `- ${item}`),
    "",
    "### 分析维度",
    ...(run.normalized_question.analysis_dimensions || []).map((item) => `- ${item}`),
    "",
    "### 验证计划",
    ...(run.normalized_question.verification_plan || []).map((item) => `- ${item}`),
    "",
    "## 回答",
    run.answer || "",
    "",
    "## 证据",
  ];

  for (const item of run.evidence || []) {
    const metadata = item.chunk.metadata || {};
    lines.push(`- [${item.chunk.source_title} p.${item.chunk.page_start}] score=${Number(item.score).toFixed(3)} · ${sourceKindLabel(metadata.source_kind)}`);
    lines.push(`  匹配查询: ${item.matched_query}`);
    lines.push(`  ${item.chunk.text}`);
    if (metadata.external_url) {
      lines.push(`  链接: ${metadata.external_url}`);
    }
  }

  downloadText("aviation-engine-agent-run.md", lines.join("\n"), "text/markdown;charset=utf-8");
  setHint("已导出当前结果 Markdown。");
}

function exportHistory() {
  if (!state.history.length) {
    setHint("没有历史记录可导出。");
    return;
  }
  downloadText("aviation-engine-agent-history.json", JSON.stringify(state.history, null, 2), "application/json");
  setHint("已导出历史记录。");
}

function clearHistory() {
  state.history = [];
  saveHistory();
  renderHistory();
  setHint("历史记录已清空。");
}

function bindHistoryEvents() {
  els.historyList.addEventListener("click", (event) => {
    const loadButton = event.target.closest(".history-load-btn");
    if (loadButton) {
      restoreHistoryItem(Number(loadButton.dataset.index));
      return;
    }
    const deleteButton = event.target.closest(".history-delete-btn");
    if (deleteButton) {
      deleteHistoryItem(Number(deleteButton.dataset.index));
    }
  });
}

function bindQuickPrompts() {
  document.querySelectorAll(".quick-btn").forEach((button) => {
    button.addEventListener("click", () => {
      els.questionInput.value = button.dataset.prompt || "";
      setHint("已填入示例问题。");
    });
  });
}

function bindTabs() {
  els.tabButtons.forEach((button) => {
    button.addEventListener("click", () => {
      setActiveTab(button.dataset.tab);
    });
  });
}

function initialize() {
  bindHistoryEvents();
  bindQuickPrompts();
  bindTabs();
  renderAuthState();
  loadHistory();
  renderHistory();
  renderStatus({ ...initialState, jobs: initialState.jobs || [] });
  renderSourcePolicy(null);
  setActiveTab("overview");

  els.authLoginTab.addEventListener("click", () => switchAuthMode("login"));
  els.authRegisterTab.addEventListener("click", () => switchAuthMode("register"));
  els.loginForm.addEventListener("submit", handleLogin);
  els.registerForm.addEventListener("submit", handleRegister);
  els.logoutBtn.addEventListener("click", handleLogout);
  els.expandBtn.addEventListener("click", handleExpand);
  els.askBtn.addEventListener("click", handleAsk);
  els.newConversationBtn.addEventListener("click", () => {
    state.conversationId = "";
    state.conversationSummary = "";
    els.conversationIdInput.value = "";
    els.summaryInput.value = "";
    setHint("已新建会话。下一次问答会自动生成新的会话 ID。");
  });
  els.resetSummaryBtn.addEventListener("click", () => {
    state.conversationSummary = "";
    els.summaryInput.value = "";
    setHint("对话摘要已清空。");
  });
  els.refreshStatusBtn.addEventListener("click", async () => {
    try {
      await refreshStatus();
      setHint("状态已刷新。");
    } catch (error) {
      setHint(`刷新状态失败: ${error.message}`);
    }
  });
  els.startIndexBtn.addEventListener("click", handleStartIndex);
  els.togglePdfsBtn.addEventListener("click", () => {
    state.allSelected = !state.allSelected;
    document.querySelectorAll(".pdf-check").forEach((node) => {
      node.checked = state.allSelected;
    });
  });
  els.copyQuestionBtn.addEventListener("click", () => copyText(state.lastRun?.normalized_question?.completed_question || "", "补全问题"));
  els.copyAnswerBtn.addEventListener("click", () => copyText(state.lastRun?.answer || "", "回答"));
  els.copyEnvelopeBtn.addEventListener("click", () => copyText(JSON.stringify(state.lastEnvelope || {}, null, 2), "协议 JSON"));
  els.exportJsonBtn.addEventListener("click", exportCurrentJson);
  els.exportMarkdownBtn.addEventListener("click", exportCurrentMarkdown);
  els.exportHistoryBtn.addEventListener("click", exportHistory);
  els.clearHistoryBtn.addEventListener("click", clearHistory);
  els.sourceFilter.addEventListener("change", () => renderEvidence(state.currentEvidence, state.lastRun?.normalized_question?.key_terms || []));
  els.evidenceFilter.addEventListener("input", () => renderEvidence(state.currentEvidence, state.lastRun?.normalized_question?.key_terms || []));

  if (isAuthenticated()) {
    refreshStatus().catch((error) => {
      setHint(`初始化状态失败: ${error.message}`);
    });
  } else {
    setHint("请先登录，然后再使用问答与索引功能。");
  }
}

initialize();
