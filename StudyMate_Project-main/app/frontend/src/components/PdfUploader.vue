<script setup>
import { ref } from 'vue'

defineProps({ busy: Boolean })
const emit = defineEmits(['upload'])
const files = ref([])
const input = ref(null)
const localError = ref('')

function selectFiles(event) {
  files.value = Array.from(event.target.files || [])
  localError.value = ''
}

function submit() {
  if (!files.value.length) return
  if (files.value.length > 10) {
    localError.value = 'Mỗi lần chỉ tải tối đa 10 file.'
    return
  }
  const tooLarge = files.value.find((file) => file.size > 25 * 1024 * 1024)
  if (tooLarge) {
    localError.value = `${tooLarge.name} vượt quá giới hạn 25 MB.`
    return
  }
  emit('upload', files.value)
}

function clearSelection() {
  files.value = []
  localError.value = ''
  if (input.value) input.value.value = ''
}

defineExpose({ clearSelection })
</script>

<template>
  <section class="panel upload-panel">
    <div class="section-heading">
      <div>
        <p class="eyebrow">BẮT ĐẦU HỌC</p>
        <h2>Tải tài liệu của bạn</h2>
      </div>
      <span class="step-number">01</span>
    </div>
    <label class="dropzone" for="pdf-files">
      <span class="upload-icon" aria-hidden="true">↑</span>
      <strong>Chọn một hoặc nhiều file PDF</strong>
      <span class="muted">PDF có thể chọn và sao chép văn bản · tối đa 25 MB mỗi file</span>
      <input id="pdf-files" ref="input" type="file" accept="application/pdf,.pdf" multiple @change="selectFiles" />
    </label>
    <p v-if="localError" class="upload-error">{{ localError }}</p>
    <div v-if="files.length" class="selected-files">
      <span v-for="file in files" :key="`${file.name}-${file.size}`" class="file-chip">{{ file.name }}</span>
    </div>
    <button class="button button-primary" :disabled="busy || !files.length" @click="submit">
      {{ busy ? 'Đang xử lý tài liệu…' : 'Tải lên và phân tích' }}
    </button>
    <p class="footnote">Tối đa 10 file mỗi lần, 25 MB mỗi file. PDF scan sẽ được báo là không trích xuất được; OCR chưa có. Tài liệu chỉ được giữ trong bộ nhớ khi backend chạy.</p>
  </section>
</template>
