<template>
  <div class="test-page" v-loading="loading">
    <div class="page-header">
      <div>
        <h2>系统测试</h2>
        <p>现场生成密钥并执行加解密、密文求和、密文求平均、隐私求交四类真实测试。</p>
        <div class="header-meta">
          <span>最近执行时间：{{ testResult.generated_at || '尚未执行' }}</span>
          <span v-if="testResult.public_key?.bit_length">密钥长度：{{ testResult.public_key.bit_length }} bit</span>
        </div>
      </div>
      <div class="header-actions">
        <el-button @click="fetchCaseInfo">刷新说明</el-button>
        <el-button type="primary" :loading="running" @click="runTest">执行真实测试</el-button>
      </div>
    </div>

    <div class="panel">
      <div class="panel-header">
        <div>
          <h3>{{ caseInfo.title || '测试说明' }}</h3>
          <p>{{ caseInfo.description || '系统会返回真实密文、运算密文和解密后的校验结果。' }}</p>
        </div>
      </div>
      <div class="tag-list">
        <el-tag v-for="item in caseInfo.test_items || []" :key="item" size="large" effect="plain">{{ item }}</el-tag>
      </div>
    </div>

    <div class="summary-grid">
      <div class="summary-card accent-blue">
        <span class="summary-label">测试总数</span>
        <strong>{{ summary.total_cases || 0 }}</strong>
      </div>
      <div class="summary-card accent-green">
        <span class="summary-label">通过数量</span>
        <strong>{{ summary.passed_cases || 0 }}</strong>
      </div>
      <div class="summary-card accent-red">
        <span class="summary-label">失败数量</span>
        <strong>{{ summary.failed_cases || 0 }}</strong>
      </div>
      <div class="summary-card accent-gold">
        <span class="summary-label">总体结论</span>
        <strong>{{ summaryText }}</strong>
      </div>
    </div>

    <el-empty v-if="!cases.length" description="点击“执行真实测试”后查看详细结果。" />

    <div v-for="item in cases" :key="item.key" class="panel case-panel">
      <div class="panel-header">
        <div>
          <h3>{{ item.name }}</h3>
          <p>{{ item.description }}</p>
        </div>
        <el-tag :type="item.result?.passed ? 'success' : 'danger'" effect="dark">
          {{ item.result?.passed ? '测试通过' : '测试失败' }}
        </el-tag>
      </div>

      <div class="case-meta">
        <span>测试预期：{{ item.expected }}</span>
      </div>

      <template v-if="item.key === 'encrypt_decrypt'">
        <el-table :data="item.case_data.encrypted_samples" border stripe>
          <el-table-column prop="index" label="样本" width="80" />
          <el-table-column prop="plaintext" label="明文" min-width="120" />
          <el-table-column label="密文摘要" min-width="260">
            <template #default="{ row }">
              <code class="cipher-preview">{{ row.ciphertext.preview }}</code>
            </template>
          </el-table-column>
          <el-table-column prop="decrypted" label="解密值" min-width="120" />
          <el-table-column label="结果" width="100">
            <template #default="{ row }">
              <el-tag :type="row.passed ? 'success' : 'danger'">{{ row.passed ? '一致' : '异常' }}</el-tag>
            </template>
          </el-table-column>
        </el-table>
        <div class="cipher-list">
          <div v-for="row in item.case_data.encrypted_samples" :key="row.index" class="cipher-card">
            <strong>样本 {{ row.index }} 完整密文</strong>
            <pre>{{ row.ciphertext.payload }}</pre>
          </div>
        </div>
      </template>

      <template v-else-if="item.key === 'homomorphic_sum'">
        <div class="plain-row">
          <span>明文输入：{{ formatArray(item.case_data.plaintext_values) }}</span>
          <span>解密求和：{{ item.result.decrypted_sum }}</span>
          <span>期望求和：{{ item.result.expected_plaintext_sum }}</span>
        </div>
        <div class="cipher-list">
          <div v-for="(cipher, index) in item.case_data.input_ciphertexts" :key="index" class="cipher-card">
            <strong>输入密文 {{ index + 1 }}</strong>
            <pre>{{ cipher.payload }}</pre>
          </div>
          <div class="cipher-card result-card">
            <strong>求和结果密文</strong>
            <pre>{{ item.case_data.sum_ciphertext.payload }}</pre>
          </div>
        </div>
      </template>

      <template v-else-if="item.key === 'homomorphic_average'">
        <div class="plain-row">
          <span>明文输入：{{ formatArray(item.case_data.plaintext_values) }}</span>
          <span>样本数量：{{ item.case_data.sample_count }}</span>
          <span>解密平均值：{{ item.result.decrypted_average }}</span>
          <span>期望平均值：{{ item.result.expected_plaintext_average }}</span>
        </div>
        <div class="cipher-list">
          <div v-for="(cipher, index) in item.case_data.input_ciphertexts" :key="index" class="cipher-card">
            <strong>输入密文 {{ index + 1 }}</strong>
            <pre>{{ cipher.payload }}</pre>
          </div>
          <div class="cipher-card result-card">
            <strong>平均值结果密文</strong>
            <pre>{{ item.case_data.average_ciphertext.payload }}</pre>
          </div>
        </div>
      </template>

      <template v-else-if="item.key === 'privacy_intersection'">
        <div class="plain-row">
          <span>目标明文：{{ item.case_data.target_plaintext }}</span>
          <span>数据集：{{ formatArray(item.case_data.dataset_plaintexts) }}</span>
          <span>命中位置：{{ formatArray(item.result.matched_indexes) }}</span>
        </div>
        <el-table :data="item.case_data.comparison_rows" border stripe>
          <el-table-column prop="index" label="序号" width="80" />
          <el-table-column prop="dataset_plaintext" label="数据集明文" min-width="120" />
          <el-table-column prop="random_factor" label="随机扰动因子" min-width="140" />
          <el-table-column label="目标密文摘要" min-width="220">
            <template #default="{ row }">
              <code class="cipher-preview">{{ row.target_ciphertext.preview }}</code>
            </template>
          </el-table-column>
          <el-table-column label="数据密文摘要" min-width="220">
            <template #default="{ row }">
              <code class="cipher-preview">{{ row.dataset_ciphertext.preview }}</code>
            </template>
          </el-table-column>
          <el-table-column prop="decrypted_randomized_result" label="扰动后解密值" min-width="140" />
          <el-table-column label="是否命中" width="100">
            <template #default="{ row }">
              <el-tag :type="row.matched ? 'success' : 'info'">{{ row.matched ? '是' : '否' }}</el-tag>
            </template>
          </el-table-column>
        </el-table>
        <div class="cipher-list">
          <div v-for="row in item.case_data.comparison_rows" :key="row.index" class="cipher-card">
            <strong>序号 {{ row.index }} 求交结果密文</strong>
            <pre>{{ row.intersection_ciphertext.payload }}</pre>
          </div>
        </div>
      </template>
    </div>
  </div>
</template>

<script setup>
import { computed, onMounted, ref } from 'vue'
import { ElMessage } from 'element-plus'
import request from '../utils/request'

const loading = ref(false)
const running = ref(false)
const caseInfo = ref({
  title: '',
  description: '',
  test_items: []
})
const testResult = ref({
  generated_at: '',
  public_key: null,
  summary: {},
  cases: []
})

const summary = computed(() => testResult.value.summary || {})
const cases = computed(() => testResult.value.cases || [])
const summaryText = computed(() => {
  if (!summary.value.total_cases) {
    return '未执行'
  }
  return summary.value.all_passed ? '全部通过' : '存在失败'
})

const fetchCaseInfo = async () => {
  const res = await request.get('/test/cases')
  caseInfo.value = res
}

const runTest = async () => {
  running.value = true
  loading.value = true
  try {
    const res = await request.post('/test/run')
    testResult.value = res
    ElMessage.success(res.summary?.all_passed ? '系统测试已完成，全部通过。' : '系统测试已完成，但存在失败项。')
  } finally {
    running.value = false
    loading.value = false
  }
}

const formatArray = (value) => {
  if (!Array.isArray(value)) {
    return value || '-'
  }
  return value.length ? value.join('、') : '无'
}

onMounted(async () => {
  loading.value = true
  try {
    await fetchCaseInfo()
  } finally {
    loading.value = false
  }
})
</script>

<style scoped>
.test-page {
  display: flex;
  flex-direction: column;
  gap: 20px;
}

.page-header {
  display: flex;
  justify-content: space-between;
  align-items: flex-start;
  gap: 16px;
  background: linear-gradient(135deg, #eff6ff 0%, #ffffff 55%, #fff7ed 100%);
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

.header-meta {
  margin-top: 10px;
  display: flex;
  gap: 16px;
  flex-wrap: wrap;
  color: #1d4ed8;
  font-size: 13px;
}

.header-actions {
  display: flex;
  gap: 12px;
}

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
  gap: 16px;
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

.tag-list {
  display: flex;
  gap: 10px;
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
.accent-red { background: linear-gradient(180deg, #fee2e2 0%, #fff1f2 100%); }
.accent-gold { background: linear-gradient(180deg, #fef3c7 0%, #fffbeb 100%); }

.case-panel {
  display: flex;
  flex-direction: column;
  gap: 16px;
}

.case-meta {
  font-size: 14px;
  color: #334155;
}

.plain-row {
  display: flex;
  gap: 16px;
  flex-wrap: wrap;
  color: #334155;
  font-size: 14px;
}

.cipher-preview {
  white-space: normal;
  word-break: break-all;
  color: #1d4ed8;
}

.cipher-list {
  display: grid;
  grid-template-columns: repeat(2, minmax(0, 1fr));
  gap: 16px;
}

.cipher-card {
  border: 1px solid #dbeafe;
  border-radius: 14px;
  background: #f8fbff;
  padding: 14px;
}

.cipher-card strong {
  display: block;
  margin-bottom: 10px;
  color: #1e3a8a;
}

.cipher-card pre {
  margin: 0;
  white-space: pre-wrap;
  word-break: break-all;
  font-size: 12px;
  line-height: 1.6;
  color: #334155;
}

.result-card {
  background: #eefcf3;
  border-color: #bbf7d0;
}

@media (max-width: 1200px) {
  .summary-grid,
  .cipher-list {
    grid-template-columns: 1fr;
  }
}

@media (max-width: 768px) {
  .page-header,
  .panel-header {
    flex-direction: column;
  }

  .header-actions {
    width: 100%;
    flex-direction: column;
  }
}
</style>
