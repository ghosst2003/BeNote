<script setup>
import { ref } from 'vue'

defineProps({
  id: { type: String, required: true },
  modelValue: { type: String, required: true },
  autocomplete: { type: String, required: true },
  minlength: { type: Number, default: undefined },
  fieldLabel: { type: String, required: true },
  showLabel: { type: String, required: true },
  hideLabel: { type: String, required: true },
  disabled: { type: Boolean, default: false },
})
const emit = defineEmits(['update:modelValue'])
const visible = ref(false)
</script>

<template>
  <div class="password-input-wrap">
    <input :id="id" :value="modelValue" :type="visible ? 'text' : 'password'" :autocomplete="autocomplete" :minlength="minlength" maxlength="128" required @input="emit('update:modelValue', $event.target.value)">
    <button type="button" class="password-toggle" :disabled="disabled" :aria-controls="id" :aria-label="`${visible ? hideLabel : showLabel} ${fieldLabel}`" @click="visible = !visible">
      <svg viewBox="0 0 24 24" aria-hidden="true"><path d="M2.5 12s3.5-6 9.5-6 9.5 6 9.5 6-3.5 6-9.5 6-9.5-6-9.5-6Z"/><circle cx="12" cy="12" r="2.7"/><path v-if="visible" d="M4 4 20 20"/></svg>
    </button>
  </div>
</template>
