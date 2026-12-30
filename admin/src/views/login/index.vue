<template>
  <div class="login-page">
    <el-card class="login-card">
      <h2 class="login-title">StoreSync 管理后台</h2>
      <el-form
        ref="formRef"
        :model="form"
        :rules="rules"
        label-width="0"
        @submit.prevent="handleLogin"
      >
        <el-form-item prop="username">
          <el-input v-model="form.username" placeholder="用户名" :prefix-icon="User" />
        </el-form-item>
        <el-form-item prop="password">
          <el-input
            v-model="form.password"
            type="password"
            placeholder="密码"
            show-password
            :prefix-icon="Lock"
            @keyup.enter="handleLogin"
          />
        </el-form-item>
        <el-button type="primary" class="login-btn" :loading="loading" @click="handleLogin">
          登 录
        </el-button>
      </el-form>
    </el-card>
  </div>
</template>

<script setup lang="ts">
import { reactive, ref } from 'vue'
import { useRouter } from 'vue-router'
import { User, Lock } from '@element-plus/icons-vue'
import { ElMessage, type FormInstance, type FormRules } from 'element-plus'
import { webLogin, fetchMe } from '@/api/auth'
import { useUserStore } from '@/stores/user'
import { decideWebAccess } from '@/utils/permission'

const router = useRouter()
const userStore = useUserStore()

const formRef = ref<FormInstance>()
const form = reactive({ username: '', password: '' })
const loading = ref(false)

const rules: FormRules = {
  username: [{ required: true, message: '请输入用户名', trigger: 'blur' }],
  password: [{ required: true, message: '请输入密码', trigger: 'blur' }],
}

async function handleLogin() {
  if (!formRef.value) return
  const valid = await formRef.value.validate().catch(() => false)
  if (!valid) return

  loading.value = true
  try {
    // 1. 调 /auth/web-login，只保存 token
    const loginRes = await webLogin(form.username, form.password)
    userStore.setLogin({
      access_token: loginRes.access_token,
      user_id: loginRes.user_id,
      username: loginRes.username,
      nickname: loginRes.nickname,
      roles: loginRes.roles, // 仅作缓存
    })

    // 2. 立即调 /auth/me，用实时角色做权限判断
    const profile = await fetchMe()
    userStore.applyProfile(profile)

    // 3. 用实时角色判断后台准入
    const decision = decideWebAccess(profile.roles)
    if (decision.allowed) {
      ElMessage.success('登录成功')
      router.push('/dashboard')
    } else {
      // 拒绝：清登录态，提示原因
      userStore.logout()
      if (decision.reason === 'store_user_only' || decision.reason === 'brand_admin_store_user') {
        ElMessage.error('门店用户请使用微信小程序')
      } else if (decision.reason === 'no_role') {
        ElMessage.error('无权限访问管理后台')
      } else {
        ElMessage.error('无权限访问管理后台')
      }
    }
  } catch (err) {
    // 任何登录链失败（webLogin 或 fetchMe）都清理可能的残留状态：
    // - webLogin 失败：setLogin 未调用，logout() 无副作用
    // - fetchMe 失败：setLogin 已存 token，需清理避免残留
    // request.ts 已弹出对应错误提示，此处不重复弹
    userStore.logout()
  } finally {
    loading.value = false
  }
}
</script>

<style scoped>
.login-page {
  height: 100vh;
  display: flex;
  align-items: center;
  justify-content: center;
  background: linear-gradient(135deg, #159b83 0%, #0e6e5d 100%);
}
.login-card {
  width: 380px;
}
.login-title {
  text-align: center;
  margin: 0 0 24px;
  color: #303133;
}
.login-btn {
  width: 100%;
}
</style>
