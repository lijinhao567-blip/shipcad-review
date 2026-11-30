<script setup lang="ts">
defineProps<{
  title: string
  eyebrow?: string
  hint?: string
}>()
</script>

<template>
  <div class="section-title ui-section-header">
    <div>
      <p v-if="eyebrow" class="eyebrow">{{ eyebrow }}</p>
      <h2>{{ title }}</h2>
      <p v-if="hint" class="hint">{{ hint }}</p>
    </div>
    <slot name="actions" />
  </div>
</template>
