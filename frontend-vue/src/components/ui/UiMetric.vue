<script setup lang="ts">
import type { DesignTone } from '../../designSystem'
import { toneClass } from '../../designSystem'

withDefaults(defineProps<{
  label: string
  value: string | number
  tone?: DesignTone
  meta?: string
}>(), {
  tone: 'neutral',
  meta: '',
})
</script>

<template>
  <div class="ui-metric" :class="toneClass(tone)">
    <span>{{ label }}</span>
    <strong>{{ value }}</strong>
    <small v-if="meta">{{ meta }}</small>
  </div>
</template>
