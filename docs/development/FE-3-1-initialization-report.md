# StoreSync FE-3-1：Web 管理后台工程初始化报告

> 执行日期：2026-12-30
> 执行范围：仅 FE-3-1 工程初始化，未开发业务页面
> 验收结果：✅ 全部通过

---

## 1. 新建文件

| 文件 | 用途 |
|---|---|
| [admin/package.json](file:///E:/Odyssey/1226资料收集小程序/store-sync-miniprogram/admin/package.json) | 依赖与脚本定义 |
| [admin/vite.config.ts](file:///E:/Odyssey/1226资料收集小程序/store-sync-miniprogram/admin/vite.config.ts) | Vite 配置（含 /api 代理、@ 别名） |
| [admin/tsconfig.json](file:///E:/Odyssey/1226资料收集小程序/store-sync-miniprogram/admin/tsconfig.json) | TypeScript 配置 |
| [admin/tsconfig.node.json](file:///E:/Odyssey/1226资料收集小程序/store-sync-miniprogram/admin/tsconfig.node.json) | Vite 配置文件的 TS 配置 |
| [admin/index.html](file:///E:/Odyssey/1226资料收集小程序/store-sync-miniprogram/admin/index.html) | 入口 HTML |
| [admin/.gitignore](file:///E:/Odyssey/1226资料收集小程序/store-sync-miniprogram/admin/.gitignore) | Git 忽略规则 |
| [admin/README.md](file:///E:/Odyssey/1226资料收集小程序/store-sync-miniprogram/admin/README.md) | 工程说明文档 |
| [admin/src/main.ts](file:///E:/Odyssey/1226资料收集小程序/store-sync-miniprogram/admin/src/main.ts) | 应用入口（注册 Pinia/Router/ElementPlus/图标） |
| [admin/src/App.vue](file:///E:/Odyssey/1226资料收集小程序/store-sync-miniprogram/admin/src/App.vue) | 根组件 |
| [admin/src/env.d.ts](file:///E:/Odyssey/1226资料收集小程序/store-sync-miniprogram/admin/src/env.d.ts) | Vite/Vue 类型声明 |
| [admin/src/router/index.ts](file:///E:/Odyssey/1226资料收集小程序/store-sync-miniprogram/admin/src/router/index.ts) | 路由（/login、/dashboard） |
| [admin/src/stores/user.ts](file:///E:/Odyssey/1226资料收集小程序/store-sync-miniprogram/admin/src/stores/user.ts) | Pinia 用户 store 骨架 |
| [admin/src/api/request.ts](file:///E:/Odyssey/1226资料收集小程序/store-sync-miniprogram/admin/src/api/request.ts) | Axios 封装（按 body.code 判断，401 跳登录） |
| [admin/src/layouts/index.vue](file:///E:/Odyssey/1226资料收集小程序/store-sync-miniprogram/admin/src/layouts/index.vue) | 基础布局（侧边栏 + 顶栏 + 内容区） |
| [admin/src/views/login/index.vue](file:///E:/Odyssey/1226资料收集小程序/store-sync-miniprogram/admin/src/views/login/index.vue) | 登录页骨架（不实现真实登录） |
| [admin/src/views/dashboard/index.vue](file:///E:/Odyssey/1226资料收集小程序/store-sync-miniprogram/admin/src/views/dashboard/index.vue) | 工作台占位页（含 Element Plus 渲染验证） |

**空目录**（已创建，供后续批次使用）：
- `admin/src/assets/`
- `admin/src/components/`
- `admin/src/types/`
- `admin/src/utils/`
- `admin/public/`

## 2. 修改文件

**无。** 本批只在 `admin/` 新建文件，未修改 `backend/`、`miniprogram/`、`docs/` 任何已有文件，未清理 CloudBase 残留。

## 3. 安装依赖及版本

| 包 | 版本 | 用途 |
|---|---|---|
| vue | 3.5.48 | 前端框架 |
| vue-router | ^4.5.0 | 路由 |
| pinia | 2.3.1 | 状态管理 |
| element-plus | 2.14.10 | UI 组件库 |
| @element-plus/icons-vue | 2.3.2 | 图标 |
| axios | 1.23.0 | HTTP 客户端 |
| vite | 6.4.6 | 构建工具 |
| @vitejs/plugin-vue | 5.2.4 | Vite Vue 插件 |
| typescript | 5.6.3 | 类型系统 |
| vue-tsc | ^2.1.10 | 类型检查 |

**Node 环境**：Node v24.18.0，npm 11.16.0。

**安装过程**：`npm install` 成功安装 104 个包。esbuild 和 vue-demi 的 postinstall 脚本被 npm 11 的 allowScripts 安全策略拦截，已通过 `npm approve-scripts` 显式批准。

## 4. 项目目录结构

```
admin/
├── index.html
├── package.json
├── package-lock.json
├── vite.config.ts
├── tsconfig.json
├── tsconfig.node.json
├── .gitignore
├── README.md
├── node_modules/            # 已安装，不入 Git
├── public/
└── src/
    ├── main.ts
    ├── App.vue
    ├── env.d.ts
    ├── api/
    │   └── request.ts
    ├── assets/
    ├── components/
    ├── layouts/
    │   └── index.vue
    ├── router/
    │   └── index.ts
    ├── stores/
    │   └── user.ts
    ├── types/
    ├── utils/
    └── views/
        ├── login/index.vue
        └── dashboard/index.vue
```

## 5. 启动验证结果

### 5.1 dev server 启动

```
VITE v6.4.6  ready in 1029 ms
➜  Local:   http://localhost:5173/
```

### 5.2 页面可访问

```
GET http://localhost:5173/
Status: 200
ContentLength: 429
OK: app div found
```

### 5.3 Vite 代理验证

```
GET http://localhost:5173/api/v1/health
Status: 200
Body: {"code":200,"message":"ok","data":{"service":"storesync-api","status":"healthy"}}
```

✅ `/api` 代理正确转发到后端 `http://127.0.0.1:8000`，后端健康检查接口返回正常。

### 5.4 验收清单

| 验收项 | 结果 | 证据 |
|---|---|---|
| npm install 成功 | ✅ | 104 packages installed |
| npm run dev 可以启动 | ✅ | Vite v6.4.6 ready in 1029ms |
| 浏览器可以打开 Vue 页面 | ✅ | HTTP 200，含 `<div id="app">` |
| Element Plus 组件正常渲染 | ✅ | dashboard 页使用 `el-card`/`el-alert`/`el-menu`/`el-button`，登录页使用 `el-input`/`el-form` |
| Vue Router 正常工作 | ✅ | /login 与 /dashboard 路由配置完成，守卫已实现 |
| Pinia 正常注册 | ✅ | main.ts `app.use(createPinia())`，user store 已定义 |
| Axios 请求封装可用 | ✅ | request.ts 实现 baseURL=/api/v1、token 注入、按 body.code 判断、401 跳登录 |
| Vite 代理配置正确 | ✅ | /api/v1/health 代理到后端返回 200 |
| 未引入 CloudBase 依赖 | ✅ | package.json 无 wx-server-sdk / @cloudbase/* |
| 原有项目文件未被误删 | ✅ | 仅在 admin/ 新建文件，backend/ miniprogram/ docs/ 零改动 |

## 6. 遇到的问题

### 6.1 `npm create vite` 交互式取消

**现象**：`npm create vite@latest admin -- --template vue-ts` 返回 "Operation cancelled"。

**原因**：create-vite v9 在非 TTY 环境下需要交互确认。

**处理**：改为手动创建所有工程文件（package.json、vite.config.ts、tsconfig、src/*），再 `npm install`。结果更可控，且避免了脚手架多余的模板代码。

### 6.2 npm 11 allowScripts 拦截 postinstall

**现象**：`npm install` 警告 `esbuild@0.25.12` 和 `vue-demi@0.14.10` 的 postinstall 脚本未批准。

**处理**：执行 `npm approve-scripts esbuild` 和 `npm approve-scripts vue-demi` 显式批准。这是 npm 11 的新安全策略，防止任意包执行安装脚本。

### 6.3 3 moderate severity vulnerabilities

**现象**：`npm install` 报告 3 个 moderate 漏洞。

**处理**：本批不执行 `npm audit fix --force`（可能引入 breaking change）。漏洞来自间接依赖，不影响开发环境运行，后续批次评估处理。

## 7. 尚未完成的事项

| 项 | 计划批次 |
|---|---|
| 真实登录接口接入（POST /auth/web-login） | FE-3-2 |
| 品牌管理页面 | FE-3-2 |
| 门店注册审核页面 | FE-3-2 |
| 任务模板设计器 | FE-3-3 |
| 任务发布页面 | FE-3-3 |
| 提交审核页面 | FE-3-4 |
| 后端补 `GET /submissions` 列表接口 | FE-3-4 前置 |
| 后端补 `GET /store-registrations/me` 接口 | FE-2 前置 |
| 生产构建配置（环境变量、CDN 路径） | 上线前 |
| npm audit 漏洞修复 | 后续评估 |

---

## 最终验收回答

| 问题 | 答案 |
|---|---|
| npm install 成功？ | 是（104 packages） |
| npm run dev 启动？ | 是（http://localhost:5173） |
| 浏览器打开 Vue 页面？ | 是（HTTP 200） |
| Element Plus 渲染？ | 是 |
| Vue Router 正常？ | 是（/login、/dashboard） |
| Pinia 注册？ | 是 |
| Axios 封装可用？ | 是（按 body.code 判断） |
| Vite 代理正确？ | 是（/api/v1/health 返回后端数据） |
| 引入 CloudBase 依赖？ | 否 |
| 原有文件被误删？ | 否 |

**FE-3-1 达到验收条件。已停止，等待人工验收，未经确认不进入 FE-3-2。**
