<template>
  <div class="data-management">
    <div class="header-actions">
      <div>
        <h2>医疗数据管理</h2>
        <p class="page-subtitle">Medical Data Management</p>
      </div>
      <div class="filters">
        <el-select
          v-if="userRole === 'admin'"
          v-model="filters.hospital_id"
          placeholder="筛选医院 (Hospital)"
          clearable
          style="width: 220px; margin-right: 10px;"
          @change="fetchData"
        >
          <el-option
            v-for="item in hospitals"
            :key="item.hospital_id"
            :label="item.name"
            :value="item.hospital_id"
          />
        </el-select>
        <el-button type="primary" @click="openDialog('add')">
          <el-icon><Plus /></el-icon>
          新增数据
        </el-button>
        <el-button @click="fetchData">
          <el-icon><Refresh /></el-icon>
          刷新
        </el-button>
      </div>
    </div>

    <el-table
      :data="tableData"
      v-loading="loading"
      border
      stripe
      style="width: 100%; margin-top: 20px;"
    >
      <el-table-column prop="id" label="ID" width="110" />

      <el-table-column
        v-if="userRole === 'admin'"
        prop="hospital_name"
        label="所属医院 (Hospital)"
        min-width="160"
      />

      <el-table-column prop="doctor_name" label="上传医生 (Doctor)" min-width="150" />
      <el-table-column prop="key_id" label="密钥ID (Key ID)" width="130" />

      <el-table-column
        v-for="field in tableFieldDefinitions"
        :key="field.key"
        :label="field.label"
        min-width="170"
        show-overflow-tooltip
      >
        <template #default="scope">
          <span class="encrypted-text">
            {{ scope.row[field.key] ? '已加密 / Encrypted' : '-' }}
          </span>
        </template>
      </el-table-column>

      <el-table-column prop="created_at" label="创建时间 (Created At)" width="180" />

      <el-table-column label="操作 (Actions)" width="260" fixed="right">
        <template #default="scope">
          <el-button size="small" type="success" @click="handleDecrypt(scope.row)">
            解密查看
          </el-button>
          <el-button size="small" type="primary" @click="openDialog('edit', scope.row)">
            编辑
          </el-button>
          <el-button size="small" type="danger" @click="handleDelete(scope.row)">
            删除
          </el-button>
        </template>
      </el-table-column>
    </el-table>

    <div class="pagination-container">
      <el-pagination
        v-model:current-page="pagination.page"
        v-model:page-size="pagination.per_page"
        :total="pagination.total"
        layout="total, prev, pager, next"
        @current-change="fetchData"
      />
    </div>

    <el-dialog
      v-model="dialogVisible"
      :title="dialogType === 'add' ? '新增数据 / Add Data' : '编辑数据 / Edit Data'"
      width="980px"
    >
      <el-form :model="form" label-width="210px">
        <el-form-item
          v-if="userRole === 'admin' && dialogType === 'add'"
          label="所属医院 (Hospital)"
        >
          <el-select v-model="form.hospital_id" placeholder="请选择医院 (Please select hospital)">
            <el-option
              v-for="item in hospitals"
              :key="item.hospital_id"
              :label="item.name"
              :value="item.hospital_id"
            />
          </el-select>
        </el-form-item>

        <el-row :gutter="20">
          <el-col v-for="field in allFieldDefinitions" :key="field.key" :span="12">
            <el-form-item :label="field.label">
              <el-input
                v-model="form[field.key]"
                type="number"
                :step="field.step"
                :placeholder="field.placeholder"
              />
            </el-form-item>
          </el-col>
        </el-row>

        <div class="form-tip">
          注意：所有字段都会在后端自动加密后写入数据库，数据库中不保存明文。
          <br>
          Note: All fields will be encrypted on the backend before storage.
        </div>
      </el-form>
      <template #footer>
        <span class="dialog-footer">
          <el-button @click="dialogVisible = false">取消</el-button>
          <el-button type="primary" :loading="submitting" @click="handleSubmit">
            确定
          </el-button>
        </span>
      </template>
    </el-dialog>

    <el-dialog
      v-model="decryptDialogVisible"
      title="解密数据详情 / Decrypted Data Detail"
      width="980px"
    >
      <div v-if="decryptedData" class="decrypted-content">
        <el-descriptions :column="2" border>
          <el-descriptions-item label="ID">
            {{ decryptedData.id }}
          </el-descriptions-item>
          <el-descriptions-item label="密钥ID (Key ID)">
            {{ decryptedData.key_id }}
          </el-descriptions-item>
          <el-descriptions-item
            v-for="field in allFieldDefinitions"
            :key="field.key"
            :label="field.label"
          >
            {{ decryptedData.decrypted_data?.[field.key] ?? '-' }}
          </el-descriptions-item>
        </el-descriptions>

        <div class="security-warning">
          <el-icon><Warning /></el-icon>
          此处展示的是解密后的明文数据，请注意隐私保护。Plaintext is visible here.
        </div>
      </div>
    </el-dialog>
  </div>
</template>

<script setup>
import { computed, onMounted, reactive, ref } from 'vue'
import { ElMessage, ElMessageBox } from 'element-plus'
import { Plus, Refresh, Warning } from '@element-plus/icons-vue'

import { useUserStore } from '../store/user'
import request from '../utils/request'

const allFieldDefinitions = [
  {
    key: 'cirrhosis',
    label: '肝硬化标记（Cirrhosis）',
    placeholder: '请输入肝硬化标记',
    step: '0.1'
  },
  {
    key: 'age',
    label: '年龄（Age）',
    placeholder: '请输入年龄',
    step: '1'
  },
  {
    key: 'sex',
    label: '性别编码（Sex, 1/2）',
    placeholder: '请输入性别编码 1/2',
    step: '1'
  },
  {
    key: 'cholesterol',
    label: '胆固醇（Cholesterol）',
    placeholder: '请输入胆固醇',
    step: '0.1'
  },
  {
    key: 'triglyceride',
    label: '甘油三酯（Triglyceride）',
    placeholder: '请输入甘油三酯',
    step: '0.1'
  },
  {
    key: 'HDL',
    label: '高密度脂蛋白（HDL）',
    placeholder: '请输入 HDL',
    step: '0.1'
  },
  {
    key: 'LDL',
    label: '低密度脂蛋白（LDL）',
    placeholder: '请输入 LDL',
    step: '0.1'
  },
  {
    key: 'PathDiagNum',
    label: '病理诊断编号（PathDiagNum）',
    placeholder: '请输入病理诊断编号',
    step: '1'
  },
  {
    key: 'BMI',
    label: '体质指数（BMI）',
    placeholder: '请输入 BMI',
    step: '0.1'
  },
  {
    key: 'ALT',
    label: '谷丙转氨酶（ALT）',
    placeholder: '请输入 ALT',
    step: '0.1'
  },
  {
    key: 'AST',
    label: '谷草转氨酶（AST）',
    placeholder: '请输入 AST',
    step: '0.1'
  },
  {
    key: 'glucose',
    label: '血糖（Glucose）',
    placeholder: '请输入血糖',
    step: '0.1'
  }
]

const tableFieldDefinitions = allFieldDefinitions

const createEmptyForm = () => {
  const emptyForm = {
    id: null,
    hospital_id: null
  }

  allFieldDefinitions.forEach(field => {
    emptyForm[field.key] = ''
  })

  return emptyForm
}

const resetForm = () => {
  Object.assign(form, createEmptyForm())
}

const userStore = useUserStore()
const userRole = computed(() => userStore.userRole)

const loading = ref(false)
const submitting = ref(false)
const tableData = ref([])
const hospitals = ref([])
const dialogVisible = ref(false)
const dialogType = ref('add')
const decryptDialogVisible = ref(false)
const decryptedData = ref(null)

const pagination = reactive({
  page: 1,
  per_page: 10,
  total: 0
})

const filters = reactive({
  hospital_id: ''
})

const form = reactive(createEmptyForm())

const fetchData = async () => {
  loading.value = true
  try {
    const params = {
      page: pagination.page,
      per_page: pagination.per_page,
      hospital_id: filters.hospital_id || undefined
    }
    const res = await request.get('/data', { params })
    tableData.value = res.data || []
    pagination.total = res.total || 0
  } catch (error) {
    console.error('Fetch data error:', error)
  } finally {
    loading.value = false
  }
}

const fetchHospitals = async () => {
  if (userRole.value !== 'admin') {
    return
  }

  try {
    const res = await request.get('/admin/hospitals')
    hospitals.value = res || []
  } catch (error) {
    console.error('Fetch hospitals error:', error)
  }
}

const openDialog = (type, row = null) => {
  dialogType.value = type
  dialogVisible.value = true
  resetForm()

  if (type === 'edit' && row) {
    form.id = row.id
    form.hospital_id = row.group_id
    ElMessage.info('编辑模式下，填写的字段会覆盖原密文，未填写字段保持不变。')
  }
}

const handleSubmit = async () => {
  submitting.value = true
  try {
    const payload = { ...form }

    Object.keys(payload).forEach(key => {
      if (payload[key] === '' || payload[key] === null) {
        delete payload[key]
      }
    })

    if (dialogType.value === 'add') {
      await request.post('/data', payload)
      ElMessage.success('新增成功')
    } else {
      await request.put(`/data/${form.id}`, payload)
      ElMessage.success('更新成功')
    }

    dialogVisible.value = false
    resetForm()
    fetchData()
  } catch (error) {
    console.error('Submit data error:', error)
  } finally {
    submitting.value = false
  }
}

const handleDelete = row => {
  ElMessageBox.confirm('确定要删除这条数据吗？删除后不可恢复。', '警告', {
    type: 'warning'
  }).then(async () => {
    try {
      await request.delete(`/data/${row.id}`)
      ElMessage.success('删除成功')
      fetchData()
    } catch (error) {
      console.error('Delete data error:', error)
    }
  })
}

const handleDecrypt = async row => {
  try {
    const res = await request.post('/data/decrypt', { data_id: row.id })
    decryptedData.value = res
    decryptDialogVisible.value = true
  } catch (error) {
    console.error('Decrypt data error:', error)
    ElMessage.error('解密失败或无权限')
  }
}

onMounted(() => {
  fetchData()
  fetchHospitals()
})
</script>

<style scoped>
.data-management {
  background: #fff;
  padding: 20px;
  border-radius: 4px;
}

.header-actions {
  display: flex;
  justify-content: space-between;
  align-items: flex-start;
  gap: 16px;
}

.page-subtitle {
  margin: 6px 0 0;
  color: #909399;
  font-size: 13px;
}

.filters {
  display: flex;
  align-items: center;
}

.encrypted-text {
  color: #606266;
  font-style: italic;
  background: #f4f4f5;
  padding: 2px 8px;
  border-radius: 3px;
  font-size: 12px;
}

.form-tip {
  margin-top: 8px;
  color: #e6a23c;
  font-size: 12px;
  line-height: 1.8;
}

.decrypted-content {
  padding: 10px;
}

.security-warning {
  margin-top: 15px;
  color: #f56c6c;
  font-size: 12px;
  display: flex;
  align-items: center;
  gap: 5px;
}

.pagination-container {
  margin-top: 20px;
  display: flex;
  justify-content: flex-end;
}
</style>
