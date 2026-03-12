<template>
  <div class="analysis-page" v-loading="loading">
    <div class="page-header">
      <div>
        <h2>数据分析</h2>
        <p>先选择医院和医生，查看真实上传的数据记录列表，再点击“数据详情”进入分析报告页面。</p>
      </div>
      <div class="header-actions">
        <el-button @click="fetchOverview">刷新列表</el-button>
      </div>
    </div>

    <div class="summary-grid">
      <div class="summary-card accent-blue">
        <span class="summary-label">当前医院</span>
        <el-select
          v-if="userRole === 'admin'"
          v-model="selectedHospitalId"
          clearable
          placeholder="请选择医院"
          class="summary-select"
          @change="handleHospitalChange"
        >
          <el-option
            v-for="item in hospitalOptions"
            :key="item.hospital_id"
            :label="item.name"
            :value="item.hospital_id"
          />
        </el-select>
        <strong v-else>{{ summary.scope_hospital_name || '-' }}</strong>
      </div>

      <div class="summary-card accent-green">
        <span class="summary-label">当前医生</span>
        <el-select
          v-if="userRole === 'admin'"
          v-model="selectedDoctorId"
          clearable
          :disabled="doctorDisabled"
          :placeholder="doctorPlaceholder"
          class="summary-select"
          @change="handleDoctorChange"
        >
          <el-option
            v-for="item in doctorOptions"
            :key="item.doctor_id"
            :label="item.name"
            :value="item.doctor_id"
          />
        </el-select>
        <strong v-else>{{ summary.scope_doctor_name || '-' }}</strong>
      </div>

      <div class="summary-card accent-gold">
        <span class="summary-label">待分析记录数</span>
        <strong>{{ pendingCount }}</strong>
      </div>

      <div class="summary-card accent-red">
        <span class="summary-label">已分析记录数</span>
        <strong>{{ analyzedCount }}</strong>
      </div>
    </div>

    <el-alert
      v-if="tipText"
      type="info"
      show-icon
      :closable="false"
      :title="tipText"
    />

    <div class="panel">
      <div class="panel-header">
        <div>
          <h3>数据记录列表</h3>
          <p>这里仅展示真实上传记录的元信息，点击“数据详情”后进入报告页执行分析。</p>
        </div>
      </div>

      <el-table :data="recordOptions" border stripe empty-text="暂无可分析的数据记录">
        <el-table-column prop="record_id" label="记录ID" min-width="180" />
        <el-table-column prop="key_id" label="密钥ID" min-width="120" />
        <el-table-column prop="created_at" label="上传时间" min-width="200" />
        <el-table-column label="分析状态" min-width="140">
          <template #default="{ row }">
            <el-tag :type="row.analyzed ? 'success' : 'info'" effect="light">
              {{ row.analyzed ? '已分析' : '未分析' }}
            </el-tag>
          </template>
        </el-table-column>
        <el-table-column label="操作" width="140" fixed="right">
          <template #default="{ row }">
            <el-button type="primary" link @click="goToReport(row)">
              {{ row.analyzed ? '查看报告' : '数据详情' }}
            </el-button>
          </template>
        </el-table-column>
      </el-table>
    </div>
  </div>
</template>

<script setup>
import { computed, onBeforeUnmount, onMounted, ref } from 'vue'
import { useRouter } from 'vue-router'
import axios from 'axios'
import request from '../utils/request'
import { useUserStore } from '../store/user'

const router = useRouter()
const userStore = useUserStore()
const userRole = computed(() => userStore.userRole)

const loading = ref(false)
const selectedHospitalId = ref('')
const selectedDoctorId = ref('')
let isPageActive = true
let currentOverviewController = null

const analysis = ref({
  hospital_options: [],
  doctor_options: [],
  record_options: [],
  selected_hospital_id: null,
  selected_doctor_id: null,
  summary: {}
})

const hospitalOptions = computed(() => analysis.value.hospital_options || [])
const doctorOptions = computed(() => analysis.value.doctor_options || [])

const isRecordAnalyzed = (recordId) => {
  try {
    const raw = localStorage.getItem(`analysis_report_${recordId}`)
    if (!raw) {
      return false
    }
    const savedReport = JSON.parse(raw)
    return Boolean(savedReport?.summary?.has_result)
  } catch (_error) {
    localStorage.removeItem(`analysis_report_${recordId}`)
    return false
  }
}

const recordOptions = computed(() => {
  return (analysis.value.record_options || []).map(item => ({
    ...item,
    analyzed: isRecordAnalyzed(item.record_id)
  }))
})

const summary = computed(() => analysis.value.summary || {})
const analyzedCount = computed(() => recordOptions.value.filter(item => item.analyzed).length)
const pendingCount = computed(() => recordOptions.value.filter(item => !item.analyzed).length)

const doctorDisabled = computed(() => userRole.value !== 'doctor' && !selectedHospitalId.value)
const doctorPlaceholder = computed(() => (
  selectedHospitalId.value || userRole.value === 'doctor'
    ? '请选择医生'
    : '请先选择医院'
))

const tipText = computed(() => {
  if (userRole.value === 'admin' && !selectedHospitalId.value) {
    return '请先选择医院。'
  }
  if (!selectedDoctorId.value) {
    return '请选择医生后查看可分析的数据记录。'
  }
  if (!recordOptions.value.length) {
    return '当前医生暂无真实上传的数据记录。'
  }
  return ''
})

const applyOverviewData = (res) => {
  analysis.value = {
    hospital_options: res.hospital_options || [],
    doctor_options: res.doctor_options || [],
    record_options: res.record_options || [],
    selected_hospital_id: res.selected_hospital_id || null,
    selected_doctor_id: res.selected_doctor_id || null,
    summary: res.summary || {}
  }
  selectedHospitalId.value = res.selected_hospital_id || ''
  selectedDoctorId.value = res.selected_doctor_id || ''
}

const fetchOverview = async () => {
  if (currentOverviewController) {
    currentOverviewController.abort()
  }

  currentOverviewController = new AbortController()
  loading.value = true

  try {
    const params = {}
    if (selectedHospitalId.value) {
      params.hospital_id = selectedHospitalId.value
    }
    if (selectedDoctorId.value) {
      params.doctor_id = selectedDoctorId.value
    }

    const res = await request.get('/analysis/overview', {
      params,
      timeout: 10000,
      silentError: true,
      signal: currentOverviewController.signal
    })

    if (!isPageActive) {
      return
    }

    applyOverviewData(res)
  } catch (error) {
    if (axios.isCancel(error) || error.code === 'ERR_CANCELED' || !isPageActive) {
      return
    }
  } finally {
    if (isPageActive) {
      loading.value = false
    }
    currentOverviewController = null
  }
}

const handleHospitalChange = async () => {
  selectedDoctorId.value = ''
  await fetchOverview()
}

const handleDoctorChange = async () => {
  await fetchOverview()
}

const goToReport = (row) => {
  router.push({
    name: 'AnalysisReport',
    query: {
      hospital_id: selectedHospitalId.value || '',
      doctor_id: selectedDoctorId.value || '',
      record_id: row.record_id,
      key_id: row.key_id || '',
      created_at: row.created_at || ''
    }
  })
}

onMounted(() => {
  fetchOverview()
})

onBeforeUnmount(() => {
  isPageActive = false
  if (currentOverviewController) {
    currentOverviewController.abort()
    currentOverviewController = null
  }
})
</script>

<style scoped>
.analysis-page {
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
  gap: 14px;
  box-shadow: 0 12px 24px rgba(15, 23, 42, 0.06);
}

.summary-card strong {
  font-size: 28px;
}

.summary-label {
  color: #475569;
  font-size: 14px;
}

.summary-select {
  width: 100%;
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

@media (max-width: 1200px) {
  .summary-grid {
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
}
</style>
