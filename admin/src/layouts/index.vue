<template>
  <el-container class="layout-container">
    <el-aside :width="collapsed ? '64px' : '220px'" class="layout-aside">
      <div class="logo">{{ collapsed ? 'S' : 'StoreSync' }}</div>
      <el-menu
        :default-active="activeMenu"
        :collapse="collapsed"
        router
        class="layout-menu"
      >
        <el-menu-item v-for="item in visibleMenus" :key="item.path" :index="item.path">
          <el-icon><component :is="item.icon" /></el-icon>
          <span>{{ item.title }}</span>
        </el-menu-item>
      </el-menu>
    </el-aside>
    <el-container>
      <el-header class="layout-header">
        <div class="header-left">
          <el-button link @click="collapsed = !collapsed">
            <el-icon :size="18">
              <Fold v-if="!collapsed" />
              <Expand v-else />
            </el-icon>
          </el-button>
          <div class="header-title">{{ pageTitle }}</div>
        </div>
        <el-dropdown @command="handleCommand">
          <div class="header-user">
            <el-icon><UserFilled /></el-icon>
            <span>{{ userStore.nickname || userStore.username || '未登录' }}</span>
            <el-tag size="small" type="info" class="role-tag">{{ roleLabel }}</el-tag>
            <el-icon><ArrowDown /></el-icon>
          </div>
          <template #dropdown>
            <el-dropdown-menu>
              <el-dropdown-item command="logout">退出登录</el-dropdown-item>
            </el-dropdown-menu>
          </template>
        </el-dropdown>
      </el-header>
      <el-main class="layout-main">
        <router-view />
      </el-main>
    </el-container>
  </el-container>
</template>

<script setup lang="ts">
import { computed, ref } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { useUserStore } from '@/stores/user'
import { MENUS } from '@/config/menus'
import { decideWebAccess } from '@/utils/permission'
import type { Role } from '@/types/auth'

const route = useRoute()
const router = useRouter()
const userStore = useUserStore()

const collapsed = ref(false)

const activeMenu = computed(() => route.path)
const pageTitle = computed(() => (route.meta.title as string) || '')

/**
 * 当前用户的后台准入决策。
 * 必须先调用 decideWebAccess，未准入时不显示任何菜单。
 */
const accessDecision = computed(() => decideWebAccess(userStore.roles as Role[]))

/**
 * 按准入决策过滤可见菜单。
 * - allowed=false：不显示任何菜单
 * - kind='provider' 或 'provider_brand_admin'：显示完整菜单
 * - kind='brand_admin'：只显示工作台、门店管理、任务管理（隐藏品牌管理）
 */
const visibleMenus = computed(() => {
  if (!accessDecision.value.allowed) return []
  // provider 或 provider+brand_admin：显示全部菜单（MENUS 中所有项）
  if (accessDecision.value.kind === 'provider' || accessDecision.value.kind === 'provider_brand_admin') {
    return MENUS
  }
  // brand_admin only：隐藏品牌管理
  return MENUS.filter((item) => item.path !== '/brands')
})

/** 角色标签显示（仅用于界面展示，不作为准入依据） */
const roleLabel = computed(() => {
  const d = accessDecision.value
  if (!d.allowed) return ''
  if (d.kind === 'provider' || d.kind === 'provider_brand_admin') {
    return '服务商'
  }
  return '品牌管理员'
})

function handleCommand(cmd: string) {
  if (cmd === 'logout') {
    userStore.logout()
    router.push({ name: 'login' })
  }
}
</script>

<style scoped>
.layout-container {
  height: 100%;
}
.layout-aside {
  background-color: #001529;
  color: #fff;
  transition: width 0.2s;
}
.logo {
  height: 60px;
  line-height: 60px;
  text-align: center;
  font-size: 18px;
  font-weight: 600;
  color: #fff;
  background-color: #002140;
}
.layout-menu {
  background-color: #001529;
  border-right: none;
}
.layout-menu :deep(.el-menu-item) {
  color: rgba(255, 255, 255, 0.75);
}
.layout-menu :deep(.el-menu-item.is-active) {
  color: #fff;
  background-color: #159b83;
}
.layout-header {
  display: flex;
  justify-content: space-between;
  align-items: center;
  border-bottom: 1px solid #e6e6e6;
  background-color: #fff;
}
.header-left {
  display: flex;
  align-items: center;
  gap: 12px;
}
.header-title {
  font-size: 16px;
  font-weight: 500;
}
.header-user {
  display: flex;
  align-items: center;
  gap: 8px;
  cursor: pointer;
}
.role-tag {
  margin-left: 4px;
}
.layout-main {
  background-color: #f5f7fa;
  padding: 20px;
}
</style>
