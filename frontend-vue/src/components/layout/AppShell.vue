<script setup lang="ts">
import { ChevronLeft, ChevronRight } from '@lucide/vue'
import type { Component } from 'vue'
import { computed, ref } from 'vue'
import type { MainTab, NavItem } from '../../navigation'

const props = defineProps<{
  navItems: NavItem[]
  activeTab: MainTab
  navIconComponents: Record<string, Component>
}>()

const emit = defineEmits<{
  navigate: [tab: MainTab]
}>()

const collapsed = ref(false)
const primaryNav = computed(() => props.navItems.filter((item) => ['dashboard', 'projects', 'issues', 'reports', 'status'].includes(item.key)))
const intelligenceNav = computed(() => props.navItems.filter((item) => ['knowledge', 'audit'].includes(item.key)))
const accountNav = computed(() => props.navItems.filter((item) => item.key === 'users'))

function navGroupLabel(group: 'primary' | 'intelligence' | 'account'): string {
  if (group === 'intelligence') return '审查能力'
  if (group === 'account') return '个人中心'
  return '控制台'
}
</script>

<template>
  <main class="shell" :class="{ 'sidebar-collapsed': collapsed }">
    <aside class="sidebar">
      <div class="brand-block">
        <span class="brand-mark" aria-hidden="true">
          <slot name="brand-icon" />
        </span>
        <strong>ShipCAD</strong>
        <button
          type="button"
          class="brand-home"
          :class="{ active: activeTab === 'dashboard' }"
          @click="emit('navigate', 'dashboard')"
        >
          首页
        </button>
      </div>

      <nav class="main-nav" aria-label="主导航" :aria-expanded="!collapsed">
        <section v-if="primaryNav.length" class="nav-group">
          <p>{{ navGroupLabel('primary') }}</p>
          <button
            v-for="item in primaryNav"
            :key="item.key"
            type="button"
            :aria-current="activeTab === item.key ? 'page' : undefined"
            :class="{ active: activeTab === item.key }"
            @click="emit('navigate', item.key)"
          >
            <component :is="navIconComponents[item.icon]" :size="20" aria-hidden="true" />
            <span>{{ item.label }}</span>
          </button>
        </section>

        <section v-if="intelligenceNav.length" class="nav-group">
          <p>{{ navGroupLabel('intelligence') }}</p>
          <button
            v-for="item in intelligenceNav"
            :key="item.key"
            type="button"
            :aria-current="activeTab === item.key ? 'page' : undefined"
            :class="{ active: activeTab === item.key }"
            @click="emit('navigate', item.key)"
          >
            <component :is="navIconComponents[item.icon]" :size="20" aria-hidden="true" />
            <span>{{ item.label }}</span>
          </button>
        </section>

        <section v-if="accountNav.length" class="nav-group">
          <p>{{ navGroupLabel('account') }}</p>
          <button
            v-for="item in accountNav"
            :key="item.key"
            type="button"
            :aria-current="activeTab === item.key ? 'page' : undefined"
            :class="{ active: activeTab === item.key }"
            @click="emit('navigate', item.key)"
          >
            <component :is="navIconComponents[item.icon]" :size="20" aria-hidden="true" />
            <span>{{ item.label }}</span>
          </button>
        </section>
      </nav>

      <div class="sidebar-footer">
        <button
          type="button"
          class="sidebar-toggle"
          :aria-pressed="collapsed"
          :aria-label="collapsed ? '展开侧边栏' : '收起侧边栏'"
          @click="collapsed = !collapsed"
        >
          <component :is="collapsed ? ChevronRight : ChevronLeft" :size="18" aria-hidden="true" />
          <strong>{{ collapsed ? '展开侧边栏' : '收起侧边栏' }}</strong>
        </button>
      </div>
    </aside>

    <section class="content">
      <slot />
    </section>
  </main>
</template>
