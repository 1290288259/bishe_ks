<template>
  <div class="login-wrapper">
    <el-row class="login-container">
      <el-col :span="10" class="login-side">
        <div class="brand-content">
          <div class="logo-circle">
            <el-icon :size="40"><FirstAidKit /></el-icon>
          </div>
          <h1 class="system-title">医疗数据分析系统</h1>
          <p class="system-subtitle">Medical Data Analysis System</p>
        </div>
      </el-col>

      <el-col :span="14" class="login-form-side">
        <div class="form-content">
          <h2 class="login-title">用户登录</h2>

          <el-form
            ref="loginFormRef"
            :model="loginForm"
            :rules="rules"
            size="large"
            class="login-form"
          >
            <el-form-item prop="username">
              <el-input
                v-model="loginForm.username"
                placeholder="请输入用户名"
                prefix-icon="User"
                class="custom-input"
              />
            </el-form-item>

            <el-form-item prop="password">
              <el-input
                v-model="loginForm.password"
                type="password"
                placeholder="请输入密码"
                prefix-icon="Lock"
                show-password
                @keyup.enter="handleLogin"
                class="custom-input"
              />
            </el-form-item>

            <el-form-item>
              <el-button type="primary" class="login-btn" :loading="loading" @click="handleLogin">
                登录系统
              </el-button>
            </el-form-item>
          </el-form>

          <div class="register-link">
            <el-button link class="register-btn" @click="showRegister = true">注册新账号</el-button>
          </div>
        </div>
      </el-col>
    </el-row>

    <el-dialog v-model="showRegister" title="用户注册" width="450px" center>
      <el-form ref="registerFormRef" :model="registerForm" :rules="registerRules" label-width="80px">
        <el-form-item label="用户名" prop="username">
          <el-input v-model="registerForm.username" placeholder="设置用户名" />
        </el-form-item>

        <el-form-item label="密码" prop="password">
          <el-input v-model="registerForm.password" type="password" show-password placeholder="设置密码" />
        </el-form-item>

        <el-form-item label="角色" prop="role">
          <el-select v-model="registerForm.role" placeholder="选择角色" style="width: 100%">
            <el-option label="医院" value="hospital" />
            <el-option label="医生" value="doctor" />
            <el-option label="管理员" value="admin" />
          </el-select>
        </el-form-item>

        <template v-if="registerForm.role === 'hospital'">
          <el-form-item label="医院名称" prop="name">
            <el-input v-model="registerForm.name" placeholder="输入医院名称" />
          </el-form-item>

          <el-form-item label="地址" prop="address">
            <el-input v-model="registerForm.address" placeholder="输入地址" />
          </el-form-item>

          <el-form-item label="电话" prop="phone">
            <el-input v-model="registerForm.phone" placeholder="输入联系电话" />
          </el-form-item>

          <el-form-item label="医院等级" prop="level">
            <el-select v-model="registerForm.level" placeholder="请选择" style="width: 100%">
              <el-option label="三级甲等" value="三级甲等" />
              <el-option label="三级乙等" value="三级乙等" />
              <el-option label="二级甲等" value="二级甲等" />
              <el-option label="其他" value="其他" />
            </el-select>
          </el-form-item>
        </template>

        <template v-if="registerForm.role === 'doctor'">
          <el-form-item label="科室" prop="department">
            <el-input v-model="registerForm.department" placeholder="输入科室" />
          </el-form-item>

          <el-form-item label="所属医院" prop="hospital_id">
            <el-select
              v-model="registerForm.hospital_id"
              placeholder="请选择医院"
              style="width: 100%"
              filterable
              :loading="hospitalLoading"
              no-data-text="暂无可选医院"
            >
              <el-option
                v-for="item in hospitalOptions"
                :key="item.hospital_id"
                :label="`${item.name} (ID: ${item.hospital_id})`"
                :value="item.hospital_id"
              />
            </el-select>
          </el-form-item>
        </template>
      </el-form>

      <template #footer>
        <span class="dialog-footer">
          <el-button @click="showRegister = false">取消</el-button>
          <el-button type="primary" @click="handleRegister" :loading="registerLoading">立即注册</el-button>
        </span>
      </template>
    </el-dialog>
  </div>
</template>

<script setup>
import { reactive, ref, watch } from 'vue'
import { useRouter } from 'vue-router'
import { ElMessage } from 'element-plus'
import { FirstAidKit } from '@element-plus/icons-vue'
import { useUserStore } from '../store/user'
import request from '../utils/request'

const router = useRouter()
const userStore = useUserStore()

const loginFormRef = ref(null)
const registerFormRef = ref(null)
const loading = ref(false)
const showRegister = ref(false)
const registerLoading = ref(false)
const hospitalOptions = ref([])
const hospitalLoading = ref(false)

const loginForm = reactive({
  username: '',
  password: ''
})

const registerForm = reactive({
  username: '',
  password: '',
  role: 'doctor',
  name: '',
  address: '',
  phone: '',
  level: '',
  department: '',
  hospital_id: null
})

const rules = {
  username: [{ required: true, message: '请输入用户名', trigger: 'blur' }],
  password: [{ required: true, message: '请输入密码', trigger: 'blur' }]
}

const registerRules = {
  username: [{ required: true, message: '请输入用户名', trigger: 'blur' }],
  password: [{ required: true, message: '请输入密码', trigger: 'blur' }],
  role: [{ required: true, message: '请选择角色', trigger: 'change' }],
  hospital_id: [{ required: true, message: '请选择所属医院', trigger: 'change' }]
}

const resetRegisterForm = () => {
  registerForm.username = ''
  registerForm.password = ''
  registerForm.role = 'doctor'
  registerForm.name = ''
  registerForm.address = ''
  registerForm.phone = ''
  registerForm.level = ''
  registerForm.department = ''
  registerForm.hospital_id = null
}

const fetchHospitalOptions = async () => {
  hospitalLoading.value = true
  try {
    hospitalOptions.value = await request.get('/auth/hospitals')
  } catch (error) {
    hospitalOptions.value = []
  } finally {
    hospitalLoading.value = false
  }
}

watch(showRegister, (visible) => {
  if (visible) {
    fetchHospitalOptions()
    return
  }

  resetRegisterForm()
  registerFormRef.value?.clearValidate()
})

watch(
  () => registerForm.role,
  (role) => {
    if (role !== 'doctor') {
      registerForm.hospital_id = null
    }
  }
)

const handleLogin = async () => {
  if (!loginFormRef.value) return

  await loginFormRef.value.validate(async (valid) => {
    if (!valid) return

    loading.value = true
    try {
      await userStore.login(loginForm.username, loginForm.password)
      ElMessage.success('登录成功')
      router.push('/')
    } catch (error) {
      ElMessage.error(error)
    } finally {
      loading.value = false
    }
  })
}

const handleRegister = async () => {
  if (!registerFormRef.value) return

  await registerFormRef.value.validate(async (valid) => {
    if (!valid) return

    registerLoading.value = true
    try {
      await userStore.register(registerForm)
      ElMessage.success('注册成功，请登录')
      showRegister.value = false
      resetRegisterForm()
    } catch (error) {
      ElMessage.error(error)
    } finally {
      registerLoading.value = false
    }
  })
}
</script>

<style scoped>
.login-wrapper {
  display: flex;
  justify-content: center;
  align-items: center;
  height: 100vh;
  background: linear-gradient(135deg, #f5f7fa 0%, #c3cfe2 100%);
}

.login-container {
  width: 900px;
  height: 500px;
  background: #fff;
  border-radius: 12px;
  box-shadow: 0 8px 30px rgba(0, 0, 0, 0.1);
  overflow: hidden;
}

.login-side {
  background-color: #0056b3;
  display: flex;
  flex-direction: column;
  justify-content: center;
  align-items: center;
  color: white;
  position: relative;
  overflow: hidden;
}

.login-side::before {
  content: '';
  position: absolute;
  top: -50px;
  left: -50px;
  width: 200px;
  height: 200px;
  border-radius: 50%;
  background: rgba(255, 255, 255, 0.1);
}

.login-side::after {
  content: '';
  position: absolute;
  bottom: -50px;
  right: -50px;
  width: 150px;
  height: 150px;
  border-radius: 50%;
  background: rgba(255, 255, 255, 0.1);
}

.brand-content {
  text-align: center;
  z-index: 1;
}

.logo-circle {
  width: 80px;
  height: 80px;
  background: rgba(255, 255, 255, 0.2);
  border-radius: 50%;
  display: flex;
  justify-content: center;
  align-items: center;
  margin: 0 auto 20px;
}

.system-title {
  font-size: 24px;
  font-weight: bold;
  margin-bottom: 10px;
  letter-spacing: 1px;
}

.system-subtitle {
  font-size: 12px;
  opacity: 0.8;
  letter-spacing: 0.5px;
}

.login-form-side {
  display: flex;
  flex-direction: column;
  justify-content: center;
  align-items: center;
  background-color: #fff;
}

.form-content {
  width: 320px;
}

.login-title {
  font-size: 20px;
  color: #333;
  margin-bottom: 30px;
  font-weight: 500;
  text-align: left;
}

.login-form {
  margin-bottom: 20px;
}

.custom-input :deep(.el-input__wrapper) {
  background-color: #f5f7fa;
  box-shadow: none;
  border: 1px solid #e4e7ed;
}

.custom-input :deep(.el-input__wrapper.is-focus) {
  box-shadow: 0 0 0 1px #409eff inset;
  background-color: #fff;
}

.login-btn {
  width: 100%;
  height: 40px;
  font-size: 16px;
  background-color: #409eff;
  border: none;
  margin-top: 10px;
}

.login-btn:hover {
  background-color: #66b1ff;
}

.register-link {
  text-align: center;
}

.register-btn {
  font-size: 13px;
  color: #606266;
}

.register-btn:hover {
  color: #409eff;
}
</style>
