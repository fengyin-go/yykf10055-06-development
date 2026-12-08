<template>
  <div class="app-shell">
    <aside class="app-side">
      <h1 class="app-title">展会布展调度台</h1>
      <nav class="nav-list">
        <RouterLink v-for="item in navItems" :key="item.path" :to="item.path" class="nav-item">
          {{ item.label }}
        </RouterLink>
      </nav>
    </aside>
    <main class="app-main">
      <header class="app-head">
        <span class="head-desc">展会策划师编排展厅布局，协调展商入驻、物料进场和撤展时序，各环节签收后按统一布展计划执行。</span>
      </header>
      <RouterView :key="$route.path" />
    </main>
  </div>
</template>

<script setup lang="ts">
const navItems = [{ label: "运营概览", path: "/" }, { label: "展会登记", path: "/expo" }, { label: "展厅划分", path: "/hall" }, { label: "展位分配", path: "/booth" }, { label: "物料清单", path: "/material" }, { label: "物流排期", path: "/transport" }, { label: "搭建团队", path: "/contractor" }, { label: "电力配置", path: "/electric" }, { label: "网络布线", path: "/network" }, { label: "导视系统", path: "/signage" }, { label: "导视安装联", path: "/signage-install" }, { label: "安保排班", path: "/security" }, { label: "保洁安排", path: "/clean" }, { label: "进场时序", path: "/movein" }, { label: "撤展安排", path: "/moveout" }, { label: "签到手环", path: "/checkin" }, { label: "变更通知", path: "/change" }, { label: "进度看板", path: "/progress" }, { label: "验收记录", path: "/inspect" }, { label: "策展交接", path: "/handover" }, { label: "布展终版", path: "/final" }, { label: "布展日报", path: "/report" }]
</script>
