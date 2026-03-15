<template>
  <div class="app-container">
    <h2>医生管理 (超级管理员)</h2>
    
    <div class="filter-container" style="margin-bottom: 20px; display: flex; align-items: center; gap: 20px;">
        <el-select v-model="filterHospitalId" placeholder="筛选医院" clearable @change="handleFilter" style="width: 200px;">
            <el-option
                v-for="item in hospitals"
                :key="item.hospital_id"
                :label="item.name"
                :value="item.hospital_id"
            />
        </el-select>
        <el-button type="primary" @click="handleCreate">添加医生</el-button>
    </div>

    <el-table :data="list" v-loading="listLoading" border fit highlight-current-row style="width: 100%">
      <el-table-column align="center" label="医生ID" width="80">
        <template #default="scope">
          <span>{{ scope.row.doctor_id }}</span>
        </template>
      </el-table-column>
      
      <el-table-column align="center" label="关联账号">
        <template #default="scope">
          <span>{{ scope.row.user.username }}</span>
        </template>
      </el-table-column>

      <el-table-column align="center" label="姓名">
        <template #default="scope">
          <span>{{ scope.row.name }}</span>
        </template>
      </el-table-column>

      <el-table-column align="center" label="所属医院">
        <template #default="scope">
          <span>{{ scope.row.hospital_name || '-' }}</span>
        </template>
      </el-table-column>
      
      <el-table-column align="center" label="医院ID">
        <template #default="scope">
          <span>{{ scope.row.hospital_id || '-' }}</span>
        </template>
      </el-table-column>

      <el-table-column align="center" label="科室">
        <template #default="scope">
          <span>{{ scope.row.department || '-' }}</span>
        </template>
      </el-table-column>
      
      <el-table-column align="center" label="职称">
        <template #default="scope">
          <span>{{ scope.row.title || '-' }}</span>
        </template>
      </el-table-column>
      
      <el-table-column align="center" label="电话">
        <template #default="scope">
          <span>{{ scope.row.phone || '-' }}</span>
        </template>
      </el-table-column>

      <el-table-column align="center" label="操作" width="200">
        <template #default="scope">
          <el-button type="primary" size="small" @click="handleUpdate(scope.row)">编辑</el-button>
          <el-button type="danger" size="small" @click="handleDelete(scope.row)">删除</el-button>
        </template>
      </el-table-column>
    </el-table>

    <!-- 添加/编辑对话框 -->
    <el-dialog :title="textMap[dialogStatus]" v-model="dialogFormVisible">
      <el-form ref="dataForm" :rules="rules" :model="temp" label-position="left" label-width="100px" style="width: 400px; margin-left:50px;">
        <el-form-item label="登录用户名" prop="username">
          <el-input v-model="temp.username" placeholder="用于登录系统的账号" />
        </el-form-item>
        <el-form-item label="登录密码" prop="password" v-if="dialogStatus==='create'">
          <el-input v-model="temp.password" type="password" show-password />
        </el-form-item>
        <el-form-item label="新密码" prop="password" v-else>
           <el-input v-model="temp.password" type="password" placeholder="留空则不修改" />
        </el-form-item>
        
        <el-form-item label="所属医院" prop="hospital_id">
            <el-select v-model="temp.hospital_id" placeholder="请选择医院" style="width: 100%">
                <el-option
                    v-for="item in hospitals"
                    :key="item.hospital_id"
                    :label="item.name"
                    :value="item.hospital_id"
                />
            </el-select>
        </el-form-item>

        <el-form-item label="姓名" prop="name">
          <el-input v-model="temp.name" />
        </el-form-item>
        <el-form-item label="科室" prop="department">
          <el-input v-model="temp.department" />
        </el-form-item>
        <el-form-item label="职称" prop="title">
          <el-input v-model="temp.title" />
        </el-form-item>
        <el-form-item label="电话" prop="phone">
          <el-input v-model="temp.phone" />
        </el-form-item>
      </el-form>
      <template #footer>
        <div class="dialog-footer">
          <el-button @click="dialogFormVisible = false">取消</el-button>
          <el-button type="primary" @click="dialogStatus==='create'?createData():updateData()">确认</el-button>
        </div>
      </template>
    </el-dialog>
  </div>
</template>

<script>
import request from '@/utils/request'
import { ElMessage, ElMessageBox } from 'element-plus'

export default {
  name: 'UserManagement',
  data() {
    return {
      list: null,
      listLoading: true,
      hospitals: [],
      filterHospitalId: '',
      dialogFormVisible: false,
      dialogStatus: '',
      textMap: {
        update: '编辑医生',
        create: '添加医生'
      },
      temp: {
        doctor_id: undefined,
        username: '',
        password: '',
        name: '',
        department: '',
        title: '',
        phone: '',
        hospital_id: undefined
      },
      rules: {
        username: [{ required: true, message: '必填', trigger: 'blur' }],
        password: [{ required: true, message: '必填', trigger: 'blur' }],
        hospital_id: [{ required: true, message: '必选', trigger: 'change' }]
      }
    }
  },
  created() {
    this.getHospitals()
    this.getList()
  },
  methods: {
    getHospitals() {
        request({
            url: '/admin/hospitals',
            method: 'get'
        }).then(response => {
            this.hospitals = response
        })
    },
    handleFilter() {
        this.getList()
    },
    getList() {
      this.listLoading = true
      const params = {}
      if (this.filterHospitalId) {
          params.hospital_id = this.filterHospitalId
      }
      
      request({
        url: '/admin/doctors', // 改为获取医生列表接口
        method: 'get',
        params: params
      }).then(response => {
        this.list = response
        this.listLoading = false
      }).catch(() => {
        this.listLoading = false
      })
    },
    resetTemp() {
      this.temp = {
        doctor_id: undefined,
        username: '',
        password: '',
        name: '',
        department: '',
        title: '',
        phone: '',
        hospital_id: undefined
      }
    },
    handleCreate() {
      this.resetTemp()
      // 如果已筛选了医院，自动填充
      if (this.filterHospitalId) {
          this.temp.hospital_id = this.filterHospitalId
      }
      this.dialogStatus = 'create'
      this.dialogFormVisible = true
      this.$nextTick(() => {
        this.$refs['dataForm'].clearValidate()
      })
    },
    createData() {
      this.$refs['dataForm'].validate((valid) => {
        if (valid) {
          request({
            url: '/admin/doctors',
            method: 'post',
            data: this.temp
          }).then(() => {
            this.dialogFormVisible = false
            ElMessage.success('创建成功')
            this.getList()
          })
        }
      })
    },
    handleUpdate(row) {
        this.temp = Object.assign({}, row)
        this.temp.username = row.user.username
        this.temp.password = ''
        this.dialogStatus = 'update'
        this.dialogFormVisible = true
        this.$nextTick(() => {
            this.$refs['dataForm'].clearValidate()
        })
    },
    updateData() {
        this.$refs['dataForm'].validate((valid) => {
            if (valid) {
                const tempData = Object.assign({}, this.temp)
                request({
                    url: `/admin/doctors/${tempData.doctor_id}`,
                    method: 'put',
                    data: tempData
                }).then(() => {
                    this.dialogFormVisible = false
                    ElMessage.success('更新成功')
                    this.getList()
                })
            }
        })
    },
    handleDelete(row) {
        ElMessageBox.confirm('确认删除该医生吗？', '警告', {
            confirmButtonText: '确定删除',
            cancelButtonText: '取消',
            type: 'error'
        }).then(() => {
            request({
                url: `/admin/doctors/${row.doctor_id}`,
                method: 'delete'
            }).then(() => {
                ElMessage.success('删除成功')
                this.getList()
            })
        })
    }
  }
}
</script>
