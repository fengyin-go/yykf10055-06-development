<template>
  <section class="page signage-install" data-module="signage-install">
    <header class="page-head">
      <div>
        <h2>导视安装联</h2>
        <p class="page-desc">
          布展终版发布后按导视版本与安装区域发联；班组凭分区安装联施工并回传安装凭据；
          终版凭联核实各展区是否按本版布设，入口开放按同牌体证据或新版确认核准。
        </p>
      </div>
      <div class="page-actions">
        <button class="btn primary" data-testid="open-issue" type="button" @click="openIssue">发联（版本+分区）</button>
        <button class="btn" data-testid="reload-all" type="button" @click="loadAll">刷新台账</button>
        <button class="btn ghost" data-testid="reset-scenario" type="button" @click="resetScenario">重置剧情数据</button>
      </div>
    </header>

    <div v-if="notice" class="notice-banner" :class="notice.type" data-testid="page-notice">{{ notice.text }}</div>

    <div class="stat-row">
      <article class="stat-card"><span class="stat-label">导视版本</span><strong class="stat-value">{{ summary?.导视版本数 ?? versions.length }}</strong></article>
      <article class="stat-card"><span class="stat-label">安装联</span><strong class="stat-value">{{ summary?.安装联总数 ?? slips.length }}</strong></article>
      <article class="stat-card"><span class="stat-label">安装回执</span><strong class="stat-value">{{ summary?.回执总数 ?? receiptTotal }}</strong></article>
      <article class="stat-card"><span class="stat-label">补交回执</span><strong class="stat-value">{{ summary?.补交回执数 ?? supplementTotal }}</strong></article>
      <article class="stat-card"><span class="stat-label">开放申请</span><strong class="stat-value">{{ summary?.开放申请数 ?? applications.length }}</strong></article>
    </div>

    <!-- 安装联台账 -->
    <section class="panel" data-testid="slips-panel">
      <div class="panel-head">
        <h3>分区安装联台账</h3>
        <div class="filter-bar inline">
          <select v-model="slipFilter.version" data-testid="filter-version">
            <option value="">全部版本</option>
            <option v-for="v in versions" :key="v.id" :value="v.版本号">{{ v.版本号 }} · {{ v.版本名称 }}</option>
          </select>
          <input v-model="slipFilter.zone" data-testid="filter-zone" placeholder="安装区域，如 北馆" />
          <select v-model="slipFilter.status" data-testid="filter-status">
            <option value="">全部状态</option>
            <option v-for="s in slipStatuses" :key="s" :value="s">{{ s }}</option>
          </select>
          <input v-model="slipFilter.keyword" data-testid="filter-keyword" placeholder="联编号/班组/牌体" />
          <button class="btn" data-testid="query-slips" type="button" @click="loadSlips">查询</button>
        </div>
      </div>
      <div class="table-scroll">
        <table class="data-table">
          <thead>
            <tr><th>联编号</th><th>导视版本</th><th>安装区域</th><th>领用班组/人</th><th>状态</th><th>明细/回执</th><th>待回传牌体</th><th>操作</th></tr>
          </thead>
          <tbody>
            <tr v-for="row in filteredSlips" :key="row.id" :data-testid="`slip-row-${row.id}`" :data-status="row.status">
              <td>
                <button class="link" :data-testid="`slip-detail-${row.id}`" type="button" @click="openDetail(row)">{{ row.联编号 }}</button>
                <div class="sub">{{ row.联名称 }}</div>
              </td>
              <td>{{ row.版本号 }}<div class="sub">{{ row.导视版本 }}</div></td>
              <td><span class="zone-tag">{{ row.安装区域 }}</span></td>
              <td>{{ row.领用班组 || '—' }}<div class="sub">{{ row.领用人 || '未领用' }}</div></td>
              <td><span class="status-badge" :class="statusClass(row.status)">{{ row.status }}</span></td>
              <td>{{ row.items.length }} / {{ row.receipts.length }}<div class="sub">符合 {{ conformingCount(row) }}</div></td>
              <td>{{ pendingCodes(row).join('、') || '—' }}</td>
              <td class="row-actions">
                <button v-if="['待领用', '已下发'].includes(row.status)" class="link" :data-testid="`slip-claim-${row.id}`" type="button" @click="claim(row)">领用</button>
                <button class="link" :data-testid="`slip-receipt-${row.id}`" type="button" @click="openReceipt(row)">现场回传</button>
                <button class="link" :data-testid="`slip-batch-${row.id}`" type="button" @click="openBatch(row)">批量回传</button>
                <button class="link" :data-testid="`slip-sheet-${row.id}`" type="button" @click="downloadSheet(row)">下载联单</button>
                <button class="link" type="button" @click="openDetail(row)">详情</button>
              </td>
            </tr>
            <tr v-if="!filteredSlips.length">
              <td colspan="8" class="empty-state">暂无安装联，可点击右上角「发联」按版本与分区下发</td>
            </tr>
          </tbody>
        </table>
      </div>
    </section>

    <!-- 版本牌目 -->
    <section class="panel" data-testid="versions-panel">
      <h3>导视版本与分区牌目</h3>
      <div v-for="v in versions" :key="v.id" class="version-card" :data-testid="`version-${v.版本号}`">
        <div class="version-head">
          <strong>{{ v.版本号 }} · {{ v.版本名称 }}</strong>
          <span class="status-badge" :class="v.status === '已发布' ? 'ok' : 'draft'">{{ v.status }}</span>
          <span class="sub">{{ v.版本编号 }}｜关联终版 {{ v.关联布展终版 || '—' }}｜发布 {{ v.发布时间 || '未发布' }}</span>
        </div>
        <div class="table-scroll">
          <table class="data-table compact">
            <thead><tr><th>牌体编号</th><th>安装区域</th><th>安装位置</th><th>指向区域（版本要求）</th><th>关联开放点</th></tr></thead>
            <tbody>
              <tr v-for="s in v.specs" :key="`${v.id}-${s.牌体编号}`" :data-testid="`spec-${v.版本号}-${s.牌体编号}`">
                <td><strong>{{ s.牌体编号 }}</strong></td>
                <td>{{ s.安装区域 }}</td>
                <td>{{ s.安装位置 }}</td>
                <td>{{ s.指向区域 }}</td>
                <td>{{ s.关联开放点 || '—' }}</td>
              </tr>
            </tbody>
          </table>
        </div>
      </div>
    </section>

    <!-- 终版核验 -->
    <section class="panel" data-testid="verification-panel">
      <div class="panel-head">
        <h3>布展终版分区核验</h3>
        <div class="filter-bar inline">
          <select v-model="verifyVersion" data-testid="verify-version">
            <option v-for="v in versions" :key="v.id" :value="v.版本号">{{ v.版本号 }} · {{ v.版本名称 }}</option>
          </select>
          <button class="btn primary" data-testid="verify-run" type="button" @click="runVerification">执行终版核验</button>
        </div>
      </div>
      <p class="hint">只把目标版本安装联上的符合性回执计为「已按本版布设」；旧纸联回执按实际下发版次回查，不重复计入本版安装量。</p>
      <div v-if="verification" data-testid="verify-result">
        <div class="verify-summary">
          <span>牌体总数 <b>{{ verification.summary.牌体总数 }}</b></span>
          <span class="ok-text">本版已装 <b>{{ verification.summary.本版已按版布设 }}</b></span>
          <span class="equiv-text">同规格可沿认 <b>{{ verification.summary.同规格旧证可沿认 }}</b></span>
          <span class="warn-text">变更待改装 <b>{{ verification.summary['版本变更/不符待处理'] }}</b></span>
          <span class="bad-text">未安装 <b>{{ verification.summary.未安装 }}</b></span>
        </div>
        <div v-for="z in verification.zones" :key="z.安装区域" class="zone-block" :data-testid="`zone-${z.安装区域}`">
          <div class="zone-head">
            <h4>{{ z.安装区域 }} <small>本版完成率 {{ percent(z.本版完成率) }}｜严格核验可验收：{{ z.严格核验可验收 ? '是' : '否' }}</small></h4>
          </div>
          <div class="table-scroll">
            <table class="data-table compact">
              <thead><tr><th>牌体</th><th>本版位置 / 指向</th><th>核验状态</th><th>回执依据</th><th>等价 / 变更说明</th></tr></thead>
              <tbody>
                <tr v-for="s in z.牌体" :key="s.牌体编号" :data-testid="`verify-sign-${s.牌体编号}`">
                  <td><strong>{{ s.牌体编号 }}</strong><div class="sub">{{ s.关联开放点 }}</div></td>
                  <td>{{ s.本版要求.安装位置 }}／{{ s.本版要求.指向区域 }}</td>
                  <td><span class="status-badge" :class="assessClass(s.核验状态)">{{ s.核验状态 }}</span></td>
                  <td class="evidence-cell">
                    <template v-if="s.本版回执">
                      本版 {{ s.本版回执.联编号 }} · {{ s.本版回执.回执编号 }}
                      <div class="sub">{{ s.本版回执.回传时间 }}</div>
                    </template>
                    <template v-else-if="s.旧版回执.length">
                      旧版 {{ s.旧版回执[s.旧版回执.length - 1].联编号 }} · {{ s.旧版回执[s.旧版回执.length - 1].回执编号 }}（{{ s.旧版回执[s.旧版回执.length - 1].版本号 }}）
                    </template>
                    <template v-else>—</template>
                  </td>
                  <td class="equiv-cell">{{ s.等价依据 || '—' }}</td>
                </tr>
              </tbody>
            </table>
          </div>
        </div>
      </div>
    </section>

    <!-- 开放评估 -->
    <section class="panel" data-testid="open-panel">
      <div class="panel-head">
        <h3>入口开放申请与准入评估</h3>
        <div class="filter-bar inline wrap">
          <input v-model="gate" list="gate-options" data-testid="eval-gate" placeholder="开放点，如 北入口" />
          <datalist id="gate-options">
            <option v-for="g in gateOptions" :key="g" :value="g"></option>
          </datalist>
          <select v-model="evalVersion" data-testid="eval-version">
            <option v-for="v in versions" :key="v.id" :value="v.版本号">{{ v.版本号 }}</option>
          </select>
          <label class="radio-line"><input v-model="policy" type="radio" value="equivalence" data-testid="policy-equivalence" /> 等价沿认同牌体证据</label>
          <label class="radio-line"><input v-model="policy" type="radio" value="strict" data-testid="policy-strict" /> 仅认新版联本版确认</label>
          <button class="btn primary" data-testid="eval-run" type="button" @click="runEvaluation">评估开放条件</button>
          <button class="btn" data-testid="apply-submit" type="button" :disabled="!evaluation || applying" @click="submitApplication">提交开放申请</button>
        </div>
      </div>

      <div v-if="evaluation" class="eval-result" :class="evaluation.approved ? 'approved' : 'blocked'" data-testid="eval-result">
        <div class="eval-banner">
          <strong data-testid="eval-decision">{{ evaluation.decision }}</strong>
          <span class="eval-path">核准路径：{{ pathLabel(evaluation.核准路径) }}</span>
        </div>
        <p class="eval-message" data-testid="eval-message">{{ evaluation.message }}</p>
        <div v-if="evaluation.blockers.length" class="blocker-list" data-testid="eval-blockers">
          <div v-for="(b, i) in evaluation.blockers" :key="i" class="blocker-card" :data-testid="`blocker-${b.牌体编号}`">
            <h5>{{ b.牌体编号 }}：暂不能开放</h5>
            <p>{{ b.原因 }}</p>
            <p class="require">处置要求：{{ b.要求 }}</p>
          </div>
        </div>
        <div v-if="evaluation.严格补确认建议.length" class="strict-hint" data-testid="strict-hint">
          也可要求导视岗用新版联补做本版确认：
          <span v-for="x in evaluation.严格补确认建议" :key="x.牌体编号" class="hint-chip">{{ x.牌体编号 }} → {{ x.新版联 }}</span>
        </div>
        <div class="table-scroll">
          <table class="data-table compact">
            <thead><tr><th>牌体</th><th>本版要求</th><th>评估状态</th><th>证据</th></tr></thead>
            <tbody>
              <tr v-for="it in evaluation.牌体评估" :key="it.牌体编号" :data-testid="`eval-sign-${it.牌体编号}`">
                <td><strong>{{ it.牌体编号 }}</strong></td>
                <td>{{ it.本版要求.安装位置 }}／{{ it.本版要求.指向区域 }}</td>
                <td><span class="status-badge" :class="assessClass(it.核验状态)">{{ it.核验状态 }}</span></td>
                <td class="evidence-cell">
                  <template v-if="it.本版回执">本版回执 {{ it.本版回执.回执编号 }}（{{ it.本版回执.联编号 }}）</template>
                  <template v-else-if="it.旧版回执.length">旧证 {{ it.旧版回执[it.旧版回执.length - 1].回执编号 }}（{{ it.旧版回执[it.旧版回执.length - 1].联编号 }}）</template>
                  <template v-else>无证据</template>
                </td>
              </tr>
            </tbody>
          </table>
        </div>
      </div>

      <h4 class="sub-title">开放申请台账</h4>
      <div class="table-scroll">
        <table class="data-table compact">
          <thead><tr><th>申请编号</th><th>开放点</th><th>版本/策略</th><th>申请人</th><th>受理状态</th><th>馆方裁定</th><th>操作</th></tr></thead>
          <tbody>
            <tr v-for="a in applications" :key="a.id" :data-testid="`app-row-${a.id}`">
              <td>{{ a.申请编号 }}</td>
              <td>{{ a.开放点 }}</td>
              <td>{{ a.版本号 }} / {{ a.策略 === 'strict' ? '严格' : '等价' }}</td>
              <td>{{ a.申请人 }}</td>
              <td><span class="status-badge" :class="a.status === '已核准' ? 'ok' : 'warn'">{{ a.status }}</span></td>
              <td>{{ a.裁定结论 || '待裁定' }}<div v-if="a.裁定人" class="sub">{{ a.裁定人 }} {{ a.裁定时间 }}</div></td>
              <td class="row-actions">
                <button class="link" :data-testid="`app-approve-${a.id}`" type="button" @click="ruling(a, '核准开放')">核准开放</button>
                <button class="link" :data-testid="`app-reject-${a.id}`" type="button" @click="ruling(a, '暂缓开放')">暂缓开放</button>
              </td>
            </tr>
            <tr v-if="!applications.length"><td colspan="7" class="empty-state">暂无开放申请，可在上方评估后提交</td></tr>
          </tbody>
        </table>
      </div>
    </section>

    <!-- 跨版追溯 -->
    <section class="panel" data-testid="trace-panel">
      <div class="panel-head">
        <h3>牌体回执跨版追溯</h3>
        <div class="filter-bar inline">
          <input v-model="traceCode" data-testid="trace-code" placeholder="牌体编号，如 S-1" />
          <button class="btn primary" data-testid="trace-run" type="button" @click="runTrace">追溯回执</button>
        </div>
      </div>
      <div v-if="trace" data-testid="trace-result">
        <p class="hint">{{ trace.说明 }}</p>
        <div class="count-chips">
          <span v-for="(cnt, ver) in trace.回执按版次计数" :key="ver" class="hint-chip">{{ ver }} 版回执 × {{ cnt }}</span>
        </div>
        <div class="table-scroll">
          <table class="data-table compact">
            <thead><tr><th>回执编号</th><th>实际下发联</th><th>版次</th><th>牌体</th><th>实际位置 / 指向</th><th>符合</th><th>回传时间 / 批次</th><th>补交</th></tr></thead>
            <tbody>
              <tr v-for="r in trace.回执" :key="r.回执编号" :data-testid="`trace-receipt-${r.回执编号}`">
                <td>{{ r.回执编号 }}</td>
                <td>{{ r.联编号 }}</td>
                <td>{{ r.版本号 }}</td>
                <td>{{ r.牌体编号 }}</td>
                <td>{{ r.实际安装位置 }}／{{ r.实际指向区域 }}</td>
                <td><span :class="r.符合版本要求 ? 'ok-text' : 'bad-text'">{{ r.符合版本要求 ? '符合' : '不符' }}</span></td>
                <td>{{ r.回传时间 }}<div class="sub">{{ r.批次号 }}</div></td>
                <td>{{ r.补交 ? '是（补交原联）' : '否' }}</td>
              </tr>
              <tr v-if="!trace.回执.length"><td colspan="8" class="empty-state">该牌体暂无回执</td></tr>
            </tbody>
          </table>
        </div>
      </div>
    </section>

    <!-- 联详情 -->
    <div v-if="detailSlip" class="modal-backdrop" data-testid="detail-modal" @click.self="detailSlip = null">
      <div class="modal wide">
        <h3>
          安装联 {{ detailSlip.联编号 }}
          <span class="status-badge" :class="statusClass(detailSlip.status)">{{ detailSlip.status }}</span>
        </h3>
        <p class="sub">{{ detailSlip.联名称 }}｜{{ detailSlip.版本号 }}（{{ detailSlip.导视版本 }}）｜{{ detailSlip.安装区域 }}｜{{ detailSlip.载体形式 }}｜{{ detailSlip.领用班组 || '未分配' }}/{{ detailSlip.领用人 || '未领用' }}</p>
        <p v-if="detailSlip.备注说明" class="hint">{{ detailSlip.备注说明 }}</p>
        <div class="table-scroll">
          <table class="data-table compact">
            <thead><tr><th>牌体</th><th>联面要求位置</th><th>联面要求指向</th><th>开放点</th><th>回传凭据</th></tr></thead>
            <tbody>
              <tr v-for="item in detailSlip.items" :key="item.牌体编号" :data-testid="`detail-item-${item.牌体编号}`">
                <td><strong>{{ item.牌体编号 }}</strong></td>
                <td>{{ item.安装位置 }}</td>
                <td>{{ item.指向区域 }}</td>
                <td>{{ item.关联开放点 || '—' }}</td>
                <td>
                  <template v-if="receiptOf(detailSlip, item.牌体编号)">
                    <span class="ok-text">{{ receiptOf(detailSlip, item.牌体编号)?.回执编号 }}</span><br />
                    <span class="sub">
                      {{ receiptOf(detailSlip, item.牌体编号)?.实际安装位置 }}／{{ receiptOf(detailSlip, item.牌体编号)?.实际指向区域 }}<br />
                      {{ receiptOf(detailSlip, item.牌体编号)?.回传时间 }}<span v-if="receiptOf(detailSlip, item.牌体编号)?.补交">｜补交原联</span>
                    </span>
                  </template>
                  <span v-else class="bad-text">未回传</span>
                </td>
              </tr>
            </tbody>
          </table>
        </div>
        <div class="page-actions" style="margin-top: 14px">
          <button class="btn" type="button" @click="detailSlip = null">关闭</button>
          <button class="btn" :data-testid="`detail-sheet-${detailSlip.id}`" type="button" @click="downloadSheet(detailSlip)">下载现场联单 CSV</button>
          <button class="btn primary" :data-testid="`detail-receipt-${detailSlip.id}`" type="button" @click="openReceipt(detailSlip)">现场回传</button>
          <button class="btn" :data-testid="`detail-batch-${detailSlip.id}`" type="button" @click="openBatch(detailSlip)">批量回传</button>
        </div>
      </div>
    </div>

    <!-- 发联 -->
    <div v-if="issueOpen" class="modal-backdrop" data-testid="issue-modal" @click.self="issueOpen = false">
      <form class="modal" @submit.prevent="submitIssue">
        <h3>按导视版本 + 安装区域发联</h3>
        <label class="create-field"><span>导视版本 *</span>
          <select v-model="issueForm.版本号" data-testid="issue-version" required>
            <option value="" disabled>选择已发布版本</option>
            <option v-for="v in versions" :key="v.id" :value="v.版本号" :disabled="v.status !== '已发布'">{{ v.版本号 }} · {{ v.版本名称 }}（{{ v.status }}）</option>
          </select>
        </label>
        <label class="create-field"><span>安装区域 *</span>
          <input v-model="issueForm.安装区域" list="zone-options" data-testid="issue-zone" placeholder="如 北馆 / 南馆" required />
          <datalist id="zone-options">
            <option v-for="z in zoneOptions" :key="z" :value="z"></option>
          </datalist>
        </label>
        <div v-if="issueZoneSpecs.length" class="issue-codes">
          <span class="sub">本分区牌体（默认全部发联，可勾选子集）：</span>
          <label v-for="s in issueZoneSpecs" :key="s.牌体编号" class="code-check">
            <input v-model="issueForm.牌体编号" type="checkbox" :value="s.牌体编号" :data-testid="`issue-code-${s.牌体编号}`" />
            {{ s.牌体编号 }}（{{ s.安装位置 }}）
          </label>
        </div>
        <label class="create-field"><span>领用班组</span><input v-model="issueForm.领用班组" data-testid="issue-team" placeholder="如 导视安装一班" /></label>
        <label class="create-field"><span>领用人</span><input v-model="issueForm.领用人" data-testid="issue-claimant" placeholder="现场负责人" /></label>
        <label class="create-field"><span>载体形式</span>
          <select v-model="issueForm.载体形式" data-testid="issue-carrier">
            <option>电子安装联</option><option>纸质旧联</option>
          </select>
        </label>
        <label class="create-field"><span>联编号（留空自动生成）</span><input v-model="issueForm.联编号" data-testid="issue-code-id" placeholder="如 AZL-V2-BEI-002" /></label>
        <label class="create-field"><span>备注</span><input v-model="issueForm.备注说明" data-testid="issue-remark" /></label>
        <div v-if="issueError" class="error-text" data-testid="issue-error">{{ issueError }}</div>
        <div class="page-actions">
          <button class="btn" type="button" @click="issueOpen = false">取消</button>
          <button class="btn primary" data-testid="issue-submit" type="submit" :disabled="issuing">{{ issuing ? '下发中…' : '确认发联' }}</button>
        </div>
      </form>
    </div>

    <!-- 单条回传 -->
    <div v-if="receiptOpen" class="modal-backdrop" data-testid="receipt-modal" @click.self="receiptOpen = false">
      <form class="modal" @submit.prevent="submitReceipt">
        <h3>现场回传安装凭据 · {{ receiptSlip?.联编号 }}</h3>
        <p class="sub">本联分区：{{ receiptSlip?.安装区域 }}；回执关联本联明细牌体，跨区牌体将被拒绝。</p>
        <label class="create-field"><span>牌体编号 *（可选本联明细，也可手动输入校验归属）</span>
          <input v-model="receiptForm.牌体编号" list="receipt-sign-options" data-testid="receipt-sign" placeholder="如 S-2" required />
          <datalist id="receipt-sign-options">
            <option v-for="i in receiptSlip?.items || []" :key="i.牌体编号" :value="i.牌体编号">{{ i.安装位置 }} / {{ i.指向区域 }}</option>
          </datalist>
        </label>
        <div v-if="receiptItem" class="spec-hint" data-testid="receipt-required">
          联面要求：{{ receiptItem.安装位置 }}／{{ receiptItem.指向区域 }}（开放点 {{ receiptItem.关联开放点 }}）
        </div>
        <label class="create-field"><span>实际安装位置</span><input v-model="receiptForm.实际安装位置" data-testid="receipt-location" /></label>
        <label class="create-field"><span>实际指向区域</span><input v-model="receiptForm.实际指向区域" data-testid="receipt-direction" /></label>
        <label class="create-field"><span>安装人</span><input v-model="receiptForm.安装人" data-testid="receipt-person" /></label>
        <label class="create-field"><span>凭据编号（照片 / 定位凭证）</span><input v-model="receiptForm.凭据编号" data-testid="receipt-credential" /></label>
        <label class="create-field"><span>凭据说明</span><input v-model="receiptForm.凭据说明" data-testid="receipt-note" /></label>
        <label class="create-field"><span>备注</span><input v-model="receiptForm.备注" data-testid="receipt-remark" /></label>
        <label class="code-check">
          <input v-model="receiptForm.补交" type="checkbox" data-testid="receipt-supplement" />
          该回执为原批次失败后的补交（仍关联原联）
        </label>
        <div v-if="receiptError" class="error-text" data-testid="receipt-error">{{ receiptError }}</div>
        <div v-if="receiptOk" class="ok-text" data-testid="receipt-ok">{{ receiptOk }}</div>
        <div class="page-actions">
          <button class="btn" type="button" @click="receiptOpen = false">关闭</button>
          <button class="btn primary" data-testid="receipt-submit" type="submit" :disabled="submitting">{{ submitting ? '回传中…' : '提交回执' }}</button>
        </div>
      </form>
    </div>

    <!-- 批量回传 -->
    <div v-if="batchOpen" class="modal-backdrop" data-testid="batch-modal" @click.self="batchOpen = false">
      <div class="modal wide">
        <h3>批量回传 · {{ batchSlip?.联编号 }}</h3>
        <p class="sub">逐条校验：合法回执立即入账，失败条目返回原因；失败后可补交，回执始终关联原下发联。</p>
        <div class="batch-rows">
          <div v-for="(row, idx) in batchRows" :key="idx" class="batch-row">
            <input v-model="row.牌体编号" list="batch-sign-options" :data-testid="`batch-sign-${idx}`" placeholder="牌体编号" />
            <input v-model="row.实际指向区域" :data-testid="`batch-direction-${idx}`" placeholder="实际指向（留空按联面要求）" />
            <input v-model="row.安装人" :data-testid="`batch-person-${idx}`" placeholder="安装人" />
            <button class="btn ghost" type="button" @click="batchRows.splice(idx, 1)">删除</button>
          </div>
          <datalist id="batch-sign-options">
            <option v-for="i in batchSlip?.items || []" :key="i.牌体编号" :value="i.牌体编号"></option>
          </datalist>
        </div>
        <button class="btn" data-testid="batch-add-row" type="button" @click="addBatchRow">添加一行</button>
        <div v-if="batchResult" class="batch-result" data-testid="batch-result">
          <p :class="batchResult.failed ? 'warn-text' : 'ok-text'">{{ batchResult.message }}</p>
          <table class="data-table compact">
            <tbody>
              <tr v-for="r in batchResult.results" :key="r.index" :data-testid="`batch-result-${r.index}`">
                <td>{{ r.牌体编号 || `第 ${r.index} 条` }}</td>
                <td><span :class="r.ok ? 'ok-text' : 'bad-text'">{{ r.ok ? '成功' : '失败' }}</span></td>
                <td>{{ r.message }}</td>
              </tr>
            </tbody>
          </table>
        </div>
        <div v-if="batchError" class="error-text" data-testid="batch-error">{{ batchError }}</div>
        <div class="page-actions">
          <button class="btn" type="button" @click="batchOpen = false">关闭</button>
          <button class="btn primary" data-testid="batch-submit" type="button" :disabled="batching" @click="submitBatch">{{ batching ? '提交中…' : '提交批量回传' }}</button>
        </div>
      </div>
    </div>
  </section>
</template>

<script setup lang="ts">
import { computed, onMounted, ref, watch } from 'vue'

import {
  downloadSlipSheet,
  signageApi,
  type BatchResult,
  type OpenApplication,
  type OpenEvaluation,
  type Receipt,
  type SignVersion,
  type Slip,
  type Summary,
  type TraceResult,
  type Verification,
} from '@/api/signage-install'

const slipStatuses = ['待领用', '已下发', '已领用', '回传中', '部分回传', '已回传齐', '已核验', '已撤回']

const notice = ref<{ type: 'ok' | 'error'; text: string } | null>(null)
let noticeTimer: number | undefined

function showNotice(type: 'ok' | 'error', text: string) {
  notice.value = { type, text }
  if (noticeTimer) window.clearTimeout(noticeTimer)
  noticeTimer = window.setTimeout(() => {
    notice.value = null
  }, 7000)
}

function errMsg(error: unknown): string {
  return error instanceof Error ? error.message : '操作失败，请稍后重试'
}

const summary = ref<Summary | null>(null)
const versions = ref<SignVersion[]>([])
const slips = ref<Slip[]>([])
const applications = ref<OpenApplication[]>([])

const receiptTotal = computed(() => slips.value.reduce((sum, s) => sum + s.receipts.length, 0))
const supplementTotal = computed(() => slips.value.reduce((sum, s) => sum + s.receipts.filter((r) => r.补交).length, 0))

const slipFilter = ref({ version: '', zone: '', status: '', keyword: '' })

const filteredSlips = computed(() => {
  const zone = slipFilter.value.zone.trim()
  const keyword = slipFilter.value.keyword.trim().toLowerCase()
  return slips.value.filter((s) => {
    if (slipFilter.value.version && s.版本号 !== slipFilter.value.version) return false
    if (zone && !s.安装区域.includes(zone)) return false
    if (slipFilter.value.status && s.status !== slipFilter.value.status) return false
    if (keyword) {
      const haystack = [s.联编号, s.联名称, s.领用班组, s.领用人, ...s.items.map((i) => i.牌体编号)]
        .join(' ')
        .toLowerCase()
      if (!haystack.includes(keyword)) return false
    }
    return true
  })
})

const zoneOptions = computed(() => {
  const set = new Set<string>()
  versions.value.forEach((v) => v.specs.forEach((s) => s.安装区域 && set.add(s.安装区域)))
  return [...set]
})

const gateOptions = computed(() => {
  const preferred = evalVersion.value || summary.value?.最新版本号 || ''
  const version = versions.value.find((v) => v.版本号 === preferred) || versions.value[versions.value.length - 1]
  const set = new Set<string>()
  ;(version?.specs || []).forEach((s) => s.关联开放点 && set.add(s.关联开放点 as string))
  return [...set]
})

function conformingCount(slip: Slip): number {
  return slip.receipts.filter((r) => r.符合版本要求).length
}

function pendingCodes(slip: Slip): string[] {
  const done = new Set(slip.receipts.map((r) => r.牌体编号))
  return slip.items.map((i) => i.牌体编号).filter((code) => !done.has(code))
}

function receiptOf(slip: Slip | null, code: string): Receipt | undefined {
  if (!slip) return undefined
  return slip.receipts.find((r) => r.牌体编号 === code)
}

function statusClass(status: string): string {
  if (['已核验', '已回传齐', '已核准'].includes(status)) return 'ok'
  if (['部分回传', '回传中', '已领用', '已下发', '待领用', '待补证', '受理'].includes(status)) return 'warn'
  if (['已撤回', '已驳回', '暂缓开放'].includes(status)) return 'bad'
  return 'draft'
}

function assessClass(status: string): string {
  if (status === '已按本版布设') return 'ok'
  if (status.startsWith('旧版已装且规格一致')) return 'equiv'
  if (status.includes('变更') || status.includes('不符')) return 'warn'
  if (status === '未安装') return 'bad'
  return 'draft'
}

function pathLabel(path: OpenEvaluation['核准路径']): string {
  if (path === 'current_version') return '本版安装联回执确认'
  if (path === 'equivalence') return '同牌体同位置同指向 · 旧证等价沿认'
  return '未通过'
}

function percent(value: number): string {
  return `${Math.round(value * 100)}%`
}

async function loadSlips() {
  try {
    const page = await signageApi.slips()
    slips.value = page.items
    if (detailSlip.value) {
      detailSlip.value = slips.value.find((s) => s.id === detailSlip.value?.id) ?? detailSlip.value
    }
    if (receiptSlip.value) {
      receiptSlip.value = slips.value.find((s) => s.id === receiptSlip.value?.id) ?? receiptSlip.value
    }
    if (batchSlip.value) {
      batchSlip.value = slips.value.find((s) => s.id === batchSlip.value?.id) ?? batchSlip.value
    }
  } catch (error) {
    showNotice('error', errMsg(error))
  }
}

async function loadAll() {
  try {
    const [summaryData, versionPage, slipPage, appPage] = await Promise.all([
      signageApi.summary(),
      signageApi.versions(),
      signageApi.slips(),
      signageApi.applications(),
    ])
    summary.value = summaryData
    versions.value = versionPage.items
    slips.value = slipPage.items
    applications.value = appPage.items
    if (!verifyVersion.value) verifyVersion.value = summaryData.最新版本号 || versions.value[versions.value.length - 1]?.版本号 || ''
    if (!evalVersion.value) evalVersion.value = verifyVersion.value
    if (!gate.value && gateOptions.value.length) gate.value = gateOptions.value[0]
  } catch (error) {
    showNotice('error', errMsg(error))
  }
  await Promise.allSettled([runVerification(), runEvaluation(), runTrace()])
}

// ------------------------------------------------------------ 联详情 / 领用

const detailSlip = ref<Slip | null>(null)

function openDetail(row: Slip) {
  detailSlip.value = row
}

async function downloadSheet(row: Slip) {
  try {
    await downloadSlipSheet(row)
    showNotice('ok', `安装联 ${row.联编号} 现场联单已导出`)
  } catch (error) {
    showNotice('error', errMsg(error))
  }
}

async function claim(row: Slip) {
  try {
    const result = await signageApi.claimSlip(row.id)
    if (!result.ok) throw new Error(result.message)
    showNotice('ok', result.message)
    await loadSlips()
  } catch (error) {
    showNotice('error', errMsg(error))
  }
}

// ------------------------------------------------------------ 发联

const issueOpen = ref(false)
const issuing = ref(false)
const issueError = ref('')
const issueForm = ref({
  版本号: '',
  安装区域: '',
  牌体编号: [] as string[],
  领用班组: '',
  领用人: '',
  载体形式: '电子安装联',
  联编号: '',
  备注说明: '',
})

const issueZoneSpecs = computed(() => {
  const version = versions.value.find((v) => v.版本号 === issueForm.value.版本号)
  const zone = issueForm.value.安装区域.trim()
  if (!version || !zone) return []
  return version.specs.filter((s) => s.安装区域 === zone)
})

watch(issueZoneSpecs, (specs) => {
  issueForm.value.牌体编号 = specs.map((s) => s.牌体编号)
})

function openIssue() {
  issueForm.value = {
    版本号: verifyVersion.value || versions.value[versions.value.length - 1]?.版本号 || '',
    安装区域: '',
    牌体编号: [],
    领用班组: '',
    领用人: '',
    载体形式: '电子安装联',
    联编号: '',
    备注说明: '',
  }
  issueError.value = ''
  issueOpen.value = true
}

async function submitIssue() {
  issuing.value = true
  issueError.value = ''
  try {
    const allCodes = issueZoneSpecs.value.map((s) => s.牌体编号)
    const selected = issueForm.value.牌体编号
    const body: Record<string, unknown> = {
      版本号: issueForm.value.版本号,
      安装区域: issueForm.value.安装区域.trim(),
      领用班组: issueForm.value.领用班组,
      领用人: issueForm.value.领用人,
      载体形式: issueForm.value.载体形式,
      联编号: issueForm.value.联编号,
      备注说明: issueForm.value.备注说明,
    }
    if (selected.length && selected.length !== allCodes.length) body.牌体编号 = selected
    const result = await signageApi.issueSlip(body)
    if (!result.ok) throw new Error(result.message)
    issueOpen.value = false
    showNotice('ok', result.message)
    await loadAll()
    detailSlip.value = result.entry
  } catch (error) {
    issueError.value = errMsg(error)
  } finally {
    issuing.value = false
  }
}

// ------------------------------------------------------------ 单条回传

const receiptOpen = ref(false)
const submitting = ref(false)
const receiptError = ref('')
const receiptOk = ref('')
const receiptSlip = ref<Slip | null>(null)
const receiptForm = ref({
  牌体编号: '',
  实际安装位置: '',
  实际指向区域: '',
  安装人: '',
  凭据编号: '',
  凭据说明: '',
  备注: '',
  补交: false,
})

const receiptItem = computed(() => receiptSlip.value?.items.find((i) => i.牌体编号 === receiptForm.value.牌体编号) ?? null)

watch(receiptItem, (item) => {
  if (item) {
    receiptForm.value.实际安装位置 = item.安装位置
    receiptForm.value.实际指向区域 = item.指向区域
  }
})

function openReceipt(row: Slip) {
  receiptSlip.value = row
  receiptForm.value = {
    牌体编号: '',
    实际安装位置: '',
    实际指向区域: '',
    安装人: row.领用人 || '',
    凭据编号: '',
    凭据说明: '',
    备注: '',
    补交: false,
  }
  receiptError.value = ''
  receiptOk.value = ''
  receiptOpen.value = true
}

async function submitReceipt() {
  if (!receiptSlip.value) return
  submitting.value = true
  receiptError.value = ''
  receiptOk.value = ''
  try {
    const result = await signageApi.receipt(receiptSlip.value.id, { ...receiptForm.value })
    if (!result.ok) {
      receiptError.value = result.message
      return
    }
    receiptOk.value = result.message
    showNotice('ok', result.message)
    await loadSlips()
  } catch (error) {
    receiptError.value = errMsg(error)
  } finally {
    submitting.value = false
  }
}

// ------------------------------------------------------------ 批量回传

type BatchRow = { 牌体编号: string; 实际指向区域: string; 安装人: string }

const batchOpen = ref(false)
const batching = ref(false)
const batchError = ref('')
const batchSlip = ref<Slip | null>(null)
const batchRows = ref<BatchRow[]>([])
const batchResult = ref<BatchResult | null>(null)

function openBatch(row: Slip) {
  batchSlip.value = row
  batchRows.value = [
    { 牌体编号: '', 实际指向区域: '', 安装人: row.领用人 || '' },
    { 牌体编号: '', 实际指向区域: '', 安装人: row.领用人 || '' },
  ]
  batchResult.value = null
  batchError.value = ''
  batchOpen.value = true
}

function addBatchRow() {
  batchRows.value.push({ 牌体编号: '', 实际指向区域: '', 安装人: batchSlip.value?.领用人 || '' })
}

async function submitBatch() {
  if (!batchSlip.value) return
  const rows = batchRows.value.filter((r) => r.牌体编号.trim())
  if (!rows.length) {
    batchError.value = '请至少填写一条带牌体编号的回传记录'
    return
  }
  batching.value = true
  batchError.value = ''
  batchResult.value = null
  try {
    const result = await signageApi.batchReceipt(
      batchSlip.value.id,
      rows.map((r) => ({
        牌体编号: r.牌体编号.trim(),
        实际指向区域: r.实际指向区域.trim(),
        安装人: r.安装人.trim(),
      })),
    )
    if (!result.results) {
      batchError.value = result.message || '批量回传失败'
      return
    }
    batchResult.value = result
    if (result.failed === 0) showNotice('ok', result.message)
    else showNotice('error', result.message)
    await loadSlips()
  } catch (error) {
    batchError.value = errMsg(error)
  } finally {
    batching.value = false
  }
}

// ------------------------------------------------------------ 核验 / 评估 / 申请 / 追溯

const verifyVersion = ref('')
const verification = ref<Verification | null>(null)

async function runVerification() {
  try {
    verification.value = await signageApi.verification(verifyVersion.value || 'latest')
  } catch (error) {
    showNotice('error', errMsg(error))
  }
}

const gate = ref('北入口')
const evalVersion = ref('')
const policy = ref<string>('equivalence')
const evaluation = ref<OpenEvaluation | null>(null)
const applying = ref(false)

async function runEvaluation() {
  if (!gate.value.trim()) return
  try {
    evaluation.value = await signageApi.evaluate(gate.value.trim(), evalVersion.value || 'latest', policy.value)
  } catch (error) {
    showNotice('error', errMsg(error))
  }
}

async function submitApplication() {
  if (!evaluation.value) return
  applying.value = true
  try {
    const result = await signageApi.createApplication({
      开放点: gate.value.trim(),
      版本号: evalVersion.value || 'latest',
      策略: policy.value,
      申请人: '馆方值班经理',
      申请单位: '馆方开放办',
    })
    if (!result.ok) throw new Error(result.message)
    showNotice('ok', result.message)
    const page = await signageApi.applications()
    applications.value = page.items
  } catch (error) {
    showNotice('error', errMsg(error))
  } finally {
    applying.value = false
  }
}

async function ruling(app: OpenApplication, conclusion: '核准开放' | '暂缓开放') {
  try {
    const result = await signageApi.ruling(app.id, { 裁定结论: conclusion, 裁定人: '馆方验收负责人' })
    if (!result.ok) throw new Error(result.message)
    showNotice('ok', result.message)
    const page = await signageApi.applications()
    applications.value = page.items
  } catch (error) {
    showNotice('error', errMsg(error))
  }
}

const traceCode = ref('S-1')
const trace = ref<TraceResult | null>(null)

async function runTrace() {
  if (!traceCode.value.trim()) return
  try {
    trace.value = await signageApi.trace(traceCode.value.trim())
  } catch (error) {
    showNotice('error', errMsg(error))
  }
}

async function resetScenario() {
  const confirmed = window.confirm('确定把导视安装联数据重置为 S11 标准剧情（V1/V2、S-1~S-4、四张联）？当前回传与申请将被清空。')
  if (!confirmed) return
  try {
    await signageApi.reset()
    showNotice('ok', '场景数据已重置')
    detailSlip.value = null
    receiptOpen.value = false
    batchOpen.value = false
    await loadAll()
  } catch (error) {
    showNotice('error', errMsg(error))
  }
}

onMounted(loadAll)
</script>

<style scoped>
.panel {
  background: #fff;
  border: 1px solid var(--border);
  border-radius: 12px;
  padding: 16px 18px;
  margin: 16px 0;
}
.panel-head {
  display: flex;
  justify-content: space-between;
  align-items: flex-start;
  gap: 12px;
  flex-wrap: wrap;
}
.panel h3,
.panel h4.sub-title {
  margin: 0 0 10px;
  font-size: 17px;
  color: #192e27;
}
.filter-bar.inline {
  margin: 0;
  background: transparent;
  border: none;
  padding: 0;
  align-items: center;
}
.filter-bar.wrap {
  flex-wrap: wrap;
}
.filter-bar input,
.filter-bar select,
.batch-row input,
.issue-codes select {
  font: inherit;
  border: 1px solid #9eafa4;
  border-radius: 6px;
  padding: 7px 9px;
  font-size: 13px;
  background: #fff;
}
.radio-line,
.code-check {
  display: inline-flex;
  align-items: center;
  gap: 6px;
  font-size: 13px;
  color: #344e40;
  white-space: nowrap;
}
.notice-banner {
  border-radius: 8px;
  padding: 10px 14px;
  font-size: 13px;
  margin: 10px 0;
  border: 1px solid;
}
.notice-banner.ok {
  background: #eaf6ec;
  border-color: #b7dfc0;
  color: #166534;
}
.notice-banner.error {
  background: #fdecea;
  border-color: #f3c2bd;
  color: #b42318;
}
.sub {
  color: var(--muted);
  font-size: 12px;
}
.hint {
  color: var(--muted);
  font-size: 13px;
  line-height: 1.7;
  margin: 6px 0 12px;
}
.zone-tag {
  display: inline-block;
  background: #e6ede7;
  color: #344e40;
  border-radius: 999px;
  padding: 2px 10px;
  font-size: 12px;
  font-weight: 600;
}
.status-badge {
  display: inline-block;
  border-radius: 999px;
  padding: 2px 10px;
  font-size: 12px;
  font-weight: 600;
  white-space: nowrap;
  background: #eef1f4;
  color: #475569;
}
.status-badge.ok { background: #e3f4e8; color: #166534; }
.status-badge.warn { background: #fdf3e0; color: #9a5b06; }
.status-badge.equiv { background: #e7f0fd; color: #1d4ed8; }
.status-badge.bad { background: #fdecea; color: #b42318; }
.status-badge.draft { background: #eef1f4; color: #475569; }
.ok-text { color: #166534; font-weight: 600; }
.warn-text { color: #9a5b06; font-weight: 600; }
.bad-text { color: #b42318; font-weight: 600; }
.equiv-text { color: #1d4ed8; font-weight: 600; }
.version-card {
  border: 1px solid var(--border);
  border-radius: 10px;
  padding: 12px;
  margin-bottom: 12px;
  background: #fbfdfb;
}
.version-head {
  display: flex;
  align-items: center;
  gap: 10px;
  flex-wrap: wrap;
  margin-bottom: 8px;
}
.data-table.compact th,
.data-table.compact td {
  padding: 7px 9px;
  font-size: 12.5px;
}
.evidence-cell { min-width: 180px; }
.equiv-cell { min-width: 220px; color: #50665e; font-size: 12px; line-height: 1.6; }
.verify-summary {
  display: flex;
  flex-wrap: wrap;
  gap: 14px;
  background: #f4f8f5;
  border: 1px solid var(--border);
  border-radius: 10px;
  padding: 10px 14px;
  font-size: 13px;
  margin-bottom: 12px;
}
.verify-summary b { font-size: 17px; margin-left: 4px; }
.zone-block { margin-bottom: 14px; }
.zone-head h4 { margin: 0 0 8px; font-size: 15px; color: #192e27; }
.zone-head small { color: var(--muted); font-weight: 400; margin-left: 8px; }
.eval-result {
  border-radius: 10px;
  padding: 14px;
  margin: 12px 0;
  border: 1px solid;
}
.eval-result.approved { background: #f1f9f3; border-color: #b7dfc0; }
.eval-result.blocked { background: #fdf3f2; border-color: #f0c4bf; }
.eval-banner {
  display: flex;
  justify-content: space-between;
  align-items: center;
  gap: 10px;
  flex-wrap: wrap;
  font-size: 16px;
}
.eval-result.approved .eval-banner strong { color: #166534; }
.eval-result.blocked .eval-banner strong { color: #b42318; }
.eval-path { font-size: 12.5px; color: var(--muted); }
.eval-message { font-size: 13px; line-height: 1.7; margin: 8px 0; }
.blocker-list { display: grid; gap: 8px; margin: 10px 0; }
.blocker-card {
  background: #fff;
  border: 1px solid #f0c4bf;
  border-left: 4px solid #d92d20;
  border-radius: 8px;
  padding: 10px 12px;
}
.blocker-card h5 { margin: 0 0 4px; color: #b42318; font-size: 14px; }
.blocker-card p { margin: 2px 0; font-size: 12.5px; line-height: 1.7; }
.blocker-card .require { color: #7a271a; }
.strict-hint {
  background: #eef4ff;
  border: 1px solid #c6d8fb;
  border-radius: 8px;
  padding: 8px 12px;
  font-size: 13px;
  margin: 8px 0;
}
.hint-chip {
  display: inline-block;
  background: #e7f0fd;
  color: #1d4ed8;
  border-radius: 999px;
  padding: 2px 10px;
  font-size: 12px;
  margin: 2px 4px 2px 0;
}
.count-chips { margin-bottom: 10px; }
.modal.wide { width: min(960px, 100%); }
.issue-codes {
  border: 1px dashed var(--border);
  border-radius: 8px;
  padding: 8px 10px;
  margin-bottom: 10px;
  display: flex;
  flex-wrap: wrap;
  gap: 8px 14px;
  align-items: center;
}
.spec-hint {
  background: #f4f8f5;
  border: 1px solid var(--border);
  border-radius: 6px;
  padding: 8px 10px;
  font-size: 12.5px;
  color: #344e40;
  margin-bottom: 10px;
}
.batch-rows { display: grid; gap: 8px; margin-bottom: 10px; }
.batch-row {
  display: grid;
  grid-template-columns: 140px 1fr 140px auto;
  gap: 8px;
  align-items: center;
}
.batch-result { margin-top: 12px; }
@media (max-width: 720px) {
  .batch-row { grid-template-columns: 1fr 1fr; }
}
</style>
