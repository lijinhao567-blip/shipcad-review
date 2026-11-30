<script setup lang="ts">
import { computed, ref } from 'vue'

export type ReviewFlowStep = {
  key: string
  label: string
  detail: string
  state: 'done' | 'current' | 'blocked'
  disabled: boolean
}

defineProps<{
  workflowSteps: ReviewFlowStep[]
}>()

defineEmits<{
  activateWorkflowStep: [key: string]
}>()

const expanded = ref(false)
const defaultFloatingPosition = {
  x: Math.max(18, window.innerWidth - 120),
  y: Math.max(18, window.innerHeight - 120)
}
const dragPosition = ref(defaultFloatingPosition)
const dragStart = ref({ pointerX: 0, pointerY: 0, originX: 0, originY: 0, moved: false })
const workflowFloatingStyle = computed(() => ({
  left: `${dragPosition.value.x}px`,
  top: `${dragPosition.value.y}px`
}))

function startWorkflowDrag(event: PointerEvent) {
  const target = event.currentTarget as HTMLElement
  dragStart.value = {
    pointerX: event.clientX,
    pointerY: event.clientY,
    originX: dragPosition.value.x,
    originY: dragPosition.value.y,
    moved: false
  }
  target.setPointerCapture?.(event.pointerId)
}

function dragWorkflow(event: PointerEvent) {
  if (event.buttons !== 1) return
  const deltaX = event.clientX - dragStart.value.pointerX
  const deltaY = event.clientY - dragStart.value.pointerY
  if (Math.abs(deltaX) + Math.abs(deltaY) > 4) dragStart.value.moved = true
  dragPosition.value = {
    x: dragStart.value.originX + deltaX,
    y: dragStart.value.originY + deltaY
  }
}

function toggleWorkflow() {
  if (dragStart.value.moved) {
    dragStart.value.moved = false
    return
  }
  expanded.value = true
}
</script>

<template>
  <div class="workflow-floating ui-review-flow" :class="{ expanded }" :style="workflowFloatingStyle">
    <button
      v-if="!expanded"
      type="button"
      class="workflow-launcher"
      @pointerdown="startWorkflowDrag"
      @pointermove="dragWorkflow"
      @click="toggleWorkflow"
    >
      <span>审图流程</span>
    </button>

    <aside v-else class="workflow-dock" aria-label="审图流程">
      <div
        class="workflow-head workflow-drag-region"
        @pointerdown="startWorkflowDrag"
        @pointermove="dragWorkflow"
      >
        <div>
          <p class="eyebrow">Review flow</p>
          <h2>审图流程</h2>
        </div>
        <span class="workflow-drag-grip" aria-hidden="true"></span>
      </div>
      <div class="workflow-steps">
        <button
          v-for="(step, index) in workflowSteps"
          :key="step.key"
          type="button"
          :class="`workflow-step ${step.state}`"
          :disabled="step.disabled"
          @click="$emit('activateWorkflowStep', step.key)"
        >
          <span>{{ index + 1 }}</span>
          <strong>{{ step.label }}</strong>
          <small>{{ step.detail }}</small>
        </button>
      </div>
      <button type="button" class="workflow-minimize" @click="expanded = false">最小化</button>
    </aside>
  </div>
</template>
