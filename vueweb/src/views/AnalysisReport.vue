<template>
  <div class="analysis-report-page" v-loading="loading">
    <div class="page-header">
      <div>
        <h2>分析报告</h2>
        <p>当前页面用于执行分析并查看这条真实上传数据的指标级报告。</p>
      </div>
      <div class="header-actions">
        <el-button @click="goBack">返回列表</el-button>
        <el-button type="primary" :loading="jobRunning" @click="runAnalysis">开始分析</el-button>
      </div>
    </div>

    <div v-if="jobVisible" class="panel progress-panel">
      <div class="panel-header">
        <div>
          <h3>分析任务进度</h3>
          <p>{{ jobState.message || '正在等待进度更新' }}</p>
        </div>
        <div class="progress-badge">{{ jobState.progress }}%</div>
      </div>
      <el-progress :percentage="jobState.progress" :status="progressStatus" :stroke-width="18" />
      <div class="progress-meta">
        <span>任务ID：{{ jobState.jobId || '-' }}</span>
        <span>{{ jobStatusText }}</span>
      </div>
    </div>

    <div class="summary-grid">
      <div class="summary-card accent-blue">
        <span class="summary-label">分析医院</span>
        <strong>{{ summary.scope_hospital_name || '-' }}</strong>
      </div>
      <div class="summary-card accent-green">
        <span class="summary-label">分析医生</span>
        <strong>{{ summary.scope_doctor_name || '-' }}</strong>
      </div>
      <div class="summary-card accent-gold">
        <span class="summary-label">同密钥样本数</span>
        <strong>{{ summary.same_key_record_count || 0 }}</strong>
      </div>
      <div class="summary-card accent-red">
        <span class="summary-label">总参考指数</span>
        <strong>{{ formatPercent(summary.total_reference_index) }}</strong>
      </div>
    </div>

    <div class="panel">
      <div class="panel-header">
        <div>
          <h3>目标数据</h3>
          <p>这条记录就是本次隐私求交和相似度报告的分析对象。</p>
        </div>
      </div>

      <div class="target-card">
        <div class="target-item">
          <span>记录 ID</span>
          <strong>{{ targetRecord.record_id || route.query.record_id || '-' }}</strong>
        </div>
        <div class="target-item">
          <span>密钥 ID</span>
          <strong>{{ targetRecord.key_id || route.query.key_id || '-' }}</strong>
        </div>
        <div class="target-item">
          <span>上传时间</span>
          <strong>{{ targetRecord.created_at || route.query.created_at || '-' }}</strong>
        </div>
        <div class="target-item">
          <span>指标数量</span>
          <strong>{{ summary.indicator_count || 0 }}</strong>
        </div>
      </div>
    </div>

    <el-alert
      v-if="!summary.has_result"
      type="info"
      show-icon
      :closable="false"
      title="点击“开始分析”后生成指标相似度报告。"
    />

    <div v-if="summary.has_result" class="panel">
      <div class="panel-header">
        <div>
          <h3>指标分析报告</h3>
          <p>每个指标都与本医院同一把密钥下的全部同指标数据做隐私求交，并输出相似度。</p>
        </div>
      </div>

      <div class="result-grid">
        <div
          v-for="item in analysisResults"
          :key="item.field"
          class="result-card"
        >
          <div class="result-header">
            <div>
              <h4>{{ item.label }}</h4>
              <p>字段名：{{ item.field }}</p>
            </div>
            <div class="score-badge">{{ formatPercent(item.similarity_score) }}</div>
          </div>

          <div class="result-meta">
            <span>命中次数：{{ item.match_count }}</span>
            <span>比较样本数：{{ item.compared_count }}</span>
          </div>

          <div class="matched-fields">
            <span class="matched-title">指标说明</span>
            <div class="matched-list">
              <el-tag size="small" effect="plain">
                {{ item.match_mode === 'exact' ? '精确匹配' : '容差匹配' }}
              </el-tag>
              <el-tag v-if="item.match_mode !== 'exact'" size="small" effect="plain">
                容差：±{{ item.tolerance }}
              </el-tag>
              <el-tag v-if="item.match_mode !== 'exact'" size="small" effect="plain">
                固定容差：±{{ item.base_tolerance }}
              </el-tag>
              <el-tag v-if="item.match_mode !== 'exact' && Number(item.relative_ratio || 0) > 0" size="small" effect="plain">
                比例容差：{{ formatRatio(item.relative_ratio) }}
              </el-tag>
              <el-tag size="small" effect="plain">
                {{ item.tolerance_description }}
              </el-tag>
            </div>
          </div>
        </div>
      </div>
    </div>
  </div>
</template>

<script setup>
import { computed, onBeforeUnmount, onMounted, reactive, ref } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { ElMessage } from 'element-plus'
import request from '../utils/request'

const route = useRoute()
const router = useRouter()

const loading = ref(false)
const pollingTimer = ref(null)
const pollErrorCount = ref(0)
const report = ref({
  summary: {},
  target_record: null,
  analysis_results: []
})
const jobState = reactive({
  jobId: '',
  status: 'idle',
  progress: 0,
  message: '',
  error: ''
})

const summary = computed(() => report.value.summary || {})
const targetRecord = computed(() => report.value.target_record || {})
const analysisResults = computed(() => report.value.analysis_results || [])
const jobStorageKey = computed(() => `analysis_job_${route.query.record_id || 'unknown'}`)
const reportStorageKey = computed(() => `analysis_report_${route.query.record_id || 'unknown'}`)
const jobRunning = computed(() => ['pending', 'running'].includes(jobState.status))
const jobVisible = computed(() => ['pending', 'running', 'completed', 'failed'].includes(jobState.status))
const progressStatus = computed(() => {
  if (jobState.status === 'failed') {
    return 'exception'
  }
  if (jobState.status === 'completed') {
    return 'success'
  }
  return ''
})
const jobStatusText = computed(() => {
  const map = {
    pending: '等待中',
    running: '执行中',
    completed: '已完成',
    failed: '失败',
    idle: '-'
  }
  return map[jobState.status] || jobState.status
})

const goBack = () => {
  router.push({ name: 'Analysis' })
}

const persistJobState = () => {
  if (!jobState.jobId) {
    localStorage.removeItem(jobStorageKey.value)
    return
  }

  localStorage.setItem(jobStorageKey.value, JSON.stringify({
    jobId: jobState.jobId,
    status: jobState.status,
    progress: jobState.progress,
    message: jobState.message,
    error: jobState.error
  }))
}

const persistReportState = () => {
  if (!report.value?.summary?.has_result) {
    localStorage.removeItem(reportStorageKey.value)
    return
  }

  localStorage.setItem(reportStorageKey.value, JSON.stringify(report.value))
}

const clearPersistedJobState = () => {
  localStorage.removeItem(jobStorageKey.value)
}

const stopPolling = () => {
  if (pollingTimer.value) {
    clearInterval(pollingTimer.value)
    pollingTimer.value = null
  }
}

const applyJobPayload = (payload) => {
  jobState.jobId = payload.job_id || ''
  jobState.status = payload.status || 'idle'
  jobState.progress = payload.progress ?? 0
  jobState.message = payload.message || ''
  jobState.error = payload.error || ''
  persistJobState()
}

const applyReportPayload = (payload) => {
  report.value = {
    summary: payload?.summary || {},
    target_record: payload?.target_record || null,
    analysis_results: payload?.analysis_results || []
  }
  persistReportState()
}

const restorePersistedReport = () => {
  const raw = localStorage.getItem(reportStorageKey.value)
  if (!raw) {
    return false
  }

  try {
    const savedReport = JSON.parse(raw)
    if (!savedReport?.summary?.has_result) {
      localStorage.removeItem(reportStorageKey.value)
      return false
    }
    applyReportPayload(savedReport)
    return true
  } catch (_error) {
    localStorage.removeItem(reportStorageKey.value)
    return false
  }
}

const loadOverviewContext = async () => {
  const params = {}
  if (route.query.hospital_id) {
    params.hospital_id = Number(route.query.hospital_id)
  }
  if (route.query.doctor_id) {
    params.doctor_id = Number(route.query.doctor_id)
  }

  const res = await request.get('/analysis/overview', {
    params,
    timeout: 10000,
    silentError: true
  })
  report.value = {
    summary: {
      ...(res.summary || {}),
      same_key_record_count: report.value.summary?.same_key_record_count || 0,
      indicator_count: report.value.summary?.indicator_count || 0,
      total_reference_index: report.value.summary?.total_reference_index ?? null,
      has_result: report.value.summary?.has_result || false
    },
    target_record: {
      record_id: route.query.record_id || report.value.target_record?.record_id || null,
      key_id: route.query.key_id || report.value.target_record?.key_id || null,
      created_at: route.query.created_at || report.value.target_record?.created_at || null
    },
    analysis_results: report.value.analysis_results || []
  }
}

const applyRouteFallbackContext = () => {
  report.value = {
    summary: {
      scope_hospital_name: report.value.summary?.scope_hospital_name || '-',
      scope_doctor_name: report.value.summary?.scope_doctor_name || '-',
      same_key_record_count: report.value.summary?.same_key_record_count || 0,
      indicator_count: report.value.summary?.indicator_count || 0,
      total_reference_index: report.value.summary?.total_reference_index ?? null,
      has_result: report.value.summary?.has_result || false
    },
    target_record: {
      record_id: route.query.record_id || report.value.target_record?.record_id || null,
      key_id: route.query.key_id || report.value.target_record?.key_id || null,
      created_at: route.query.created_at || report.value.target_record?.created_at || null
    },
    analysis_results: report.value.analysis_results || []
  }
}

const pollJobStatus = async () => {
  if (!jobState.jobId) {
    stopPolling()
    return
  }

  try {
    const res = await request.get(`/analysis/jobs/${jobState.jobId}`, {
      timeout: 15000,
      silentError: true
    })
    pollErrorCount.value = 0
    applyJobPayload(res)

    if (res.status === 'completed') {
      stopPolling()
      clearPersistedJobState()
      applyReportPayload(res.result)
      ElMessage.success('分析报告已生成')
    } else if (res.status === 'failed') {
      stopPolling()
      clearPersistedJobState()
      ElMessage.error(res.error || '分析任务执行失败')
    }
  } catch (_error) {
    pollErrorCount.value += 1
    jobState.message = pollErrorCount.value >= 3 ? '正在重试获取分析进度，请稍候' : (jobState.message || '正在获取分析进度')
    persistJobState()
  }
}

const startPolling = () => {
  stopPolling()
  pollErrorCount.value = 0
  pollingTimer.value = setInterval(() => {
    pollJobStatus()
  }, 1500)
}

const runAnalysis = async () => {
  loading.value = true
  try {
    const payload = {
      hospital_id: route.query.hospital_id ? Number(route.query.hospital_id) : undefined,
      doctor_id: route.query.doctor_id ? Number(route.query.doctor_id) : undefined,
      record_id: route.query.record_id ? Number(route.query.record_id) : undefined
    }
    const res = await request.post('/analysis/run/async', payload, { timeout: 30000 })
    applyJobPayload(res.job)
    jobState.status = 'pending'
    persistJobState()
    startPolling()
    await pollJobStatus()
  } finally {
    loading.value = false
  }
}

const formatPercent = (value) => {
  if (value === null || value === undefined || value === '') {
    return '-'
  }
  return `${Number(value).toFixed(2).replace(/\.00$/, '')}%`
}

const formatRatio = (value) => {
  if (value === null || value === undefined || value === '') {
    return '-'
  }
  return `${(Number(value) * 100).toFixed(0)}%`
}

const restorePersistedJob = async () => {
  const raw = localStorage.getItem(jobStorageKey.value)
  if (!raw) {
    return
  }

  try {
    const savedJob = JSON.parse(raw)
    if (!savedJob?.jobId) {
      clearPersistedJobState()
      return
    }

    jobState.jobId = savedJob.jobId
    jobState.status = savedJob.status || 'pending'
    jobState.progress = savedJob.progress ?? 0
    jobState.message = savedJob.message || ''
    jobState.error = savedJob.error || ''

    await pollJobStatus()
    if (['pending', 'running'].includes(jobState.status)) {
      startPolling()
    }
  } catch (_error) {
    clearPersistedJobState()
  }
}

onMounted(async () => {
  restorePersistedReport()
  try {
    await loadOverviewContext()
  } catch (_error) {
    applyRouteFallbackContext()
  } finally {
    await restorePersistedJob()
  }
})

onBeforeUnmount(() => {
  stopPolling()
})
</script>

<style scoped>
.analysis-report-page {
  display: flex;
  flex-direction: column;
  gap: 20px;
}

.page-header {
  display: flex;
  justify-content: space-between;
  align-items: flex-start;
  gap: 16px;
  background: linear-gradient(135deg, #eff6ff 0%, #ffffff 55%, #f0fdf4 100%);
  border: 1px solid #dbeafe;
  border-radius: 18px;
  padding: 24px;
}

.page-header h2 {
  margin: 0 0 8px;
  font-size: 28px;
  color: #1e3a8a;
}

.page-header p {
  margin: 0;
  color: #475569;
}

.header-actions {
  display: flex;
  gap: 12px;
  align-items: center;
  flex-wrap: wrap;
}

.summary-grid {
  display: grid;
  grid-template-columns: repeat(4, minmax(0, 1fr));
  gap: 16px;
}

.summary-card {
  border-radius: 16px;
  padding: 18px;
  color: #0f172a;
  min-height: 110px;
  display: flex;
  flex-direction: column;
  justify-content: space-between;
  box-shadow: 0 12px 24px rgba(15, 23, 42, 0.06);
}

.summary-card strong {
  font-size: 28px;
}

.summary-label {
  color: #475569;
  font-size: 14px;
}

.accent-blue { background: linear-gradient(180deg, #dbeafe 0%, #eff6ff 100%); }
.accent-green { background: linear-gradient(180deg, #dcfce7 0%, #f0fdf4 100%); }
.accent-gold { background: linear-gradient(180deg, #fef3c7 0%, #fffbeb 100%); }
.accent-red { background: linear-gradient(180deg, #fee2e2 0%, #fff1f2 100%); }

.panel {
  background: #ffffff;
  border: 1px solid #e2e8f0;
  border-radius: 18px;
  padding: 22px;
  box-shadow: 0 12px 24px rgba(15, 23, 42, 0.04);
}

.progress-panel {
  border-color: #bfdbfe;
  background: linear-gradient(180deg, #ffffff 0%, #f8fbff 100%);
}

.progress-badge {
  font-size: 28px;
  font-weight: 700;
  color: #2563eb;
}

.progress-meta {
  margin-top: 12px;
  display: flex;
  justify-content: space-between;
  color: #64748b;
  font-size: 13px;
}

.panel-header {
  margin-bottom: 18px;
}

.panel-header h3 {
  margin: 0 0 6px;
  color: #0f172a;
}

.panel-header p {
  margin: 0;
  color: #64748b;
  font-size: 14px;
}

.target-card {
  display: grid;
  grid-template-columns: repeat(4, minmax(0, 1fr));
  gap: 14px;
}

.target-item {
  border: 1px solid #dbeafe;
  background: linear-gradient(180deg, #ffffff 0%, #f8fbff 100%);
  border-radius: 14px;
  padding: 16px;
  display: grid;
  gap: 10px;
}

.target-item span {
  color: #64748b;
  font-size: 14px;
}

.target-item strong {
  color: #1d4ed8;
  font-size: 22px;
}

.result-grid {
  display: grid;
  grid-template-columns: repeat(2, minmax(0, 1fr));
  gap: 18px;
}

.result-card {
  border-radius: 16px;
  padding: 18px;
  background: linear-gradient(180deg, #ffffff 0%, #f8fafc 100%);
  border: 1px solid #dbeafe;
  display: grid;
  gap: 16px;
}

.result-header {
  display: flex;
  justify-content: space-between;
  gap: 16px;
}

.result-header h4 {
  margin: 0 0 6px;
  color: #0f172a;
}

.result-header p {
  margin: 0;
  color: #64748b;
  font-size: 13px;
}

.score-badge {
  min-width: 88px;
  height: 44px;
  padding: 0 14px;
  border-radius: 999px;
  background: linear-gradient(90deg, #2563eb 0%, #38bdf8 100%);
  color: #ffffff;
  display: flex;
  align-items: center;
  justify-content: center;
  font-weight: 700;
}

.result-meta {
  display: flex;
  flex-wrap: wrap;
  gap: 10px 16px;
  color: #475569;
  font-size: 14px;
}

.matched-fields {
  display: grid;
  gap: 10px;
}

.matched-title {
  color: #475569;
  font-size: 14px;
}

.matched-list {
  display: flex;
  flex-wrap: wrap;
  gap: 8px;
}

@media (max-width: 1200px) {
  .summary-grid,
  .target-card,
  .result-grid {
    grid-template-columns: 1fr;
  }
}

@media (max-width: 768px) {
  .page-header {
    flex-direction: column;
  }

  .header-actions {
    width: 100%;
    flex-direction: column;
    align-items: stretch;
  }

  .result-header {
    flex-direction: column;
  }

  .progress-meta {
    flex-direction: column;
    gap: 8px;
  }
}
</style>
