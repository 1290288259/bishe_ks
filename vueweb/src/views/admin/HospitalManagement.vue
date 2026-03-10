<template>
  <div class="app-container">
    <h2>医院管理</h2>
    
    <div class="filter-container" style="margin-bottom: 20px;">
      <el-button type="primary" @click="handleCreate">添加医院</el-button>
    </div>

    <el-table :data="list" v-loading="listLoading" border fit highlight-current-row style="width: 100%">
      <el-table-column align="center" label="医院ID" width="80">
        <template #default="scope">
          <span>{{ scope.row.hospital_id }}</span>
        </template>
      </el-table-column>
      
      <el-table-column align="center" label="关联账号">
        <template #default="scope">
          <span>{{ scope.row.user.username }}</span>
        </template>
      </el-table-column>

      <el-table-column align="center" label="医院名称">
        <template #default="scope">
          <span>{{ scope.row.name }}</span>
        </template>
      </el-table-column>
      
      <el-table-column align="center" label="等级">
        <template #default="scope">
          <el-tag>{{ scope.row.level || '-' }}</el-tag>
        </template>
      </el-table-column>
      
      <el-table-column align="center" label="联系电话">
        <template #default="scope">
          <span>{{ scope.row.phone || '-' }}</span>
        </template>
      </el-table-column>
      
      <el-table-column align="center" label="密钥状态">
        <template #default="scope">
          <el-tag v-if="scope.row.has_keys" type="success">已生成</el-tag>
          <el-tag v-else type="danger">未生成</el-tag>
        </template>
      </el-table-column>

      <el-table-column align="center" label="操作" width="350">
        <template #default="scope">
          <el-button type="primary" size="small" @click="handleUpdate(scope.row)">编辑</el-button>
          <el-button type="warning" size="small" @click="handleRegenerateKeys(scope.row)">重置密钥</el-button>
          <el-button type="primary" size="small" @click="handleViewKeys(scope.row)" v-if="scope.row.has_keys">查看公钥</el-button>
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
        <el-divider>医院详细信息</el-divider>
        <el-form-item label="医院名称" prop="name">
          <el-input v-model="temp.name" />
        </el-form-item>
        <el-form-item label="地址" prop="address">
          <el-input v-model="temp.address" />
        </el-form-item>
        <el-form-item label="联系电话" prop="phone">
          <el-input v-model="temp.phone" />
        </el-form-item>
        <el-form-item label="医院等级" prop="level">
          <el-select v-model="temp.level" placeholder="请选择">
            <el-option label="三级甲等" value="三级甲等" />
            <el-option label="三级乙等" value="三级乙等" />
            <el-option label="二级甲等" value="二级甲等" />
            <el-option label="其他" value="其他" />
          </el-select>
        </el-form-item>
      </el-form>
      <template #footer>
        <div class="dialog-footer">
          <el-button @click="dialogFormVisible = false">取消</el-button>
          <el-button type="primary" @click="dialogStatus==='create'?createData():updateData()">确认</el-button>
        </div>
      </template>
    </el-dialog>
    
    <!-- 查看密钥对话框 -->
    <el-dialog title="公钥信息" v-model="keyDialogVisible">
        <p><strong>医院:</strong> {{ currentHospitalName }}</p>
        <el-input
            v-model="currentPublicKey"
            :rows="10"
            type="textarea"
            readonly
        />
    </el-dialog>
  </div>
</template>

<script>
import request from '@/utils/request'
import { ElMessage, ElMessageBox } from 'element-plus'

export default {
  name: 'HospitalManagement',
  data() {
    return {
      list: null,
      listLoading: true,
      dialogFormVisible: false,
      dialogStatus: '',
      textMap: {
        update: '编辑医院',
        create: '添加医院'
      },
      keyDialogVisible: false,
      currentPublicKey: '',
      currentHospitalName: '',
      temp: {
        hospital_id: undefined,
        username: '',
        password: '',
        name: '',
        address: '',
        phone: '',
        level: ''
      },
      rules: {
        username: [{ required: true, message: '必填', trigger: 'blur' }],
        password: [{ required: true, message: '必填', trigger: 'blur' }],
        name: [{ required: true, message: '必填', trigger: 'blur' }]
      }
    }
  },
  created() {
    this.getList()
  },
  methods: {
    getList() {
      this.listLoading = true
      request({
        url: '/admin/hospitals',
        method: 'get'
      }).then(response => {
        this.list = response
        this.listLoading = false
      }).catch(() => {
        this.listLoading = false
      })
    },
    resetTemp() {
      this.temp = {
        hospital_id: undefined,
        username: '',
        password: '',
        name: '',
        address: '',
        phone: '',
        level: ''
      }
    },
    handleCreate() {
      this.resetTemp()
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
            url: '/admin/hospitals',
            method: 'post',
            data: this.temp
          }).then(() => {
            this.dialogFormVisible = false
            ElMessage.success('创建成功，密钥已自动生成')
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
                    url: `/admin/hospitals/${tempData.hospital_id}`,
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
        ElMessageBox.confirm('确认删除该医院及其所有关联数据（医生、加密数据等）吗？', '警告', {
            confirmButtonText: '确定删除',
            cancelButtonText: '取消',
            type: 'error'
        }).then(() => {
            request({
                url: `/admin/hospitals/${row.hospital_id}`,
                method: 'delete'
            }).then(() => {
                ElMessage.success('删除成功')
                this.getList()
            })
        })
    },
    handleRegenerateKeys(row) {
      ElMessageBox.confirm('重置密钥会导致之前的加密数据无法解密，确定要继续吗?', '警告', {
        confirmButtonText: '确定重置',
        cancelButtonText: '取消',
        type: 'warning'
      }).then(() => {
        request({
            url: `/admin/hospitals/${row.hospital_id}/keys`,
            method: 'post'
        }).then(() => {
            ElMessage.success('密钥重置成功')
            this.getList()
        })
      })
    },
    handleViewKeys(row) {
        if (row.public_key) {
            this.currentPublicKey = row.public_key;
        } else {
            // 如果列表没返回，可能需要单独获取，但目前设计是列表返回
            // 如果为了安全列表不返回，这里应该发请求获取
            // 假设列表已经有了
            this.currentPublicKey = "未获取到公钥信息"; 
            // 实际上后端 /admin/hospitals 接口返回了 public_key
            try {
                const keyObj = JSON.parse(row.public_key);
                this.currentPublicKey = JSON.stringify(keyObj, null, 2);
            } catch (e) {
                this.currentPublicKey = row.public_key;
            }
        }
        this.currentHospitalName = row.name;
        this.keyDialogVisible = true;
    }
  }
}
</script>
