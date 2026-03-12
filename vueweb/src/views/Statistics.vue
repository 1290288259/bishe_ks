<template>
  <div class="statistics-page" v-loading="loading">
    <div class="page-header">
      <div>
        <h2>{{ t.pageTitle }}</h2>
        <p>{{ t.pageDesc }}</p>
        <div class="calc-info">
          {{ t.lastCalculated }}{{ summary.last_calculated_at || t.noResult }}
        </div>
      </div>
      <div class="header-actions">
        <el-select
          v-if="userRole === 'admin'"
          v-model="selectedHospitalId"
          clearable
          :placeholder="t.selectHospital"
          style="width: 260px"
          @change="fetchStatistics"
        >
          <el-option
            v-for="item in hospitalOptions"
            :key="item.hospital_id"
            :label="item.name"
            :value="item.hospital_id"
          />
        </el-select>
        <el-button :disabled="jobRunning" @click="fetchStatistics">{{ t.refresh }}</el-button>
        <el-button v-if="isSingleHospitalMode" type="primary" :loading="jobRunning" @click="recalculateStatistics">{{ t.recalculate }}</el-button>
      </div>
    </div>

    <div v-if="jobVisible" class="panel progress-panel">
      <div class="panel-header">
        <div>
          <h3>{{ t.progressTitle }}</h3>
          <p>{{ jobState.message || t.progressWaiting }}</p>
        </div>
        <div class="progress-badge">{{ jobState.progress }}%</div>
      </div>
      <el-progress :percentage="jobState.progress" :status="progressStatus" :stroke-width="18" />
      <div class="progress-meta">
        <span>{{ t.jobIdPrefix }}{{ jobState.jobId || '-' }}</span>
        <span>{{ jobStatusText }}</span>
      </div>
    </div>

    <div class="summary-grid">
      <div class="summary-card accent-blue">
        <span class="summary-label">{{ t.scope }}</span>
        <strong>{{ summary.scope_hospital_name || t.allHospitals }}</strong>
      </div>
      <div class="summary-card accent-green">
        <span class="summary-label">{{ t.recordCount }}</span>
        <strong>{{ summary.record_count || 0 }}</strong>
      </div>
      <div class="summary-card accent-gold">
        <span class="summary-label">{{ t.doctorCount }}</span>
        <strong>{{ summary.doctor_count || 0 }}</strong>
      </div>
      <div class="summary-card accent-red">
        <span class="summary-label">{{ t.hospitalCount }}</span>
        <strong>{{ summary.hospital_count || 0 }}</strong>
      </div>
    </div>

    <el-alert
      v-if="!summary.has_result"
      type="warning"
      show-icon
      :closable="false"
      :title="t.noCachedResult"
    />

    <template v-if="isSingleHospitalMode">
      <div class="panel">
        <div class="panel-header">
          <div>
            <h3>{{ t.metricPanelTitle }}</h3>
            <p>{{ t.metricPanelDesc }}</p>
          </div>
        </div>

        <div v-if="metricAverages.length" class="bar-chart">
          <div v-for="item in metricAverages" :key="item.field" class="bar-card">
            <div class="bar-card-header">
              <span>{{ item.label }}</span>
              <small>{{ t.samplePrefix }} {{ item.count }}</small>
            </div>
            <div class="bar-group">
              <div class="bar-track">
                <div class="bar-fill encrypted" :style="{ width: `${calcMetricWidth(item.homomorphic_average)}%` }"></div>
              </div>
              <span class="bar-value">{{ t.encryptedAvg }} {{ formatNumber(item.homomorphic_average) }}</span>
            </div>
            <div class="bar-group">
              <div class="bar-track">
                <div class="bar-fill plain" :style="{ width: `${calcMetricWidth(item.plaintext_average)}%` }"></div>
              </div>
              <span class="bar-value">{{ t.plainAvg }} {{ formatNumber(item.plaintext_average) }}</span>
            </div>
            <div class="difference-text">{{ t.diff }} {{ formatNumber(item.difference) }}</div>
          </div>
        </div>
        <el-empty v-else :description="t.metricEmpty" />
      </div>

      <div class="two-column">
        <div class="panel">
          <div class="panel-header panel-header-stack">
            <div>
              <h3>{{ t.trendPanelTitle }}</h3>
              <p>{{ t.trendPanelDesc }}</p>
            </div>
            <el-select v-model="selectedTrendField" style="width: 220px" @change="fetchStatistics">
              <el-option v-for="item in trendMetricOptions" :key="item.field" :label="item.label" :value="item.field" />
            </el-select>
          </div>

          <div v-if="ageTrend.length" class="trend-wrapper">
            <svg viewBox="0 0 700 260" class="trend-svg" preserveAspectRatio="none">
              <line x1="40" y1="220" x2="670" y2="220" class="axis-line" />
              <line x1="40" y1="20" x2="40" y2="220" class="axis-line" />
              <polyline :points="trendPolylinePoints" class="trend-line" />
              <template v-for="(item, index) in ageTrend" :key="item.bucket_label">
                <circle :cx="pointX(index)" :cy="pointY(item.metric_average)" r="5" class="trend-point" />
                <text :x="pointX(index)" y="244" text-anchor="middle" class="axis-text">{{ item.bucket_label }}</text>
                <text :x="pointX(index)" :y="pointY(item.metric_average) - 12" text-anchor="middle" class="value-text">{{ formatNumber(item.metric_average) }}</text>
              </template>
            </svg>
          </div>
          <el-empty v-else :description="t.trendEmpty" />
        </div>

        <div class="panel">
          <div class="panel-header">
            <div>
              <h3>{{ t.detailPanelTitle }}</h3>
              <p>{{ currentTrendLabel }}{{ t.detailPanelDescSuffix }}</p>
            </div>
          </div>

          <div v-if="ageTrend.length" class="trend-detail-list">
            <div v-for="item in ageTrend" :key="item.bucket_label" class="trend-detail-item trend-detail-item-3col">
              <strong>{{ item.bucket_label }}</strong>
              <span>{{ t.recordShort }} {{ item.count }}</span>
              <span>{{ currentTrendLabel }} {{ formatNumber(item.metric_average) }}</span>
            </div>
          </div>
          <el-empty v-else :description="t.detailEmpty" />
        </div>
      </div>
    </template>

    <template v-else>
      <div class="panel">
        <div class="panel-header">
          <div>
            <h3>{{ t.comparePanelTitle }}</h3>
            <p>{{ t.comparePanelDesc }}</p>
          </div>
        </div>

        <div v-if="comparison.length" class="comparison-grid">
          <div v-for="item in comparison" :key="item.hospital_id" class="comparison-card">
            <div>
              <h4>{{ item.hospital_name }}</h4>
              <p>{{ t.recordShort }} {{ item.record_count }} | {{ t.doctorShort }} {{ item.doctor_count }}</p>
            </div>
            <div class="comparison-metrics">
              <span>{{ t.avgAge }} {{ formatNumber(item.avg_age) }}</span>
              <span>{{ t.avgBmi }} {{ formatNumber(item.avg_bmi) }}</span>
              <span>{{ t.calculatedAt }} {{ item.calculated_at || '-' }}</span>
            </div>
            <el-button link type="primary" @click="viewHospitalDetail(item.hospital_id)">{{ t.viewHospital }}</el-button>
          </div>
        </div>
        <el-empty v-else :description="t.compareEmpty" />
      </div>
    </template>
  </div>
</template>

<script setup>
import { computed, onBeforeUnmount, onMounted, reactive, ref } from 'vue'
import { ElMessage } from 'element-plus'
import request from '../utils/request'
import { useUserStore } from '../store/user'

const t = {
  pageTitle: '\u6570\u636e\u7edf\u8ba1',
  pageDesc: '\u9875\u9762\u5c55\u793a\u7edf\u4e00\u8bfb\u53d6\u7ed3\u679c\u8868\uff0c\u8fdb\u5165\u5355\u4e2a\u533b\u9662\u8be6\u60c5\u540e\u624d\u53ef\u8ba1\u7b97\u8be5\u533b\u9662\u7684\u6700\u65b0\u7edf\u8ba1\u7ed3\u679c\u3002',
  lastCalculated: '\u6700\u8fd1\u8ba1\u7b97\u65f6\u95f4\uff1a',
  noResult: '\u6682\u65e0\u7ed3\u679c',
  selectHospital: '\u67e5\u770b\u5168\u90e8\u533b\u9662\u6216\u9009\u62e9\u5355\u4e2a\u533b\u9662',
  refresh: '\u5237\u65b0\u7ed3\u679c',
  recalculate: '\u8ba1\u7b97\u6700\u65b0',
  progressTitle: '\u7edf\u8ba1\u4efb\u52a1\u8fdb\u5ea6',
  progressWaiting: '\u6b63\u5728\u7b49\u5f85\u8fdb\u5ea6\u66f4\u65b0',
  jobIdPrefix: '\u4efb\u52a1ID\uff1a',
  scope: '\u7edf\u8ba1\u8303\u56f4',
  allHospitals: '\u5168\u90e8\u533b\u9662',
  recordCount: '\u6570\u636e\u8bb0\u5f55',
  doctorCount: '\u533b\u751f\u6570\u91cf',
  hospitalCount: '\u533b\u9662\u6570\u91cf',
  noCachedResult: '\u5f53\u524d\u7ed3\u679c\u8868\u6682\u65e0\u6570\u636e\uff0c\u8bf7\u70b9\u51fb\u201c\u8ba1\u7b97\u6700\u65b0\u201d\u540e\u518d\u67e5\u770b\u3002',
  metricPanelTitle: '\u6307\u6807\u5e73\u5747\u503c\u7ed3\u679c\u8868',
  metricPanelDesc: '\u6b64\u5904\u53ea\u5c55\u793a\u7ed3\u679c\u8868\u4e2d\u7684\u6700\u65b0\u6570\u636e\u3002',
  samplePrefix: '\u6837\u672c',
  encryptedAvg: '\u5bc6\u6587\u5747\u503c',
  plainAvg: '\u660e\u6587\u5747\u503c',
  diff: '\u8bef\u5dee',
  metricEmpty: '\u6307\u6807\u5e73\u5747\u503c\u7ed3\u679c\u8868\u6682\u65e0\u6570\u636e',
  trendPanelTitle: '\u5e74\u9f84\u8d8b\u52bf\u7ed3\u679c\u8868',
  trendPanelDesc: '\u53ef\u5207\u6362\u6307\u6807\uff0c\u67e5\u770b\u8be5\u6307\u6807\u5728\u5404\u5e74\u9f84\u6bb5\u7684\u5e73\u5747\u503c\u8d8b\u52bf\u3002',
  trendEmpty: '\u5e74\u9f84\u8d8b\u52bf\u7ed3\u679c\u8868\u6682\u65e0\u6570\u636e',
  detailPanelTitle: '\u5e74\u9f84\u6bb5\u8be6\u60c5',
  detailPanelDescSuffix: '\u5728\u5404\u5e74\u9f84\u6bb5\u7684\u5e73\u5747\u503c\u3002',
  recordShort: '\u8bb0\u5f55\u6570',
  detailEmpty: '\u6682\u65e0\u5e74\u9f84\u6bb5\u660e\u7ec6',
  comparePanelTitle: '\u533b\u9662\u5bf9\u6bd4\u7ed3\u679c\u8868',
  comparePanelDesc: '\u7ba1\u7406\u5458\u603b\u89c8\u4ec5\u5c55\u793a\u5df2\u7f13\u5b58\u7684\u533b\u9662\u5bf9\u6bd4\u7ed3\u679c\u3002',
  doctorShort: '\u533b\u751f',
  avgAge: '\u5e73\u5747\u5e74\u9f84',
  avgBmi: '\u5e73\u5747 BMI',
  calculatedAt: '\u8ba1\u7b97\u65f6\u95f4',
  viewHospital: '\u67e5\u770b\u8be5\u9662\u8be6\u60c5',
  compareEmpty: '\u533b\u9662\u5bf9\u6bd4\u7ed3\u679c\u8868\u6682\u65e0\u6570\u636e',
  recalcQueued: '\u7edf\u8ba1\u4efb\u52a1\u5df2\u63d0\u4ea4\u5230\u540e\u53f0\u961f\u5217',
  recalcSuccess: '\u7edf\u8ba1\u7ed3\u679c\u5df2\u66f4\u65b0\u5230\u7ed3\u679c\u8868',
  recalcFailed: '\u7edf\u8ba1\u4efb\u52a1\u6267\u884c\u5931\u8d25',
  jobPending: '\u7b49\u5f85\u4e2d',
  jobRunning: '\u6267\u884c\u4e2d',
  jobCompleted: '\u5df2\u5b8c\u6210',
  jobFailed: '\u5931\u8d25'
}

const userStore = useUserStore()
const userRole = computed(() => userStore.userRole)
const jobStorageKey = computed(() => `statistics_job_${userStore.user?.id || 'anonymous'}`)

const loading = ref(false)
const selectedHospitalId = ref('')
const selectedTrendField = ref('BMI')
const pollingTimer = ref(null)
const statistics = ref({
  summary: {},
  hospital_options: [],
  trend_metric_options: [],
  selected_trend_field: 'BMI',
  selected_trend_label: 'BMI',
  comparison: [],
  metric_averages: [],
  age_trend: []
})
const jobState = reactive({
  jobId: '',
  status: 'idle',
  progress: 0,
  message: '',
  error: ''
})

const summary = computed(() => statistics.value.summary || {})
const hospitalOptions = computed(() => statistics.value.hospital_options || [])
const trendMetricOptions = computed(() => statistics.value.trend_metric_options || [])
const comparison = computed(() => statistics.value.comparison || [])
const metricAverages = computed(() => statistics.value.metric_averages || [])
const ageTrend = computed(() => statistics.value.age_trend || [])
const currentTrendLabel = computed(() => statistics.value.selected_trend_label || 'BMI')
const isSingleHospitalMode = computed(() => Boolean(summary.value.scope_hospital_id))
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
    pending: t.jobPending,
    running: t.jobRunning,
    completed: t.jobCompleted,
    failed: t.jobFailed,
    idle: '-'
  }
  return map[jobState.status] || jobState.status
})

const maxMetricValue = computed(() => {
  const values = metricAverages.value.flatMap(item => [item.homomorphic_average || 0, item.plaintext_average || 0])
  return Math.max(...values, 1)
})
const maxTrendValue = computed(() => {
  const values = ageTrend.value.map(item => Number(item.metric_average || 0))
  return Math.max(...values, 1)
})
const minTrendValue = computed(() => {
  const values = ageTrend.value.map(item => Number(item.metric_average)).filter(item => !Number.isNaN(item))
  return values.length ? Math.min(...values) : 0
})

const resetJobState = () => {
  jobState.jobId = ''
  jobState.status = 'idle'
  jobState.progress = 0
  jobState.message = ''
  jobState.error = ''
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

const fetchStatistics = async () => {
  loading.value = true
  try {
    const params = { trend_field: selectedTrendField.value }
    if (selectedHospitalId.value) {
      params.hospital_id = selectedHospitalId.value
    }
    const res = await request.get('/statistics/overview', { params })
    statistics.value = res
    selectedTrendField.value = res.selected_trend_field || selectedTrendField.value
  } finally {
    loading.value = false
  }
}

const pollJobStatus = async () => {
  if (!jobState.jobId) {
    stopPolling()
    return
  }

  try {
    const res = await request.get(`/statistics/jobs/${jobState.jobId}`, { timeout: 10000 })
    applyJobPayload(res)

    if (res.status === 'completed') {
      stopPolling()
      clearPersistedJobState()
      ElMessage.success(t.recalcSuccess)
      await fetchStatistics()
    } else if (res.status === 'failed') {
      stopPolling()
      clearPersistedJobState()
      ElMessage.error(res.error || t.recalcFailed)
    }
  } catch (error) {
    console.error('Poll statistics job error:', error)
    stopPolling()
  }
}

const startPolling = () => {
  stopPolling()
  pollingTimer.value = setInterval(() => {
    pollJobStatus()
  }, 1500)
}

const recalculateStatistics = async () => {
  try {
    const payload = {}
    if (selectedHospitalId.value) {
      payload.hospital_id = selectedHospitalId.value
    }
    const res = await request.post('/statistics/recalculate/async', payload, { timeout: 30000 })
    applyJobPayload(res.job)
    jobState.status = 'pending'
    persistJobState()
    ElMessage.success(t.recalcQueued)
    startPolling()
    await pollJobStatus()
  } catch (error) {
    console.error('Recalculate statistics error:', error)
  }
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
    jobState.message = savedJob.message || t.progressWaiting
    jobState.error = savedJob.error || ''

    await pollJobStatus()
    if (['pending', 'running'].includes(jobState.status)) {
      startPolling()
    }
  } catch (error) {
    console.error('Restore statistics job error:', error)
    clearPersistedJobState()
    resetJobState()
  }
}

const viewHospitalDetail = (hospitalId) => {
  selectedHospitalId.value = hospitalId
  clearPersistedJobState()
  resetJobState()
  fetchStatistics()
}

const calcMetricWidth = (value) => {
  if (value === null || value === undefined) {
    return 0
  }
  return Math.max((Number(value) / maxMetricValue.value) * 100, 4)
}

const formatNumber = (value) => {
  if (value === null || value === undefined || value === '') {
    return '-'
  }
  const numericValue = Number(value)
  if (Number.isNaN(numericValue)) {
    return value
  }
  return numericValue.toFixed(4).replace(/\.0+$/, '').replace(/(\.\d*?)0+$/, '$1')
}

const pointX = (index) => {
  if (!ageTrend.value.length) {
    return 40
  }
  const step = ageTrend.value.length === 1 ? 0 : 630 / (ageTrend.value.length - 1)
  return 40 + step * index
}

const pointY = (value) => {
  const numericValue = Number(value || 0)
  const maxValue = maxTrendValue.value
  const minValue = minTrendValue.value
  const range = Math.max(maxValue - minValue, 1)
  return 220 - ((numericValue - minValue) / range) * 170
}

const trendPolylinePoints = computed(() => {
  return ageTrend.value.map((item, index) => `${pointX(index)},${pointY(item.metric_average)}`).join(' ')
})

onMounted(() => {
  fetchStatistics()
  restorePersistedJob()
})

onBeforeUnmount(() => {
  stopPolling()
})
</script>

<style scoped>
.statistics-page {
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
.calc-info {
  margin-top: 10px;
  color: #1d4ed8;
  font-size: 13px;
}
.header-actions {
  display: flex;
  gap: 12px;
  align-items: center;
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
.panel-header {
  display: flex;
  justify-content: space-between;
  align-items: center;
  margin-bottom: 18px;
}
.panel-header-stack {
  align-items: flex-start;
  gap: 12px;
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
.bar-chart {
  display: grid;
  grid-template-columns: repeat(2, minmax(0, 1fr));
  gap: 18px;
}
.bar-card {
  border: 1px solid #e2e8f0;
  border-radius: 14px;
  padding: 16px;
  background: #f8fafc;
}
.bar-card-header {
  display: flex;
  justify-content: space-between;
  margin-bottom: 14px;
  color: #0f172a;
}
.bar-group {
  display: grid;
  grid-template-columns: 1fr auto;
  gap: 12px;
  align-items: center;
  margin-bottom: 12px;
}
.bar-track {
  width: 100%;
  height: 12px;
  background: #e2e8f0;
  border-radius: 999px;
  overflow: hidden;
}
.bar-fill {
  height: 100%;
  border-radius: 999px;
}
.bar-fill.encrypted { background: linear-gradient(90deg, #2563eb 0%, #38bdf8 100%); }
.bar-fill.plain { background: linear-gradient(90deg, #16a34a 0%, #4ade80 100%); }
.bar-value, .difference-text {
  color: #475569;
  font-size: 13px;
}
.two-column {
  display: grid;
  grid-template-columns: 1.4fr 1fr;
  gap: 20px;
}
.trend-wrapper {
  width: 100%;
  height: 280px;
}
.trend-svg {
  width: 100%;
  height: 100%;
}
.axis-line {
  stroke: #cbd5e1;
  stroke-width: 1.5;
}
.trend-line {
  fill: none;
  stroke: #ea580c;
  stroke-width: 3;
}
.trend-point { fill: #ea580c; }
.axis-text {
  fill: #64748b;
  font-size: 12px;
}
.value-text {
  fill: #9a3412;
  font-size: 12px;
}
.trend-detail-list {
  display: grid;
  gap: 12px;
}
.trend-detail-item {
  display: grid;
  gap: 8px;
  align-items: center;
  padding: 14px;
  border-radius: 12px;
  background: #f8fafc;
  border: 1px solid #e2e8f0;
  color: #334155;
}
.trend-detail-item-3col {
  grid-template-columns: 1fr 1fr 1fr;
}
.comparison-grid {
  display: grid;
  grid-template-columns: repeat(3, minmax(0, 1fr));
  gap: 16px;
}
.comparison-card {
  border-radius: 16px;
  padding: 18px;
  background: linear-gradient(180deg, #ffffff 0%, #f8fafc 100%);
  border: 1px solid #dbeafe;
  display: flex;
  flex-direction: column;
  gap: 16px;
}
.comparison-card h4 {
  margin: 0 0 8px;
  color: #1d4ed8;
}
.comparison-card p, .comparison-metrics {
  margin: 0;
  color: #475569;
}
.comparison-metrics {
  display: flex;
  flex-direction: column;
  gap: 6px;
}
@media (max-width: 1200px) {
  .summary-grid,
  .bar-chart,
  .comparison-grid,
  .two-column {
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
  .panel-header-stack {
    flex-direction: column;
    align-items: stretch;
  }
  .progress-meta {
    flex-direction: column;
    gap: 8px;
  }
  .trend-detail-item-3col {
    grid-template-columns: 1fr;
  }
}
</style>
