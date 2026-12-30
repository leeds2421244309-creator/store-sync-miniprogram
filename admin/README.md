# StoreSync 管理后台（admin/）

美业品牌与门店协同管理系统 —— 服务商端 Web 后台。

## 技术栈

- Vue 3 + `<script setup>`
- Vite 6
- TypeScript
- Element Plus 2.x
- Vue Router 4
- Pinia 2
- Axios

## 目录结构

```
admin/
├── index.html              # 入口 HTML
├── package.json
├── vite.config.ts          # Vite 配置（含 /api 代理）
├── tsconfig.json
├── tsconfig.node.json
├── public/
└── src/
    ├── main.ts             # 应用入口
    ├── App.vue
    ├── env.d.ts
    ├── api/                # Axios 封装与业务接口
    │   └── request.ts
    ├── assets/             # 静态资源
    ├── components/          # 通用组件
    ├── layouts/            # 布局（侧边栏 + 顶栏 + 内容区）
    │   └── index.vue
    ├── router/             # 路由
    │   └── index.ts
    ├── stores/             # Pinia
    │   └── user.ts
    ├── types/              # TS 类型
    ├── utils/              # 工具函数
    └── views/              # 页面
        ├── login/index.vue
        └── dashboard/index.vue
```

## 启动

```bash
cd admin
npm install
npm run dev
```

默认地址：http://localhost:5173

## 后端代理

`vite.config.ts` 已配置：

- `/api` → `http://127.0.0.1:8000`

即前端请求 `/api/v1/auth/web-login` 会被代理到后端 `http://127.0.0.1:8000/api/v1/auth/web-login`。

## 开发命令

| 命令 | 用途 |
|---|---|
| `npm run dev` | 启动开发服务器 |
| `npm run build` | 类型检查 + 生产构建 |
| `npm run preview` | 预览生产构建 |

## 当前状态

- [x] Vite + Vue3 + TS 工程初始化
- [x] Element Plus 全量注册
- [x] Vue Router 骨架（/login、/dashboard）
- [x] Pinia 用户 store 骨架
- [x] Axios 请求封装（按 body.code 判断，401 跳登录）
- [x] Vite /api 代理配置
- [x] 基础布局（侧边栏 + 顶栏）
- [ ] 真实登录接口接入（FE-3-2）
- [ ] 品牌/门店/任务/审核业务页面（FE-3-2 起）
