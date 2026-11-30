<script setup lang="ts">
import { LogIn, ShieldCheck } from '@lucide/vue'

defineProps<{
  username: string
  password: string
  message: string
  loading?: boolean
}>()

const emit = defineEmits<{
  login: []
  cancel: []
  updateUsername: [value: string]
  updatePassword: [value: string]
}>()
</script>

<template>
  <section class="auth-workspace" aria-labelledby="auth-title">
    <div class="auth-panel">
      <div class="auth-copy">
        <span class="auth-icon" aria-hidden="true">
          <ShieldCheck :size="24" />
        </span>
        <p class="eyebrow">Secure access</p>
        <h2 id="auth-title">登录审图工作台</h2>
        <p>
          登录后可访问项目成员、知识图谱、审计日志以及审查执行权限。未登录时仍可查看公开的看板结构和系统状态。
        </p>
        <div class="auth-rules" aria-label="登录后权限说明">
          <span>项目范围校验</span>
          <span>规则审查留痕</span>
          <span>DXF 正式预览失败可见</span>
        </div>
      </div>

      <form class="auth-card" @submit.prevent="emit('login')">
        <div class="auth-card-head">
          <div>
            <strong>账号登录</strong>
            <span>使用后端账号进入当前审图环境</span>
          </div>
          <LogIn :size="22" aria-hidden="true" />
        </div>

        <label>
          账号
          <input
            :value="username"
            autocomplete="username"
            placeholder="请输入用户名"
            @input="emit('updateUsername', ($event.target as HTMLInputElement).value)"
          />
        </label>
        <label>
          密码
          <input
            :value="password"
            type="password"
            autocomplete="current-password"
            placeholder="请输入密码"
            @input="emit('updatePassword', ($event.target as HTMLInputElement).value)"
          />
        </label>

        <p v-if="message" class="auth-message" :class="{ error: message.includes('失败') }">{{ message }}</p>

        <div class="auth-actions">
          <button type="submit" :disabled="loading">{{ loading ? '登录中...' : '登录' }}</button>
          <button type="button" class="secondary" @click="emit('cancel')">返回工作台</button>
        </div>
      </form>
    </div>
  </section>
</template>
