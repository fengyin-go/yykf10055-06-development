import { createRouter, createWebHistory } from 'vue-router'

import Overview from '@/views/Overview.vue'
import WorkbenchView from '@/views/WorkbenchView.vue'
import SignageInstallView from '@/views/SignageInstallView.vue'

const router = createRouter({
  history: createWebHistory(),
  routes: [
    { path: '/', name: 'overview', component: Overview },
    // 导视安装联（S11）专用工作台；/signage-slip 作为模块 key 别名同样进入专用页面。
    { path: '/signage-install', name: 'signage-install', component: SignageInstallView },
    { path: '/signage-slip', name: 'signage-slip-alias', component: SignageInstallView },
    { path: '/:moduleKey', name: 'module', component: WorkbenchView, props: true },
  ],
})

export default router
