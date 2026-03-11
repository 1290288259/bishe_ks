
<template>
  <div class="data-management">
    <div class="header-actions">
      <h2>医疗数据管理</h2>
      <div class="filters">
        <!-- 管理员可见：医院筛选 -->
        <el-select 
          v-if="userRole === 'admin'" 
          v-model="filters.hospital_id" 
          placeholder="筛选医院" 
          clearable 
          @change="fetchData"
          style="width: 200px; margin-right: 10px;"
        >
          <el-option
            v-for="item in hospitals"
            :key="item.hospital_id"
            :label="item.name"
            :value="item.hospital_id"
          />
        </el-select>
        <el-button type="primary" @click="openDialog('add')">
          <el-icon><Plus /></el-icon> 新增数据
        </el-button>
        <el-button @click="fetchData">
          <el-icon><Refresh /></el-icon> 刷新
        </el-button>
      </div>
    </div>

    <el-table :data="tableData" v-loading="loading" border stripe style="width: 100%; margin-top: 20px;">
      <el-table-column prop="id" label="ID" width="80" />
      
      <!-- 管理员可见：所属医院 -->
      <el-table-column 
        v-if="userRole === 'admin'" 
        prop="hospital_name" 
        label="所属医院" 
        width="150" 
      />
      
      <el-table-column prop="doctor_name" label="上传医生" width="120" />
      
      <!-- 敏感字段展示 (加密状态) -->
      <el-table-column label="年龄 (密文)" min-width="120">
        <template #default="scope">
          <span class="encrypted-text">{{ scope.row.age ? 'Encrypted...' : '-' }}</span>
        </template>
      </el-table-column>
      
      <el-table-column label="健康指标 (密文)" min-width="150">
        <template #default="scope">
          <span class="encrypted-text">{{ scope.row.BMI ? 'Encrypted...' : '-' }}</span>
        </template>
      </el-table-column>

      <el-table-column prop="created_at" label="创建时间" width="180" />

      <el-table-column label="操作" width="250" fixed="right">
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

    <!-- 新增/编辑对话框 -->
    <el-dialog
      v-model="dialogVisible"
      :title="dialogType === 'add' ? '新增数据' : '编辑数据'"
      width="600px"
    >
      <el-form :model="form" label-width="100px">
        <!-- 管理员新增时需选择医院 -->
        <el-form-item label="所属医院" v-if="userRole === 'admin' && dialogType === 'add'">
          <el-select v-model="form.hospital_id" placeholder="请选择医院">
            <el-option
              v-for="item in hospitals"
              :key="item.hospital_id"
              :label="item.name"
              :value="item.hospital_id"
            />
          </el-select>
        </el-form-item>

        <el-row>
          <el-col :span="12">
            <el-form-item label="年龄">
              <el-input v-model="form.age" type="number" />
            </el-form-item>
          </el-col>
          <el-col :span="12">
            <el-form-item label="性别 (0/1)">
              <el-input v-model="form.sex" type="number" />
            </el-form-item>
          </el-col>
        </el-row>
        
        <el-row>
          <el-col :span="12">
            <el-form-item label="BMI">
              <el-input v-model="form.BMI" type="number" step="0.1" />
            </el-form-item>
          </el-col>
          <el-col :span="12">
            <el-form-item label="血糖">
              <el-input v-model="form.glucose" type="number" step="0.1" />
            </el-form-item>
          </el-col>
        </el-row>

        <el-row>
          <el-col :span="12">
            <el-form-item label="胆固醇">
              <el-input v-model="form.cholesterol" type="number" step="0.1" />
            </el-form-item>
          </el-col>
          <el-col :span="12">
            <el-form-item label="甘油三酯">
              <el-input v-model="form.triglyceride" type="number" step="0.1" />
            </el-form-item>
          </el-col>
        </el-row>
        <!-- 其他字段可按需添加 -->
        <div class="form-tip">注意：所有数据将在后端自动加密存储，数据库中不保存明文。</div>
      </el-form>
      <template #footer>
        <span class="dialog-footer">
          <el-button @click="dialogVisible = false">取消</el-button>
          <el-button type="primary" @click="handleSubmit" :loading="submitting">
            确定
          </el-button>
        </span>
      </template>
    </el-dialog>

    <!-- 解密结果对话框 -->
    <el-dialog
      v-model="decryptDialogVisible"
      title="解密数据详情"
      width="500px"
    >
      <div v-if="decryptedData" class="decrypted-content">
        <el-descriptions :column="2" border>
          <el-descriptions-item label="ID">{{ decryptedData.id }}</el-descriptions-item>
          <el-descriptions-item label="年龄">{{ decryptedData.decrypted_data.age }}</el-descriptions-item>
          <el-descriptions-item label="性别">{{ decryptedData.decrypted_data.sex }}</el-descriptions-item>
          <el-descriptions-item label="BMI">{{ decryptedData.decrypted_data.BMI }}</el-descriptions-item>
          <el-descriptions-item label="血糖">{{ decryptedData.decrypted_data.glucose }}</el-descriptions-item>
          <el-descriptions-item label="胆固醇">{{ decryptedData.decrypted_data.cholesterol }}</el-descriptions-item>
          <el-descriptions-item label="甘油三酯">{{ decryptedData.decrypted_data.triglyceride }}</el-descriptions-item>
          <!-- 其他字段 -->
        </el-descriptions>
        <div class="security-warning">
          <el-icon><Warning /></el-icon> 此为解密后的明文数据，请注意隐私保护。
        </div>
      </div>
    </el-dialog>
  </div>
</template>

<script setup>
import { ref, onMounted, computed, reactive } from 'vue'
import request from '../utils/request'
import { useUserStore } from '../store/user'
import { ElMessage, ElMessageBox } from 'element-plus'
import { Plus, Refresh, Warning } from '@element-plus/icons-vue'

const userStore = useUserStore()
const userRole = computed(() => userStore.userRole)

const loading = ref(false)
const tableData = ref([])
const hospitals = ref([])
const pagination = reactive({
  page: 1,
  per_page: 10,
  total: 0
})

const filters = reactive({
  hospital_id: ''
})

// Dialogs
const dialogVisible = ref(false)
const dialogType = ref('add') // 'add' or 'edit'
const submitting = ref(false)
const form = reactive({
  id: null,
  hospital_id: null,
  age: '',
  sex: '',
  BMI: '',
  glucose: '',
  cholesterol: '',
  triglyceride: ''
  // ... add other fields
})

const decryptDialogVisible = ref(false)
const decryptedData = ref(null)

// Methods
const fetchData = async () => {
  loading.value = true
  try {
    const params = {
      page: pagination.page,
      per_page: pagination.per_page,
      hospital_id: filters.hospital_id || undefined
    }
    const res = await request.get('/data', { params })
    tableData.value = res.data
    pagination.total = res.total
  } catch (error) {
    console.error('Fetch data error:', error)
  } finally {
    loading.value = false
  }
}

const fetchHospitals = async () => {
  if (userRole.value === 'admin') {
    try {
      const res = await request.get('/admin/hospitals')
      hospitals.value = res
    } catch (error) {
      console.error(error)
    }
  }
}

const openDialog = (type, row = null) => {
  dialogType.value = type
  dialogVisible.value = true
  if (type === 'edit' && row) {
    // Note: We cannot pre-fill encrypted data. 
    // Usually editing encrypted data implies overwriting it or decrypting first.
    // Here we assume overwriting specific fields or just showing empty forms to update.
    // Or we could decrypt first if user has permission.
    // For simplicity, we just set ID and let user input new values to overwrite.
    form.id = row.id
    form.hospital_id = row.group_id
    form.age = ''
    form.sex = ''
    form.BMI = ''
    form.glucose = ''
    form.cholesterol = ''
    form.triglyceride = ''
    ElMessage.info('编辑模式：请输入新值以覆盖原有加密数据，留空则不修改。')
  } else {
    // Reset form
    form.id = null
    form.hospital_id = null
    form.age = ''
    form.sex = ''
    form.BMI = ''
    form.glucose = ''
    form.cholesterol = ''
    form.triglyceride = ''
  }
}

const handleSubmit = async () => {
  submitting.value = true
  try {
    const payload = { ...form }
    // Remove empty strings to avoid overwriting with empty/null if editing
    Object.keys(payload).forEach(key => {
      if (payload[key] === '' || payload[key] === null) {
        delete payload[key]
      }
    })

    if (dialogType.value === 'add') {
      await request.post('/data', payload)
      ElMessage.success('添加成功')
    } else {
      await request.put(`/data/${form.id}`, payload)
      ElMessage.success('更新成功')
    }
    dialogVisible.value = false
    fetchData()
  } catch (error) {
    console.error(error)
  } finally {
    submitting.value = false
  }
}

const handleDelete = (row) => {
  ElMessageBox.confirm('确定要删除这条数据吗?', '警告', {
    type: 'warning'
  }).then(async () => {
    try {
      await request.delete(`/data/${row.id}`)
      ElMessage.success('删除成功')
      fetchData()
    } catch (error) {
      console.error(error)
    }
  })
}

const handleDecrypt = async (row) => {
  try {
    const res = await request.post('/data/decrypt', { data_id: row.id })
    decryptedData.value = res
    decryptDialogVisible.value = true
  } catch (error) {
    console.error(error)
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
  align-items: center;
}
.encrypted-text {
  color: #909399;
  font-style: italic;
  background: #f4f4f5;
  padding: 2px 5px;
  border-radius: 3px;
  font-size: 12px;
}
.form-tip {
  margin-top: 10px;
  color: #e6a23c;
  font-size: 12px;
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
