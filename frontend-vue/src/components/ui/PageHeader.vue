<script setup lang="ts">
import type { Component } from 'vue'

defineProps<{
  eyebrow: string
  title: string
  detail: string
  icon: Component
  loading?: boolean
  authenticated: boolean
  roleLabel: string
  username?: string
  displayName?: string
}>()

defineEmits<{
  refresh: []
  loginClick: []
  accountClick: []
  logout: []
}>()
</script>

<template>
  <div class="topline ui-page-header">
    <div class="page-heading">
      <span class="page-icon" aria-hidden="true">
        <component :is="icon" :size="22" />
      </span>
      <div>
        <p class="eyebrow">{{ eyebrow }}</p>
        <strong>{{ title }}</strong>
        <small>{{ detail }}</small>
      </div>
    </div>
    <div class="top-actions">
      <div class="command-chip" :class="{ active: loading }">
        <slot name="status-icon" />
        <span>{{ loading ? '同步中...' : '工作台已就绪' }}</span>
      </div>
      <div v-if="authenticated" class="account-chip" aria-label="当前账号">
        <button type="button" class="account-entry" @click="$emit('accountClick')">
          <span class="account-avatar" aria-hidden="true">{{ (displayName || username || roleLabel).slice(0, 1) }}</span>
          <span class="account-meta">
            <strong>{{ displayName || username || '当前账号' }}</strong>
            <small>{{ roleLabel }}</small>
          </span>
        </button>
        <button type="button" class="secondary compact-action" @click="$emit('logout')">退出</button>
      </div>
      <button v-else type="button" class="secondary login-entry" @click="$emit('loginClick')">登录</button>
      <button type="button" class="icon-button" aria-label="刷新全部数据" @click="$emit('refresh')">
        <slot name="refresh-icon" />
        <span>刷新</span>
      </button>
    </div>
  </div>
</template>
